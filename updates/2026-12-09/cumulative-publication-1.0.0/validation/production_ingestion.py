"""Rehearse production ingestion against an independent database."""

import hashlib
import json
import sqlite3
import sys
import time

from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from fastavro import reader

root = Path(sys.argv[1]).resolve()
manifest_path = Path(sys.argv[2]).resolve()

sys.path.insert(
    0,
    str(root / "backend/operations/cumulative"),
)

import cumulative

assert Path(
    cumulative.__file__
).is_relative_to(root)

manifest = json.loads(manifest_path.read_bytes())
alerts = Path(manifest["source_root"]).resolve()

pending = manifest["pending_inputs"]

assert len(pending) == 2489

assert sum(
    row["size"] for row in pending
) == 617644800

assert not manifest["changed_indexed_inputs"]
assert not manifest["missing_indexed_alert_paths"]

database = root / "measurements.sqlite3"


def digest(path):

    with path.open("rb") as stream:

        return hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()


def verify_input(row):

    path = Path(row["path"])

    assert path.is_absolute()
    assert path.resolve() == path
    assert path.is_relative_to(alerts)
    assert not path.is_symlink()
    assert path.is_file()

    before = path.stat()

    assert before.st_size == row["size"]
    assert before.st_mtime_ns == row["mtime_ns"]

    assert digest(path) == row["sha256"]

    after = path.stat()

    assert (
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
    ) == (
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
    )

    return path


def inventory(con):

    result = {
        "tables": {},
    }

    for table in (
        "files",
        "versions",
        "origins",
        "current",
        "state",
    ):

        result["tables"][table] = con.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

    row = con.execute("""
        SELECT
            COUNT(*),
            SUM(CASE WHEN conflict=1 THEN 1 ELSE 0 END),
            MIN(mjd),
            MAX(mjd)
        FROM current
    """).fetchone()

    result["observations"] = {
        "current_records": row[0],
        "conflicting_records": row[1],
        "earliest_mjd": row[2],
        "latest_mjd": row[3],
    }

    return result


print("=== INDEPENDENT RAW INPUT ACCOUNTING ===")

source_ids = Counter()
packet_count = 0

for row in pending:

    path = verify_input(row)

    with path.open("rb") as stream:

        for packet in reader(stream):

            sid, processed, compact = (
                cumulative.clean_packet(packet)
            )

            source_ids[sid] += 1
            packet_count += 1

assert packet_count == 2489

print("Validated input files:", len(pending))
print("Decoded packets:", packet_count)
print("Unique source identifiers:", len(source_ids))
print(
    "Repeated source identifiers:",
    sum(count - 1 for count in source_ids.values()),
)

print()
print("=== OPEN PRIVATE INGESTION DATABASE ===")

