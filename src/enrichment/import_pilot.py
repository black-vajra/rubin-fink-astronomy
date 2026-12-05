#!/usr/bin/env python3
"""Transactional PSA-001 historical enrichment importer."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import sqlite3
import sys
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

from fastavro import reader

from compatibility import (
    compare_sources,
    canonical_json,
    POLICY_VERSION,
)

HOME = Path.home()
ROOT = HOME / "rubin-live"
PILOT = ROOT / "research/psa001/pilot"

CANONICAL = ROOT / "cumulative/measurements.sqlite3"
ENRICHMENT = ROOT / "enrichment/enrichment.sqlite3"

MANIFEST = (
    ROOT / "research/psa001/recovery"
    / "20261205T220333Z/recovery-manifest.csv.gz"
)

EVIDENCE = (
    HOME / "Downloads"
    / "rubin-psa001-pilot-compatibility-20261205T224449Z.json"
)

TOPIC = "ftransfer_lsst_2026-12-05_385911"

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "operations/cumulative"))

from cumulative import clean_packet
from rubin_identity import classify_sso


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def usable_xm(value):
    return isinstance(value, dict) and any(
        v is not None
        and str(v).strip().lower() not in {
            "", "unknown", "none", "null", "fail", "nan"
        }
        for v in value.values()
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Commit validated enrichment records"
    )

    args = parser.parse_args()

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%SZ"
    )

    report_path = HOME / "Downloads" / (
        f"rubin-enrichment-import-{stamp}.json"
    )

    counts = Counter()
    seen = set()
    matched = set()
    candidates = []
    registered_files = []
    canonical_fingerprints = {}

    evidence = json.loads(EVIDENCE.read_text())

    require(evidence["topic"] == TOPIC, "Topic mismatch")
    require(not evidence["errors"], "Prior file errors")

    expected_files = {
        Path(entry["path"]).resolve(): entry
        for entry in evidence["files"]
    }

    actual_files = {
        path.resolve()
        for path in PILOT.joinpath("raw").rglob("*.avro")
    }

    require(
        actual_files == set(expected_files),
        "Pilot file inventory mismatch"
    )

    with gzip.open(MANIFEST, "rt", newline="") as stream:
        targets = {
            row["diaSourceId"]: row
            for row in csv.DictReader(stream)
            if row["visit_date"] == "20261107"
        }

    require(len(targets) == 248, "Unexpected target count")

    canonical = sqlite3.connect(
        CANONICAL.resolve().as_uri() + "?mode=ro",
        uri=True,
        timeout=60
    )

    canonical.execute("PRAGMA query_only=ON")
    canonical.execute("BEGIN")

    enrichment = None

    try:

        for path in sorted(actual_files):

            raw = path.read_bytes()
            file_hash = sha256(raw)

            require(
                file_hash == expected_files[path]["sha256"],
                f"Checksum mismatch: {path}"
            )

            avro = reader(io.BytesIO(raw))
            schema = avro.writer_schema

            schema_hash = sha256(
                canonical_json(schema).encode()
            )

            fields = {
                f["name"]
                for f in schema.get("fields", [])
            }

            require(
                {"diaSource", "ssSource", "xm"}.issubset(fields),
                f"Incomplete writer schema: {path}"
            )

            registered_files.append((
                file_hash,
                str(path),
                TOPIC,
                schema_hash,
                utc_now()
            ))

            file_count = 0

            for index, packet in enumerate(avro):

                file_count += 1
                counts["downloaded_records"] += 1

                raw_source = packet.get("diaSource") or {}
                sid = str(raw_source.get("diaSourceId", ""))

                require(
                    sid.isascii() and sid.isdigit()
                    and int(sid) > 0
                    and int(sid) <= 9223372036854775807,
                    f"Invalid detection identifier: {sid}"
                )

                require(
                    sid not in seen,
                    f"Duplicate detection identifier: {sid}"
                )

                seen.add(sid)

                if sid not in targets:
                    counts["outside_manifest"] += 1
                    continue

                target = targets[sid]

                row = canonical.execute(
                    "SELECT processed,payload,conflict "
                    "FROM current WHERE sid=?",
                    (sid,)
                ).fetchone()

                require(row is not None, f"Missing source: {sid}")

                old_processed, old_payload, conflict = row

                require(not conflict, f"Canonical conflict: {sid}")

                old = json.loads(old_payload)

                require(
                    not old["diaSource"].get(
                        "timeWithdrawnMjdTai", 0
                    ),
                    f"Withdrawn source: {sid}"
                )

                new_sid, new_processed, new = clean_packet(packet)

                require(
                    str(new_sid) == sid,
                    f"Normalized identifier mismatch: {sid}"
                )

                require(
                    old_processed == new_processed
                    == float(target["processed_mjd_tai"]),
                    f"Processing timestamp mismatch: {sid}"
                )

                result = compare_sources(
                    old["diaSource"],
                    new["diaSource"]
                )

                require(
                    result["compatible"],
                    f"Incompatible source {sid}: "
                    f"{result['rejected_differences']}"
                )

                old_id = classify_sso(
                    old["diaSource"], old.get("ssSource")
                )

                new_id = classify_sso(
                    new["diaSource"], new.get("ssSource")
                )

                require(
                    old_id["known_sso"] == new_id["known_sso"]
                    and old_id["ssObjectId"] == new_id["ssObjectId"]
                    and not old_id["sso_id_conflict"]
                    and not new_id["sso_id_conflict"],
                    f"SSO identity mismatch: {sid}"
                )

                canonical_hash = sha256(old_payload.encode())

                canonical_fingerprints[sid] = (
                    old_processed, canonical_hash
                )

                matched.add(sid)
                counts["compatible_targets"] += 1

                def stage(field, value):

                    payload = canonical_json(value)

                    candidates.append((
                        sid,
                        old_processed,
                        canonical_hash,
                        field,
                        payload,
                        sha256(payload.encode()),
                        file_hash,
                        index,
                        POLICY_VERSION,
                        utc_now()
                    ))

                    counts["staged_" + field] += 1

                if target["needs_ssSource"] == "1":

                    require(
                        not old.get("ssSource"),
                        f"Existing SSO enrichment: {sid}"
                    )

                    require(
                        {
                            "ssSource.ssObjectId",
                            "ssSource.designation"
                        }.issubset(new_id["sso_evidence"]),
                        f"Incomplete SSO enrichment: {sid}"
                    )

                    stage("ssSource", new["ssSource"])

                if target["needs_xm"] == "1":

                    require(
                        not usable_xm(old.get("xm")),
                        f"Existing catalog values: {sid}"
                    )

                    require(
                        usable_xm(new.get("xm")),
                        f"Missing recovered catalog values: {sid}"
                    )

                    stage("xm", new["xm"])

            require(
                file_count == expected_files[path]["records"],
                f"Unexpected record count: {path}"
            )

            counts["verified_files"] += 1

        require(matched == set(targets), "Missing pilot targets")
        require(len(seen) == 721, "Unexpected unique population")
        require(counts["staged_ssSource"] == 17, "SSO count mismatch")
        require(counts["staged_xm"] == 248, "XM count mismatch")
        require(len(candidates) == 265, "Enrichment count mismatch")

        # End the initial canonical read snapshot.
        canonical.rollback()

        if args.apply:

            enrichment = sqlite3.connect(
                ENRICHMENT.resolve().as_uri() + "?mode=rw",
                uri=True,
                timeout=60
            )

            enrichment.execute("PRAGMA foreign_keys=ON")

            version = enrichment.execute(
                "SELECT value FROM metadata "
                "WHERE key='schema_version'"
            ).fetchone()

            require(version == ("1",), "Wrong enrichment schema")

            enrichment.execute("BEGIN IMMEDIATE")

            # Recheck against a fresh canonical snapshot.
            canonical.execute("BEGIN")

            for sid, expected in canonical_fingerprints.items():

                row = canonical.execute(
                    "SELECT processed,payload,conflict "
                    "FROM current WHERE sid=?",
                    (sid,)
                ).fetchone()

                require(
                    row is not None and not row[2],
                    f"Canonical source unavailable: {sid}"
                )

                actual = (
                    row[0],
                    sha256(row[1].encode())
                )

                require(
                    actual == expected,
                    f"Canonical payload changed: {sid}"
                )

            for entry in registered_files:

                enrichment.execute(
                    """INSERT INTO acquisition_files
                       VALUES (?,?,?,?,?)
                       ON CONFLICT(file_sha256) DO NOTHING""",
                    entry
                )

                existing = enrichment.execute(
                    "SELECT topic,writer_schema_sha256 "
                    "FROM acquisition_files WHERE file_sha256=?",
                    (entry[0],)
                ).fetchone()

                require(
                    existing == (entry[2], entry[3]),
                    "Acquisition provenance conflict"
                )

            before = enrichment.execute(
                "SELECT COUNT(*) FROM enrichment"
            ).fetchone()[0]

            enrichment.executemany(
                """INSERT INTO enrichment (
                    dia_source_id,
                    processed_mjd_tai,
                    canonical_payload_sha256,
                    field_name,
                    payload,
                    payload_sha256,
                    file_sha256,
                    record_index,
                    compatibility_policy,
                    validated_utc
                ) VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT (
                    dia_source_id,
                    processed_mjd_tai,
                    canonical_payload_sha256,
                    field_name,
                    payload_sha256,
                    file_sha256,
                    record_index,
                    compatibility_policy
                ) DO NOTHING""",
                candidates
            )

            after = enrichment.execute(
                "SELECT COUNT(*) FROM enrichment"
            ).fetchone()[0]

            counts["inserted_records"] = after - before
            counts["already_present"] = len(candidates) - (after - before)

            conflicts = enrichment.execute(
                "SELECT COUNT(*) FROM enrichment_conflicts"
            ).fetchone()[0]

            require(
                conflicts == 0,
                "Pilot would introduce enrichment conflicts"
            )

            require(
                enrichment.execute(
                    "PRAGMA foreign_key_check"
                ).fetchone() is None,
                "Foreign key violation"
            )

            enrichment.commit()

        report = {
            "status": "PASS",
            "generated_utc": utc_now(),
            "mode": "apply" if args.apply else "dry-run",
            "topic": TOPIC,
            "compatibility_policy": POLICY_VERSION,
            "counts": dict(counts),
            "unique_targets": len(matched),
            "staged_records": len(candidates),
            "canonical_database_write_access": False,
            "enrichment_transaction_committed": args.apply,
            "limitations": [
                "Pilot targets only.",
                "Catalog value presence is not match validation.",
                "Normalized supplemental fields only.",
                "Consumers must verify canonical fingerprints."
            ]
        }

        with report_path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")

        print("PSA-001 ENRICHMENT IMPORT: PASS")
        print("Mode:", report["mode"])

        for key, value in sorted(counts.items()):
            print(f"{key}: {value}")

        print("Staged records:", len(candidates))
        print("UPLOAD:", report_path)

    except Exception:

        if enrichment is not None:
            enrichment.rollback()

        raise

    finally:

        canonical.close()

        if enrichment is not None:
            enrichment.close()


if __name__ == "__main__":
    main()
