#!/usr/bin/env python3

import json
import hashlib
import io
import sys
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timezone

from fastavro import reader

HOME = Path.home()
OPS = HOME / "rubin-live/operations/cumulative"

sys.dont_write_bytecode = True
sys.path.insert(0, str(OPS))

from cumulative import clean_packet
from rubin_identity import classify_sso

downloads = HOME / "Downloads"

reports = sorted(
    downloads.glob("rubin-psa001-phase1c-*.json")
)

if not reports:
    raise SystemExit("Phase 1C report not found")

source_report = reports[-1]
phase1c = json.loads(source_report.read_text())

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = downloads / f"rubin-psa001-phase1d-{stamp}.json"

targets = defaultdict(dict)

for category, examples in phase1c["examples"].items():
    for example in examples:
        for origin in example["origins"]:
            key = (
                example["sid"],
                example["payload_sha256"]
            )

            targets[origin["path"]][key] = {
                "sid": example["sid"],
                "payload_sha256": example["payload_sha256"],
                "file_sha256": origin["file_sha256"],
                "kind": origin["kind"],
            }

def solar_state(packet):
    if "ssSource" not in packet:
        return "absent"

    solar = packet["ssSource"]

    if solar is None:
        return "null"
    if not isinstance(solar, dict):
        return "non_dictionary"
    if not solar:
        return "empty_dictionary"

    return "populated_dictionary"

def schema_field(schema, name):
    if isinstance(schema, dict):
        for field in schema.get("fields", []):
            if field.get("name") == name:
                return field

    return None

results = []
summary = Counter()

for filename, expected in sorted(targets.items()):
    path = Path(filename)

    entry = {
        "path": filename,
        "expected_examples": len(expected),
        "matches": [],
    }

    try:
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()

        entry["actual_file_sha256"] = digest
        entry["checksum_verified"] = all(
            t["file_sha256"] == digest
            for t in expected.values()
        )

        if not entry["checksum_verified"]:
            raise ValueError("Original file checksum mismatch")

        avro = reader(io.BytesIO(raw))
        schema = avro.writer_schema

        entry["writer_schema_sha256"] = hashlib.sha256(
            json.dumps(
                schema, sort_keys=True,
                separators=(",", ":")
            ).encode()
        ).hexdigest()

        entry["writer_root_fields"] = [
            f["name"]
            for f in schema.get("fields", [])
        ]

        solar_schema = schema_field(schema, "ssSource")

        entry["writer_has_ssSource"] = solar_schema is not None
        entry["writer_ssSource_definition"] = solar_schema

        wanted = {t["sid"] for t in expected.values()}
        found = set()

        for packet in avro:
            source = packet.get("diaSource") or {}
            sid = str(source.get("diaSourceId"))

            if sid not in wanted:
                continue

            state = solar_state(packet)

            identity = classify_sso(
                source, packet.get("ssSource")
            )

            _, processed, compact = clean_packet(packet)

            payload = json.dumps(
                compact,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False
            )

            payload_hash = hashlib.sha256(
                payload.encode()
            ).hexdigest()

            key = (sid, payload_hash)
            matched = key in expected

            if matched:
                found.add(key)

            solar = packet.get("ssSource")

            item = {
                "sid": sid,
                "processed_mjd_tai": processed,
                "raw_ssSource_state": state,
                "raw_primary_id": source.get("ssObjectId"),
                "raw_supplemental_id": (
                    solar.get("ssObjectId")
                    if isinstance(solar, dict) else None
                ),
                "raw_designation": (
                    solar.get("designation")
                    if isinstance(solar, dict) else None
                ),
                "raw_sso_evidence": identity["sso_evidence"],
                "normalized_ssSource_state":
                    solar_state(compact),
                "normalized_payload_sha256": payload_hash,
                "stored_payload_reproduced": matched,
            }

            entry["matches"].append(item)

            summary["matched_packet_occurrences"] += 1
            summary["raw_state:" + state] += 1

            if matched:
                summary["payload_hash_match"] += 1
            else:
                summary["payload_hash_mismatch"] += 1

        entry["missing_expected_examples"] = [
            {"sid": sid, "payload_sha256": digest}
            for sid, digest in sorted(
                set(expected) - found
            )
        ]

        summary["missing_expected_examples"] += len(
            entry["missing_expected_examples"]
        )

        summary["verified_files"] += 1

        if entry["writer_has_ssSource"]:
            summary["schemas_with_ssSource"] += 1
        else:
            summary["schemas_without_ssSource"] += 1

        entry["status"] = (
            "PASS" if found == set(expected)
            else "INCOMPLETE"
        )

    except Exception as exc:
        entry["status"] = "ERROR"
        entry["error"] = f"{type(exc).__name__}: {exc}"
        summary["file_errors"] += 1

    results.append(entry)

report = {
    "investigation": "PSA-001",
    "phase": "1D",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "source_report": str(source_report),
    "original_files_examined": len(targets),
    "summary": dict(summary),
    "files": results,
    "limitations": [
        "Representative examples, not exhaustive archive scan.",
        "Packet occurrences may include duplicate detections.",
        "Writer schemas establish delivered file structure, "
        "not necessarily original Rubin alert structure.",
        "No original data or canonical database modifications."
    ]
}

with out.open("x") as stream:
    json.dump(report, stream, indent=2, default=str)
    stream.write("\n")

print("PSA-001 PHASE 1D COMPLETE")
print("Original files examined:", len(targets))
print("Verified files:", summary["verified_files"])
print("Schemas without ssSource:",
      summary["schemas_without_ssSource"])
print("Exact payload reproductions:",
      summary["payload_hash_match"])
print("File errors:", summary["file_errors"])
print("Missing examples:",
      summary["missing_expected_examples"])
print("UPLOAD:", out)
