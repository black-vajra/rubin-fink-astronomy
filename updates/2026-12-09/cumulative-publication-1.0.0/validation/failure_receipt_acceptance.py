"""Verify durable failure evidence, correlation and recovery."""

import hashlib
import importlib.util
import json
import os
import sqlite3
import sys
import time

from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cumulative_validation import REQUIRED_FILES
from failure_receipts import (
    validate_receipt,
    write_failure_receipt,
)
from generation_manifest import (
    verify_generation,
    ManifestError,
)
from generation_selection import read_latest
from publication_state import read_publication_state
from storage_policy import StorageRoot

work = Path(sys.argv[1]).resolve()
coord = Path(sys.argv[2]).resolve()

sys.path.insert(0, str(coord))

spec = importlib.util.spec_from_file_location(
    "fixtures",
    coord / "test-cumulative.py",
)

t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

c = t.c

home = work / "home"
home.mkdir(mode=0o700)

base = home / "rubin-live/cumulative"

fields = home / "fields.json"
fields.write_text(json.dumps(t.FIELDS))

raw = home / "raw"
raw.mkdir(mode=0o700)

observations = raw / "observations.avro"

t.avro(
    observations,
    [
        t.packet(
            sid=t.SID + i,
            epoch=f"2026-11-{day:02d}T03:00:00",
            flux=10000.0 + i * 1000.0,
        )
        for i, day in enumerate(
            [20, 21, 22, 23, 24, 25, 28]
        )
    ],
)

old = time.time() - 120
os.utime(observations, (old, old))

args = SimpleNamespace(
    home=home,
    fields=fields,
    days=90,
    extra_input=[raw],
    offline=True,
    force=False,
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


def receipts():

    root = base / "failure-receipts"

    if not root.exists():
        return {}

    assert not (root / "LATEST.json").exists()

    result = {}

    for path in sorted(root.glob("failure-*")):

        verify_generation(
            path,
            required_files=("receipt.json",),
        )

        record = validate_receipt(
            json.loads(
                (path / "receipt.json").read_bytes()
            )
        )

        assert path.name == (
            "failure-" + record["receipt_id"]
        )

        result[record["receipt_id"]] = record

    return result


def receipt_fingerprints():

    root = base / "failure-receipts"

    return {
        str(path.relative_to(root)):
            hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file()
    }


def expect_failure(action, message):

    try:
        action()

    except Exception as exc:

        assert message in str(exc), (
            type(exc).__name__, str(exc)
        )

        print(
            "PASS: Expected failure:",
            type(exc).__name__,
            str(exc),
        )

    else:

        raise AssertionError(
            "Expected failure did not propagate"
        )


print("=== INITIAL AUTHORITATIVE PUBLICATION ===")

assert c.run(args) == 0

first = selected()

assert first is not None
assert state()["status"] == "complete"
assert receipts() == {}

print("PASS: Initial publication has no failure receipts")

print()
print("=== INJECT COORDINATOR PUBLICATION FAILURE ===")

args.force = True

with patch.object(
    c,
    "publish_cumulative_products",
    side_effect=RuntimeError(
        "Injected publication failure"
    ),
):

    expect_failure(
        lambda: c.run(args),
        "Injected publication failure",
    )

assert selected() == first

pending = state()

assert pending["status"] == "pending"
assert pending["selected"] == first

records = receipts()

assert len(records) == 1

failure = next(iter(records.values()))

assert failure["component"] == "cumulative"
assert failure["stage"] == "publication"
assert failure["attempt_id"] == pending["attempt_id"]
assert failure["previous_selection"] == first
assert failure["error_type"] == "RuntimeError"

assert not list((home / ".rubin-analysis").iterdir())

print("PASS: Publication failure receipt persisted")
print("PASS: Receipt correlated with pending attempt")
print("PASS: Previous authoritative generation preserved")
print("PASS: Receipt survived workspace cleanup")

preserved = receipt_fingerprints()

print()
print("=== RECOVER FROM PUBLICATION FAILURE ===")

args.force = False

assert c.run(args) == 0

second = selected()

assert second != first
assert state()["status"] == "complete"
assert state()["selected"] == second

assert receipt_fingerprints() == preserved

print("PASS: Recovery preserved historical failure evidence")

print()
print("=== CORRELATED WATCHLIST TRANSPORT FAILURE ===")

args.offline = False
args.force = True

before = receipts()

with patch.object(
    c,
    "urlopen",
    side_effect=OSError(
        "Injected watchlist transport failure"
    ),
) as request:

    expect_failure(
        lambda: c.run(args),
        "Unsuccessful cumulative status",
    )

    assert request.call_count == len(c.WATCH)

after = receipts()

new = {
    key: value
    for key, value in after.items()
    if key not in before
}

assert len(new) == 5

pending = state()

assert pending["status"] == "pending"
assert pending["selected"] == second

watchlist = [
    record for record in new.values()
    if record["component"] == "watchlist"
]

cumulative = [
    record for record in new.values()
    if record["component"] == "cumulative"
]

assert len(watchlist) == 4
assert len(cumulative) == 1

assert {
    record["object_id"]
    for record in watchlist
} == set(c.WATCH)

assert all(
    record["stage"] == "transport"
    and record["error_type"] == "OSError"
    for record in watchlist
)

assert all(
    record["attempt_id"] == pending["attempt_id"]
    for record in new.values()
)

assert cumulative[0]["stage"] == "publication"

assert selected() == second
assert not list((home / ".rubin-analysis").iterdir())

print("PASS: Four per-target transport receipts")
print("PASS: One correlated coordinator failure receipt")
print("PASS: All five receipts identify the same attempt")
print("PASS: Failed scientific publication rejected")

preserved = receipt_fingerprints()

print()
print("=== RECOVER AND VERIFY IDEMPOTENCY ===")

args.offline = True
args.force = False

assert c.run(args) == 0

third = selected()

assert third != second
assert state()["status"] == "complete"
assert receipt_fingerprints() == preserved

assert c.run(args) == 0
assert selected() == third
assert receipt_fingerprints() == preserved

print("PASS: Successful recovery retained all receipts")
print("PASS: Normal idempotency created no failure receipts")

print()
print("=== RECEIPT STORAGE FAILURE PROPAGATION ===")

original = receipts()

args.force = True

with patch.object(
    c,
    "publish_cumulative_products",
    side_effect=RuntimeError(
        "Injected publication failure"
    ),
), patch.object(
    c,
    "write_failure_receipt",
    side_effect=OSError(
        "Injected receipt storage failure"
    ),
):

    expect_failure(
        lambda: c.run(args),
        "Injected receipt storage failure",
    )

assert selected() == third
assert state()["status"] == "pending"
assert receipts() == original

print("PASS: Failed receipt storage was not reported as success")
print("PASS: Recovery obligation remains durable")

args.force = False

assert c.run(args) == 0
assert state()["status"] == "complete"

print("PASS: Recovery after receipt storage failure")

print()
print("=== FINAL RECEIPT INVENTORY ===")

final = receipts()

assert len(final) == 6

print("Durable coordinator-test receipts:", len(final))
print("PASS: No failure selection pointer")
print("PASS: Complete coordinator failure acceptance")
