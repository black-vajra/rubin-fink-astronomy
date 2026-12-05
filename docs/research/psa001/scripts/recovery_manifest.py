#!/usr/bin/env python3

import csv
import gzip
import json
import sqlite3
import sys
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
DB = HOME / "rubin-live/cumulative/measurements.sqlite3"

sys.dont_write_bytecode = True
sys.path.insert(0, str(
    HOME / "rubin-fink-astronomy/src/shared"
))

from rubin_identity import classify_sso

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

out = HOME / "rubin-live/research/psa001/recovery" / stamp
out.mkdir(parents=True, exist_ok=False)

con = sqlite3.connect(
    DB.resolve().as_uri() + "?mode=ro",
    uri=True,
    timeout=60
)

con.execute("PRAGMA query_only=ON")
con.execute("BEGIN")

counts = Counter()
nights = defaultdict(Counter)
objects = set()
visits = set()
ranges = {}

upper = con.execute(
    "SELECT MAX(mjd) FROM current"
).fetchone()[0]

manifest = out / "recovery-manifest.csv.gz"

with gzip.open(manifest, "wt", newline="") as stream:

    writer = csv.writer(stream)

    writer.writerow([
        "diaSourceId",
        "ssObjectId",
        "visit",
        "visit_date",
        "band",
        "observation_mjd_tai",
        "processed_mjd_tai",
        "needs_ssSource",
        "needs_xm"
    ])

    for sid, processed, payload, mjd in con.execute(
        "SELECT sid,processed,payload,mjd FROM current "
        "WHERE conflict=0 AND mjd>=?",
        (upper - 90,)
    ):
        packet = json.loads(payload)
        source = packet["diaSource"]

        if source.get("timeWithdrawnMjdTai", 0) > 0:
            continue

        counts["active_examined"] += 1

        result = classify_sso(
            source,
            packet.get("ssSource")
        )

        evidence = set(result["sso_evidence"])

        needs_ss = (
            result["known_sso"]
            and not {
                "ssSource.ssObjectId",
                "ssSource.designation"
            }.issubset(evidence)
        )

        xm = packet.get("xm") or {}

        needs_xm = not any(
            v is not None
            and str(v).strip().lower() not in (
                "", "unknown", "none",
                "null", "fail", "nan"
            )
            for v in xm.values()
        )

        if not (needs_ss or needs_xm):
            continue

        visit = str(source.get("visit", ""))

        night = (
            visit[:8]
            if re.fullmatch(r"\d{13}", visit)
            else "unknown"
        )

        ssid = result["ssObjectId"] or ""

        counts["recovery_detections"] += 1
        nights[night]["recovery_detections"] += 1

        if visit:
            visits.add(visit)

        if night not in ranges:
            ranges[night] = [mjd, mjd]
        else:
            ranges[night][0] = min(ranges[night][0], mjd)
            ranges[night][1] = max(ranges[night][1], mjd)

        if needs_ss:
            counts["needs_ssSource"] += 1
            nights[night]["needs_ssSource"] += 1

            if ssid:
                objects.add(ssid)

        if needs_xm:
            counts["needs_xm"] += 1
            nights[night]["needs_xm"] += 1

        if needs_ss and needs_xm:
            counts["needs_both"] += 1

        if not result["known_sso"] and needs_xm:
            counts["non_sso_needs_xm"] += 1

        writer.writerow([
            sid,
            ssid,
            visit,
            night,
            source.get("band", ""),
            mjd,
            processed,
            int(needs_ss),
            int(needs_xm)
        ])

con.close()

report = {
    "investigation": "PSA-001",
    "stage": "recovery-planning",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "population": dict(counts),
    "distinct_sso_ids_requiring_enrichment": len(objects),
    "distinct_affected_visits": len(visits),
    "by_visit_date": {
        night: {
            **dict(counter),
            "earliest_mjd_tai": ranges[night][0],
            "latest_mjd_tai": ranges[night][1]
        }
        for night, counter in sorted(nights.items())
    },
    "manifest": str(manifest),
    "limitations": [
        "Recovery targets selected by normalized metadata "
        "completeness, not successful catalog association.",
        "Phase 1F established schema omission for the "
        "2026-12-05 baseline.",
        "New acquisitions may change population counts.",
        "No network requests submitted.",
        "No canonical database modifications."
    ]
}

summary = HOME / "Downloads" / (
    f"rubin-psa001-recovery-plan-{stamp}.json"
)

with summary.open("x") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")

print("PSA-001 RECOVERY MANIFEST COMPLETE")
print("Active examined:", counts["active_examined"])
print("Recovery detections:", counts["recovery_detections"])
print("Needs ssSource:", counts["needs_ssSource"])
print("Needs xm:", counts["needs_xm"])
print("Needs both:", counts["needs_both"])
print("Distinct SSO identities:", len(objects))
print("Affected visits:", len(visits))
print("Affected visit dates:", len(nights))
print("MANIFEST:", manifest)
print("UPLOAD:", summary)
