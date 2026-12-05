#!/usr/bin/env python3

import json
import hashlib
import re
import sqlite3
import sys
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

HOME = Path.home()
DB = HOME / "rubin-live/cumulative/measurements.sqlite3"

sys.dont_write_bytecode = True
sys.path.insert(0, str(
    HOME / "rubin-fink-astronomy/src/shared"
))

from rubin_identity import classify_sso

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = HOME / "Downloads" / f"rubin-psa001-phase1c-{stamp}.json"

con = sqlite3.connect(
    DB.resolve().as_uri() + "?mode=ro",
    uri=True, timeout=60
)
con.execute("PRAGMA query_only=ON")
con.execute("BEGIN")

by_night = defaultdict(Counter)
by_transfer = defaultdict(Counter)
by_filter = defaultdict(Counter)
by_night_origin = defaultdict(Counter)
examples = defaultdict(list)

def transfer_label(path):
    match = re.search(r"ftransfer_lsst_[^/]+", path)
    if match:
        return match.group()
    if "archive-validation-input/" in path:
        return "archive-validation-input"
    return "other:" + str(Path(path).parent)

def count(group, key, complete):
    group[key]["total"] += 1
    group[key]["complete" if complete else "missing"] += 1

upper = con.execute(
    "SELECT MAX(mjd) FROM current"
).fetchone()[0]

total = 0

for sid, processed, payload in con.execute(
    "SELECT sid,processed,payload FROM current "
    "WHERE conflict=0 AND mjd>=?",
    (upper - 90,)
):
    packet = json.loads(payload)
    source = packet["diaSource"]

    if source.get("timeWithdrawnMjdTai", 0) > 0:
        continue

    result = classify_sso(
        source, packet.get("ssSource")
    )

    if not result["known_sso"]:
        continue

    total += 1

    evidence = set(result["sso_evidence"])

    complete = {
        "ssSource.ssObjectId",
        "ssSource.designation"
    }.issubset(evidence)

    visit = str(source.get("visit", ""))
    night = visit[:8] if re.fullmatch(
        r"\d{13}", visit
    ) else "unknown"

    band = str(source.get("band", "unknown"))
    digest = hashlib.sha256(payload.encode()).hexdigest()

    origins = list(con.execute(
        "SELECT kind,path,file_sha FROM origins "
        "WHERE sid=? AND processed=? AND hash=?",
        (sid, processed, digest)
    ))

    kinds = "+".join(sorted({
        row[0] for row in origins
    })) or "no_origin"

    count(by_night, night, complete)
    count(by_filter, kinds + ":" + band, complete)
    count(by_night_origin, night + ":" + kinds, complete)

    transfers = {
        kind + ":" + transfer_label(path)
        for kind, path, sha in origins
    } or {"no_origin"}

    for transfer in transfers:
        count(by_transfer, transfer, complete)

        category = transfer + (
            ":complete" if complete else ":missing"
        )

        if len(examples[category]) < 3:
            examples[category].append({
                "sid": sid,
                "visit": visit,
                "band": band,
                "processed_mjd_tai": processed,
                "payload_sha256": digest,
                "origins": [
                    {
                        "kind": kind,
                        "path": path,
                        "file_sha256": sha
                    }
                    for kind, path, sha in origins
                ]
            })

con.close()

def summarize(groups):
    return {
        key: {
            "total": c["total"],
            "complete": c["complete"],
            "missing": c["missing"],
            "complete_percent": round(
                100 * c["complete"] / c["total"], 4
            )
        }
        for key, c in sorted(groups.items())
    }

report = {
    "investigation": "PSA-001",
    "phase": "1C",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "known_sso": total,
    "by_visit_date": summarize(by_night),
    "by_transfer": summarize(by_transfer),
    "by_filter_and_origin": summarize(by_filter),
    "by_visit_date_and_origin": summarize(by_night_origin),
    "examples": dict(examples),
    "limitations": [
        "Visit date derived from Rubin visit identifier.",
        "Transfer populations can overlap.",
        "Transfer counts must not be summed as unique detections.",
        "Counts describe normalized canonical payloads.",
        "Processing timestamps are not software version identifiers.",
        "No database modifications."
    ]
}

with out.open("x") as f:
    json.dump(report, f, indent=2)
    f.write("\n")

print("PSA-001 PHASE 1C COMPLETE")
print("Known SSO examined:", total)
print("Visit dates:", len(by_night))
print("Acquisition groups:", len(by_transfer))
print("UPLOAD:", out)
