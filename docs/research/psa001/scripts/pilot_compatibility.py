#!/usr/bin/env python3

import csv
import gzip
import json
import hashlib
import sqlite3
import sys
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

from fastavro import reader

HOME = Path.home()
ROOT = HOME / "rubin-live"
PILOT = ROOT / "research/psa001/pilot"
DB = ROOT / "cumulative/measurements.sqlite3"

MANIFEST = (
    ROOT / "research/psa001/recovery"
    / "20261205T220333Z/recovery-manifest.csv.gz"
)

sys.dont_write_bytecode = True
sys.path.insert(
    0, str(ROOT / "operations/cumulative")
)

from cumulative import clean_packet
from rubin_identity import classify_sso

stamp = datetime.now(timezone.utc).strftime(
    "%Y%m%dT%H%M%SZ"
)

out = HOME / "Downloads" / (
    f"rubin-psa001-pilot-compatibility-{stamp}.json"
)

counts = Counter()
field_changes = Counter()
additional_fields = defaultdict(Counter)
examples = defaultdict(list)
file_inventory = []
errors = []
seen = Counter()
matched = set()
recovered_ss = set()
recovered_xm = set()
eligible_ss = set()
eligible_xm = set()
conflicting_targets = set()

with gzip.open(MANIFEST, "rt", newline="") as stream:
    targets = {
        row["diaSourceId"]: row
        for row in csv.DictReader(stream)
        if row["visit_date"] == "20261107"
    }

if len(targets) != 248:
    raise SystemExit(
        f"Unexpected manifest population: {len(targets)}"
    )

con = sqlite3.connect(
    DB.resolve().as_uri() + "?mode=ro",
    uri=True,
    timeout=60
)

con.execute("PRAGMA query_only=ON")
con.execute("BEGIN")

def source_hash(source):
    return hashlib.sha256(
        json.dumps(source, sort_keys=True).encode()
    ).hexdigest()

def usable_xm(xm):
    if not isinstance(xm, dict):
        return False

    return any(
        v is not None
        and str(v).strip().lower() not in (
            "", "unknown", "none",
            "null", "fail", "nan"
        )
        for v in xm.values()
    )

def field_state(packet, field):
    if field not in packet:
        return "absent"

    value = packet[field]

    if value is None:
        return "null"

    if isinstance(value, (dict, list)):
        return "populated" if value else "empty"

    return "scalar"

def sample(category, value):
    if len(examples[category]) < 10:
        examples[category].append(value)

required = {
    "diaSource",
    "ssSource",
    "xm",
    "mpc_orbits",
    "diaObject"
}

for path in sorted(PILOT.joinpath("raw").rglob("*.avro")):

    entry = {
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(
            path.read_bytes()
        ).hexdigest(),
        "records": 0
    }

    try:
        with path.open("rb") as stream:

            avro = reader(stream)

            fields = {
                f["name"]
                for f in avro.writer_schema.get("fields", [])
            }

            entry["root_fields"] = sorted(fields)
            entry["missing_required_fields"] = sorted(
                required - fields
            )

            if required - fields:
                counts["files_missing_required_fields"] += 1

            for packet in avro:

                counts["downloaded_records"] += 1
                entry["records"] += 1

                raw_source = packet.get("diaSource") or {}
                sid = str(raw_source.get("diaSourceId", ""))

                seen[sid] += 1

                for field in sorted(required):
                    additional_fields[field][
                        field_state(packet, field)
                    ] += 1

                if sid not in targets:
                    counts["outside_manifest_occurrences"] += 1
                    continue

                matched.add(sid)
                counts["target_occurrences"] += 1

                target = targets[sid]

                row = con.execute(
                    "SELECT processed,hash,payload,conflict "
                    "FROM current WHERE sid=?",
                    (sid,)
                ).fetchone()

                if row is None:
                    counts["target_missing_from_database"] += 1
                    continue

                old_processed, old_hash, old_payload, conflict = row

                if conflict:
                    conflicting_targets.add(sid)
                    continue

                old = json.loads(old_payload)

                _, new_processed, new = clean_packet(packet)

                old_source = old["diaSource"]
                new_source = new["diaSource"]

                same_processed = (
                    old_processed == new_processed
                )

                same_source = (
                    old_source == new_source
                )

                old_nonnull = {
                    k: v for k, v in old_source.items()
                    if v is not None
                }

                new_nonnull = {
                    k: v for k, v in new_source.items()
                    if v is not None
                }

                compatible_source = (
                    old_nonnull == new_nonnull
                )

                counts[
                    "null_compatible_source"
                    if compatible_source
                    else "nonnull_source_difference"
                ] += 1

                if same_processed:
                    counts["same_processing_timestamp"] += 1
                else:
                    counts["different_processing_timestamp"] += 1

                if same_source:
                    counts["identical_normalized_diaSource"] += 1
                else:
                    counts["different_normalized_diaSource"] += 1

                    changes = {}

                    for field in sorted(
                        set(old_source) | set(new_source)
                    ):
                        before = old_source.get(field)
                        after = new_source.get(field)

                        if (
                            before != after
                            or (field in old_source)
                            != (field in new_source)
                        ):
                            field_changes[field] += 1
                            changes[field] = {
                                "old": before,
                                "new": after,
                                "old_present": field in old_source,
                                "new_present": field in new_source
                            }

                    sample("source_differences", {
                        "sid": sid,
                        "old_processed": old_processed,
                        "new_processed": new_processed,
                        "changes": changes
                    })

                old_id = classify_sso(
                    old_source, old.get("ssSource")
                )

                new_id = classify_sso(
                    new_source, new.get("ssSource")
                )

                same_identity = (
                    old_id["known_sso"] == new_id["known_sso"]
                    and old_id["ssObjectId"] == new_id["ssObjectId"]
                    and not new_id["sso_id_conflict"]
                )

                if not same_identity:
                    counts["identity_difference"] += 1
                    conflicting_targets.add(sid)

                    sample("identity_differences", {
                        "sid": sid,
                        "old": old_id,
                        "new": new_id
                    })

                safe_candidate = (
                    same_processed
                    and compatible_source
                    and same_identity
                )

                evidence = set(new_id["sso_evidence"])

                if target["needs_ssSource"] == "1":

                    counts["sso_recovery_occurrences"] += 1

                    complete = {
                        "ssSource.ssObjectId",
                        "ssSource.designation"
                    }.issubset(evidence)

                    if complete:
                        recovered_ss.add(sid)

                        if safe_candidate:
                            eligible_ss.add(sid)

                        sample("recovered_sso", {
                            "sid": sid,
                            "ssObjectId": new_id["ssObjectId"],
                            "designation": new_id["designation"],
                            "same_source": same_source,
                            "same_processed": same_processed,
                            "same_identity": same_identity
                        })

                if target["needs_xm"] == "1":

                    if usable_xm(new.get("xm")):
                        recovered_xm.add(sid)

                        if safe_candidate:
                            eligible_xm.add(sid)

        entry["status"] = "PASS"

    except Exception as exc:
        entry["status"] = "ERROR"
        errors.append({
            "path": str(path),
            "error": f"{type(exc).__name__}: {exc}"
        })

    file_inventory.append(entry)

