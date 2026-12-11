"""Validate captured scientific configuration under source mutation."""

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
from generation_selection import read_latest
from publication_state import read_publication_state
from storage_policy import StorageRoot

root = Path(sys.argv[1]).resolve()
coord = Path(sys.argv[2]).resolve()

sys.path.insert(0, str(coord))

spec = importlib.util.spec_from_file_location(
    "fixtures",
    coord / "test-cumulative.py",
)

t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

home = root / "home"
home.mkdir(mode=0o700)

base = home / "rubin-live/cumulative"
fields = home / "fields.json"

original = json.dumps(t.FIELDS).encode("utf-8")
fields.write_bytes(original)

original_digest = hashlib.sha256(original).hexdigest()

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


def manifest(pointer):
    return json.loads(
        (
            base / "runs" /
            pointer["generation"] /
            "MANIFEST.json"
        ).read_bytes()
    )


def report(pointer):
    return json.loads(
        (
            base / "runs" /
            pointer["generation"] /
            "report.json"
        ).read_bytes()
    )


assert t.c.run(args) == 0

first = selected()

assert first is not None
assert state()["status"] == "complete"

print("PASS: Initial authoritative generation")

original_report_run = t.c.report_run
original_subprocess_run = t.c.subprocess.run

backend_checks = []


def inspect_backend(command, *a, **kw):

    if any(
        str(item).endswith("rubin-distant-watch.py")
        for item in command
    ):

        position = command.index("--fields")
        captured = Path(command[position + 1])

        assert captured != fields
        assert captured.read_bytes() == original
        assert fields.read_bytes() != original

        backend_checks.append(str(captured))

    return original_subprocess_run(command, *a, **kw)


def temporary_mutation(
    analytical,
    home,
    base,
    output,
    ingest,
    scientific_args,
    **kw,
):

    captured = scientific_args.fields

    assert captured != fields
    assert captured.read_bytes() == original
    assert captured.stat().st_mode & 0o777 == 0o400

    # Deliberately invalid field geometry. If either scientific
    # component reads the operator file instead of the snapshot,
    # the scientific execution should fail.
    fields.write_bytes(b"[]")

    try:

        result = original_report_run(
            analytical,
            home,
            base,
            output,
            ingest,
            scientific_args,
            **kw,
        )

        assert captured.read_bytes() == original

        return result

    finally:
        fields.write_bytes(original)


print()
print("=== TEMPORARY ORIGINAL CONFIGURATION MUTATION ===")

args.force = True

with patch.object(
    t.c, "report_run",
    side_effect=temporary_mutation,
), patch.object(
    t.c.subprocess, "run",
    side_effect=inspect_backend,
):

    assert t.c.run(args) == 0

second = selected()

assert second != first
assert backend_checks
assert fields.read_bytes() == original
assert args.fields == fields

published = manifest(second)

provenance = published["provenance"]

assert provenance["fields_snapshot"]["sha256"] == original_digest
assert provenance["fields_snapshot"]["bytes"] == len(original)
assert provenance["fields_snapshot"]["source"] == str(fields)
assert provenance["fields_snapshot"]["snapshot_retained"] is False

assert (
    provenance["analysis_configuration"]["inputs"]["fields_sha256"]
    == original_digest
)

assert report(second)["fields"] == t.FIELDS
assert report(second)["total_unique_sources"] == 7
assert state()["status"] == "complete"
assert state()["selected"] == second

assert not list((home / ".rubin-analysis").iterdir())

print("PASS: Original source changed during scientific execution")
print("PASS: Coordinator used captured field definitions")
print("PASS: Distant backend used identical captured bytes")
print("PASS: Original argument object preserved")
print("PASS: Publication provenance matches captured bytes")
print("PASS: Temporary workspace cleaned")

print()
print("=== PERSISTENT ORIGINAL CONFIGURATION MUTATION ===")


def persistent_mutation(
    analytical,
    home,
    base,
    output,
    ingest,
    scientific_args,
    **kw,
):

    fields.write_bytes(original + b"\n")

    assert scientific_args.fields.read_bytes() == original

    return original_report_run(
        analytical,
        home,
        base,
        output,
        ingest,
        scientific_args,
        **kw,
    )


with patch.object(
    t.c, "report_run",
    side_effect=persistent_mutation,
):

    try:

        t.c.run(args)

    except RuntimeError as exc:

        assert "Configuration changed during analysis" in str(exc)

    else:

        raise AssertionError(
            "Persistent mutation was not rejected"
        )

assert selected() == second
assert state()["status"] == "pending"
assert state()["selected"] == second

assert not list((home / ".rubin-analysis").iterdir())

print("PASS: Persistent configuration change rejected")
print("PASS: Previous authoritative generation preserved")
print("PASS: Durable recovery obligation retained")

print()
print("=== RECOVERY AND IDEMPOTENCY ===")

args.force = False

assert t.c.run(args) == 0

third = selected()

assert third != second
assert state()["status"] == "complete"
assert state()["selected"] == third

new_digest = hashlib.sha256(
    fields.read_bytes()
).hexdigest()

assert new_digest != original_digest

assert (
    manifest(third)["provenance"]["fields_snapshot"]["sha256"]
    == new_digest
)

assert t.c.run(args) == 0
assert selected() == third

assert not list((home / ".rubin-analysis").iterdir())

print("PASS: Recovery used revised configuration")
print("PASS: Normal idempotency restored")
print("PASS: Configuration mutation acceptance complete")
