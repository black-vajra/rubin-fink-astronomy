#!/usr/bin/env python3

import json
import hashlib
import sqlite3
import sys
import re
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

from fastavro import reader

HOME = Path.home()
DB = HOME / "rubin-live/cumulative/measurements.sqlite3"

sys.dont_write_bytecode = True
sys.path.insert(0, str(
    HOME / "rubin-fink-astronomy/src/shared"
))

from rubin_identity import classify_sso

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = HOME / "Downloads" / f"rubin-psa001-phase1f-{stamp}.json"

con = sqlite3.connect(
    DB.resolve().as_uri() + "?mode=ro",
    uri=True, timeout=60
)

con.execute("PRAGMA query_only=ON")
con.execute("BEGIN")

inventory = {}
schemas = defaultdict(Counter)
transfers = defaultdict(Counter)
population = Counter()
coverage = defaultdict(Counter)
errors = []
schema_definitions = {}

def transfer_name(path, kind):
    match = re.search(r"ftransfer_lsst_[^/]+", path)

    if match:
        return match.group()

    if "archive-validation-input/" in path:
        return "archive-validation-input"

    return kind

def sha256_file(path):
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()

files = list(con.execute(
    "SELECT path,sha256,kind,packets FROM files"
))

for filename, expected_hash, kind, packets in files:
    path = Path(filename)
    transfer = transfer_name(filename, kind)

    population["registered_files"] += 1
    transfers[transfer]["registered_files"] += 1

    try:
        actual_hash = sha256_file(path)

        if actual_hash != expected_hash:
            raise ValueError("File checksum mismatch")

        with path.open("rb") as stream:
            schema = reader(stream).writer_schema

        fields = sorted(
            field["name"]
            for field in schema.get("fields", [])
        )

        digest = hashlib.sha256(
            json.dumps(
                schema,
                sort_keys=True,
                separators=(",", ":")
            ).encode()
        ).hexdigest()

        schema_definitions[digest] = fields
        inventory[(filename, expected_hash)] = set(fields)

        population["verified_files"] += 1
        schemas[digest]["files"] += 1
        schemas[digest]["registered_packets"] += packets

        transfers[transfer]["verified_files"] += 1
        transfers[transfer]["registered_packets"] += packets

        for field in ("ssSource", "xm", "mpc_orbits", "diaObject"):
            state = "present" if field in fields else "absent"

            transfers[transfer][
                field + "_" + state + "_files"
            ] += 1

    except Exception as exc:
        errors.append({
            "path": filename,
            "error": f"{type(exc).__name__}: {exc}"
        })

origins = defaultdict(set)

for sid, processed, digest, path, file_sha in con.execute(
    "SELECT sid,processed,hash,path,file_sha FROM origins"
):
    fields = inventory.get((path, file_sha))

    if fields is None:
        signature = ("unverified", "unverified")
    else:
        signature = (
            "present" if "ssSource" in fields else "absent",
            "present" if "xm" in fields else "absent"
        )

    origins[(sid, processed, digest)].add(signature)

upper = con.execute(
    "SELECT MAX(mjd) FROM current"
).fetchone()[0]

for sid, processed, payload in con.execute(
    "SELECT sid,processed,payload FROM current "
    "WHERE conflict=0 AND mjd>=?",
    (upper - 90,)
):
    packet = json.loads(payload)
    source = packet["diaSource"]

    if source.get("timeWithdrawnMjdTai", 0) > 0:
        continue

    population["active_detections"] += 1

    digest = hashlib.sha256(payload.encode()).hexdigest()

    signatures = origins.get(
        (sid, processed, digest), set()
    )

    def field_status(index):
        values = {s[index] for s in signatures}

        if not values:
            return "no_exact_origin"

        if values == {"present"}:
            return "present_all_verified"

        if values == {"absent"}:
            return "absent_all_verified"

        if "unverified" in values:
            return "verification_incomplete"

        return "mixed"

    ss_status = field_status(0)
    xm_status = field_status(1)

    result = classify_sso(
        source, packet.get("ssSource")
    )

    evidence = set(result["sso_evidence"])

    complete = {
        "ssSource.ssObjectId",
        "ssSource.designation"
    }.issubset(evidence)

    xm = packet.get("xm") or {}

    useful_xm = any(
        v is not None
        and str(v).strip().lower() not in (
            "", "unknown", "none", "null", "fail", "nan"
        )
        for v in xm.values()
    )

    coverage["xm:" + xm_status]["detections"] += 1

    coverage["xm:" + xm_status][
        "some_catalog_value" if useful_xm
        else "no_usable_catalog_value"
    ] += 1

    if result["known_sso"]:
        population["known_sso"] += 1

        coverage["ssSource:" + ss_status]["known_sso"] += 1

        coverage["ssSource:" + ss_status][
            "complete" if complete else "incomplete"
        ] += 1

    else:
        population["non_sso"] += 1

        coverage["non_sso_xm:" + xm_status][
            "detections"
        ] += 1

        coverage["non_sso_xm:" + xm_status][
            "some_catalog_value" if useful_xm
            else "no_usable_catalog_value"
        ] += 1

con.close()

report = {
    "investigation": "PSA-001",
    "phase": "1F",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "population": dict(population),
    "file_errors": errors,
    "writer_schemas": {
        digest: {
            "root_fields": schema_definitions[digest],
            **dict(counts)
        }
        for digest, counts in sorted(schemas.items())
    },
    "transfer_inventory": {
        key: dict(counts)
        for key, counts in sorted(transfers.items())
    },
    "canonical_schema_coverage": {
        key: dict(counts)
        for key, counts in sorted(coverage.items())
    },
    "limitations": [
        "Writer schema presence does not establish "
        "successful upstream catalog matching.",
        "Catalog value test reproduces the existing "
        "descriptive heuristic, not a validated match.",
        "Registered packet counts include duplicates.",
        "Only exact canonical payload origins are correlated.",
        "All registered original files are checksummed; "
        "individual packet payloads are not replayed.",
        "No database or original file modifications."
    ]
}

with out.open("x") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")

print("PSA-001 PHASE 1F COMPLETE")
print("Registered files:", population["registered_files"])
print("Verified files:", population["verified_files"])
print("File errors:", len(errors))
print("Distinct writer schemas:", len(schemas))
print("Active detections:", population["active_detections"])
print("Known SSO:", population["known_sso"])
print("UPLOAD:", out)