con.close()

duplicates = {
    sid: n for sid, n in seen.items()
    if n > 1
}

# Duplicates and identity conflicts require separate review.
eligible_ss -= conflicting_targets | set(duplicates)
eligible_xm -= conflicting_targets | set(duplicates)

report = {
    "investigation": "PSA-001",
    "stage": "historical-recovery-schema-compatibility",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "topic": "ftransfer_lsst_2026-12-05_385911",
    "manifest_targets": len(targets),
    "downloaded_unique_ids": len(seen),
    "matched_unique_targets": len(matched),
    "outside_manifest_unique_ids": len(set(seen) - set(targets)),
    "missing_targets": sorted(set(targets) - matched),
    "duplicate_ids": duplicates,
    "conflicting_targets": sorted(conflicting_targets),
    "recovery": {
        "ssSource_expected": 17,
        "ssSource_recovered": len(recovered_ss),
        "ssSource_strictly_eligible": len(eligible_ss),
        "xm_expected": 248,
        "xm_with_usable_values": len(recovered_xm),
        "xm_strictly_eligible": len(eligible_xm)
    },
    "counts": dict(counts),
    "changed_diaSource_fields": dict(field_changes),
    "raw_field_coverage": {
        key: dict(value)
        for key, value in additional_fields.items()
    },
    "examples": dict(examples),
    "files": file_inventory,
    "errors": errors,
    "limitations": [
        "Equality comparisons use canonical normalized diaSource.",
        "Different processing timestamps require separate review.",
        "Catalog value presence is not proof of a valid match.",
        "Populated records may contain null or sentinel values.",
        "Strict eligibility is preliminary, not merge authorization.",
        "Non-target observations are inventoried but not reconciled.",
        "No canonical database modifications."
    ]
}

with out.open("x") as stream:
    json.dump(report, stream, indent=2, default=str)
    stream.write("\n")

print("PSA-001 PILOT VALIDATION COMPLETE")
print("Avro files:", len(file_inventory))
print("Downloaded records:", counts["downloaded_records"])
print("Unique detection IDs:", len(seen))
print("Matched original targets:", len(matched), "/ 248")
print("Missing original targets:", len(set(targets) - matched))
print("Duplicate IDs:", len(duplicates))
print("SSO enrichment recovered:", len(recovered_ss), "/ 17")
print("SSO strict eligibility:", len(eligible_ss))
print("XM usable values recovered:", len(recovered_xm), "/ 248")
print("XM strict eligibility:", len(eligible_xm))
print("Identical diaSource:", counts["identical_normalized_diaSource"])
print("Different diaSource:", counts["different_normalized_diaSource"])
print("File errors:", len(errors))
print("UPLOAD:", out)
