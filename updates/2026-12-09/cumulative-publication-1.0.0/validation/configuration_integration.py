"""Exercise coordinator publication, idempotency and recovery."""

import importlib.util
import json
import os
import sqlite3
import sys
import time

from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from cumulative_validation import REQUIRED_FILES
from generation_selection import read_latest
from publication_state import read_publication_state
from storage_policy import StorageRoot

root = Path(sys.argv[1])
coord = Path(sys.argv[2])

sys.path.insert(0, str(coord))

spec = importlib.util.spec_from_file_location(
    "fixtures", coord / "test-cumulative.py"
)

t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

home = root / "synthetic-home"
home.mkdir(mode=0o700)

base = home / "rubin-live/cumulative"

fields = home / "fields.json"
fields.write_text(json.dumps(t.FIELDS))

raw = home / "raw"
raw.mkdir(mode=0o700)

first_input = raw / "observations.avro"

t.avro(
    first_input,
    [
        t.packet(
            sid=t.SID + i,
            epoch=f"2026-11-{day:02d}T03:00:00",
            flux=10000. + i*1000.,
        )
        for i, day in enumerate(
            [20, 21, 22, 23, 24, 25, 28]
        )
    ],
)


def stabilize(path):
    old = time.time()-120
    os.utime(path, (old, old))


stabilize(first_input)

args = SimpleNamespace(
    home=home,
    fields=fields,
    days=90,
    extra_input=[raw],
    force=False,
    offline=True,
)


def selected():
    return read_latest(
        StorageRoot((base / "runs").resolve()),
        required_files=REQUIRED_FILES,
    )


def state():
    with closing(
        sqlite3.connect(base / "measurements.sqlite3")
    ) as db:
        return read_publication_state(db)


def report(pointer):
    return json.loads(
        (
            base / "runs" /
            pointer["generation"] /
            "report.json"
        ).read_text()
    )


assert t.c.run(args) == 0

first = selected()

assert first is not None
assert state()["status"] == "complete"
assert state()["selected"] == first
assert report(first)["total_unique_sources"] == 7

print("PASS: Initial authoritative publication")

assert t.c.run(args) == 0
assert selected() == first
assert state()["status"] == "complete"

print("PASS: Unchanged-input idempotency")

withdrawal = raw / "withdrawal.avro"

t.avro(
    withdrawal,
    [
        t.packet(
            sid=t.SID + 6,
            epoch="2026-11-28T03:00:00",
            processed=2.0,
            withdrawn=61376.0,
        )
    ],
)

stabilize(withdrawal)

original_publish = t.c.publish_cumulative_products


def injected_failure(*args, **kwargs):
    raise RuntimeError("Injected publication failure")


t.c.publish_cumulative_products = injected_failure

try:
    try:
        t.c.run(args)
    except RuntimeError as exc:
        assert "Injected publication failure" in str(exc)
    else:
        raise AssertionError("Injected failure did not propagate")
finally:
    t.c.publish_cumulative_products = original_publish

assert selected() == first

pending = state()

assert pending["status"] == "pending"
assert pending["selected"] == first

with closing(
    sqlite3.connect(base / "measurements.sqlite3")
) as db:
    assert db.execute(
        "SELECT COUNT(*) FROM files"
    ).fetchone()[0] == 2

print("PASS: Committed ingestion survived publication failure")
print("PASS: Previous authoritative generation preserved")
print("PASS: Durable publication obligation remains pending")

assert t.c.run(args) == 0

second = selected()

assert second != first
assert state()["status"] == "complete"
assert state()["selected"] == second

revised = report(second)

coverage = next(
    item for item in revised["distant_coverage"]
    if item["band"] == "i"
)

assert coverage["input_points"] == 6
assert coverage["span_days"] == 5.0
assert coverage["status"] == "insufficient_temporal_coverage"

assert revised["ingestion"]["files_imported"] == 0

assert not list(
    (home / ".rubin-analysis").iterdir()
)

assert not (base / "latest.json").exists()
assert not (base / "latest.html").exists()

print("PASS: Recovery rebuilt reports without newly imported files")
print("PASS: Withdrawal-aware scientific results preserved")
print("PASS: Recovery obligation cleared after verified selection")
print("PASS: Temporary workspaces cleaned")
print("PASS: No legacy pointers created")

assert t.c.run(args) == 0
assert selected() == second

print("PASS: Normal idempotency restored after recovery")

print(
    "Selected generation:",
    json.dumps(second, sort_keys=True),
)

print()
print("=== CONFIGURATION INVALIDATION REGRESSION ===")


def configuration(pointer):

    manifest = json.loads(
        (
            base / "runs" /
            pointer["generation"] /
            "MANIFEST.json"
        ).read_text()
    )

    return manifest["provenance"]["analysis_configuration"]


def require_rebuild(previous):

    assert t.c.run(args) == 0

    current = selected()

    assert current != previous

    assert (
        configuration(current)["sha256"]
        != configuration(previous)["sha256"]
    )

    assert report(current)["ingestion"]["files_imported"] == 0

    assert state()["status"] == "complete"
    assert state()["selected"] == current

    assert t.c.run(args) == 0
    assert selected() == current

    return current


previous = selected()

# Byte-level configuration change, without altering scientific
# field geometry or introducing new astronomical observations.
fields.write_text(fields.read_text() + "\n")

previous = require_rebuild(previous)

print("PASS: Changed field configuration invalidated prior report")

args.days = 89

previous = require_rebuild(previous)

print("PASS: Changed analysis window invalidated prior report")

additional = home / "empty-additional-input"
additional.mkdir(mode=0o700)

args.extra_input.append(additional)

previous = require_rebuild(previous)

print("PASS: Changed input scope invalidated prior report")


from unittest.mock import patch


class Response:

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return b"[]"


args.offline = False

with patch.object(
    t.c, "urlopen",
    side_effect=lambda *a, **k: Response(),
) as request:

    previous = require_rebuild(previous)

    assert request.call_count == len(t.c.WATCH)

print("PASS: Online mode triggered required retrievals")

args.offline = True

with patch.object(
    t.c, "urlopen",
    side_effect=AssertionError("Unexpected HTTP request"),
) as request:

    previous = require_rebuild(previous)

    assert request.call_count == 0

print("PASS: Offline mode change invalidated prior report")

assert not list((home / ".rubin-analysis").iterdir())

print("PASS: Configuration-sensitive idempotency")