with closing(cumulative.connect(database)) as con:

    con.execute("PRAGMA synchronous=FULL")

    before = inventory(con)

    assert before["tables"] == {
        "files": 13921,
        "versions": 323549,
        "origins": 332699,
        "current": 314622,
        "state": 0,
    }

    previous_ids = set()

    for sid in source_ids:

        existing = con.execute(
            "SELECT 1 FROM current WHERE sid=?",
            (sid,),
        ).fetchone()

        if existing:

            previous_ids.add(sid)

    expected_new_ids = (
        set(source_ids) - previous_ids
    )

    print("Previously known source IDs:", len(previous_ids))
    print("New source IDs:", len(expected_new_ids))

    print()
    print("=== EXECUTE PRODUCTION INGESTION ===", flush=True)

    clock = time.monotonic()

    totals = Counter()

    for number, row in enumerate(pending, start=1):

        path = verify_input(row)

        result = cumulative.ingest_file(
            con,
            path,
            "sampled-stream",
        )

        assert result["status"] == "imported", result

        for key in ("packets", "changed", "conflicts"):

            totals[key] += result.get(key, 0)

        totals["files_imported"] += 1

        indexed = con.execute("""
            SELECT size, mtime_ns, sha256, kind, packets
            FROM files
            WHERE path=?
        """, (str(path),)).fetchone()

        assert indexed is not None

        assert indexed["size"] == row["size"]
        assert indexed["mtime_ns"] == row["mtime_ns"]
        assert indexed["sha256"] == row["sha256"]
        assert indexed["kind"] == "sampled-stream"

        if number % 250 == 0:

            print(
                "Imported:",
                number,
                "/",
                len(pending),
                flush=True,
            )

    elapsed = time.monotonic() - clock

    assert totals["files_imported"] == 2489
    assert totals["packets"] == packet_count

    after = inventory(con)

    assert (
        after["tables"]["files"]
        == before["tables"]["files"] + 2489
    )

    assert (
        after["tables"]["current"]
        == before["tables"]["current"]
        + len(expected_new_ids)
    )

    for table in ("versions", "origins"):

        assert (
            after["tables"][table]
            >= before["tables"][table]
        )

    assert after["tables"]["state"] == 0

    print()
    print("=== INGESTION ACCOUNTING ===")

    print(json.dumps(dict(totals), indent=2))

    print()
    print("=== DATABASE POPULATION DELTAS ===")

    deltas = {
        table: (
            after["tables"][table]
            - before["tables"][table]
        )
        for table in before["tables"]
    }

    print(json.dumps(deltas, indent=2))

    print()
    print("=== POST-INGESTION OBSERVATION INVENTORY ===")

    print(json.dumps(after["observations"], indent=2))

    print("Ingestion seconds:", round(elapsed, 3))

    print()
    print("=== VERIFY EVERY IMPORTED FILE AND ORIGIN ===")

    for row in pending:

        path = verify_input(row)

        indexed = con.execute("""
            SELECT packets, sha256
            FROM files WHERE path=?
        """, (str(path),)).fetchone()

        assert indexed["packets"] == 1
        assert indexed["sha256"] == row["sha256"]

        origins = con.execute("""
            SELECT COUNT(*)
            FROM origins
            WHERE path=? AND file_sha=? AND kind=?
        """, (
            str(path),
            row["sha256"],
            "sampled-stream",
        )).fetchone()[0]

        assert origins == 1, (path, origins)

    print("PASS: All 2,489 source fingerprints reconciled")
    print("PASS: All 2,489 acquisition origins verified")

    print()
    print("=== INGESTION IDEMPOTENCY REPLAY ===")

    clock = time.monotonic()

    for row in pending:

        result = cumulative.ingest_file(
            con,
            Path(row["path"]),
            "sampled-stream",
        )

        assert result["status"] == "unchanged"
        assert result["packets"] == 0

    replay_seconds = time.monotonic() - clock

    assert inventory(con) == after

    print("PASS: All 2,489 inputs recognized as unchanged")
    print("PASS: No duplicate scientific records introduced")
    print("Replay seconds:", round(replay_seconds, 3))

    print()
    print("=== PRIVATE DATABASE INTEGRITY ===")

    assert [
        tuple(row)
        for row in con.execute("PRAGMA quick_check")
    ] == [("ok",)]

    assert not con.execute(
        "PRAGMA foreign_key_check"
    ).fetchmany(10)

    print("PASS: SQLite quick_check")
    print("PASS: No foreign-key violations")

    con.commit()

print()
print("=== CREATE INGESTION EVIDENCE ===")

receipt = {
    "schema_version": 1,
    "purpose": "production-ingestion-rehearsal",
    "completed_utc": datetime.now(
        timezone.utc
    ).isoformat(),
    "pending_manifest_sha256": digest(manifest_path),
    "input_files": len(pending),
    "input_bytes": manifest["pending_bytes"],
    "decoded_packets": packet_count,
    "unique_source_ids": len(source_ids),
    "previously_known_source_ids": len(previous_ids),
    "new_source_ids": len(expected_new_ids),
    "before": before,
    "after": after,
    "table_deltas": deltas,
    "ingestion_totals": dict(totals),
    "ingestion_seconds": elapsed,
    "replay_seconds": replay_seconds,
    "database_sha256": digest(database),
    "database_bytes": database.stat().st_size,
    "idempotency": "PASS",
    "integrity": "PASS",
}

destination = root / "evidence/INGESTION-REHEARSAL.json"

with destination.open("x") as stream:

    json.dump(
        receipt,
        stream,
        indent=2,
        sort_keys=True,
        allow_nan=False,
    )

    stream.write(chr(10))

print(json.dumps(receipt, indent=2))
print("PASS: Production ingestion rehearsal")
