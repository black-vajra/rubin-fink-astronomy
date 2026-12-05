#!/usr/bin/env python3

import hashlib
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
DB = HOME / "rubin-live/cumulative/measurements.sqlite3"
SHARED = HOME / "rubin-fink-astronomy/src/shared"

sys.dont_write_bytecode = True
sys.path.insert(0, str(SHARED))

from rubin_identity import classify_sso

stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
out = HOME / "Downloads" / f"rubin-psa001-phase1b-{stamp}.json"

con = sqlite3.connect(
    DB.resolve().as_uri() + "?mode=ro",
    uri=True,
    timeout=60
)
con.execute("PRAGMA query_only=ON")
con.execute("BEGIN")

population = Counter()
by_origin = defaultdict(Counter)
by_current_origin = defaultdict(Counter)
history = Counter()
examples = defaultdict(list)

def origin_label(kinds):
    return "+".join(sorted(kinds)) if kinds else "no_origin"

def evidence(packet):
    source = packet.get("diaSource")
    solar = packet.get("ssSource")
    result = classify_sso(source, solar)
    fields = set(result["sso_evidence"])

    solar_id = "ssSource.ssObjectId" in fields
    designation = "ssSource.designation" in fields

    return {
        "known_sso": result["known_sso"],
        "primary_id": "diaSource.ssObjectId" in fields,
        "supplemental_id": solar_id,
        "designation": designation,
        "supplemental_any": solar_id or designation,
        "supplemental_both": solar_id and designation,
        "id_conflict": result["sso_id_conflict"],
    }

def count_evidence(counter, packet, ev):
    counter["detections"] += 1

    for key, value in ev.items():
        if value:
            counter[key] += 1

    solar = packet.get("ssSource")

    if "ssSource" not in packet:
        counter["ssSource_absent"] += 1
    elif solar is None:
        counter["ssSource_null"] += 1
    elif not isinstance(solar, dict):
        counter["ssSource_non_dictionary"] += 1
    elif not solar:
        counter["ssSource_empty"] += 1
    else:
        counter["ssSource_nonempty"] += 1

def example(category, value):
    if len(examples[category]) < 20:
        examples[category].append(value)

origins = defaultdict(set)
exact_origins = defaultdict(set)

for sid, processed, digest, kind in con.execute(
    "SELECT sid,processed,hash,kind FROM origins"
):
    origins[sid].add(kind)
    exact_origins[(sid, processed, digest)].add(kind)

upper = con.execute(
    "SELECT MAX(mjd) FROM current"
).fetchone()[0]

lower = upper - 90 if upper is not None else 0

for sid, processed, payload, mjd, conflict in con.execute(
    "SELECT sid,processed,payload,mjd,conflict FROM current"
):
    population["total_current"] += 1

    if conflict:
        population["conflicting"] += 1
        continue

    packet = json.loads(payload)
    source = packet["diaSource"]

    if source.get("timeWithdrawnMjdTai", 0) > 0:
        population["withdrawn"] += 1
        continue

    if mjd < lower:
        population["outside_90_day_window"] += 1
        continue

    population["active"] += 1

    ev = evidence(packet)
    kinds = origins.get(sid, set())
    origin = origin_label(kinds)

    population["active_origin:" + origin] += 1

    if not ev["known_sso"]:
        population["non_sso"] += 1
        continue

    population["known_sso"] += 1
    count_evidence(by_origin[origin], packet, ev)

    digest = hashlib.sha256(payload.encode()).hexdigest()
    current_kinds = exact_origins.get(
        (sid, processed, digest), set()
    )
    current_origin = origin_label(current_kinds)

    count_evidence(
        by_current_origin[current_origin], packet, ev
    )

    if not current_kinds:
        history["current_payload_without_exact_origin"] += 1
        example("missing_exact_origin", sid)

    if ev["supplemental_any"]:
        history["current_supplemental_any"] += 1
    else:
        history["current_supplemental_missing"] += 1

    if ev["supplemental_both"]:
        history["current_supplemental_both"] += 1

    if ev["supplemental_both"]:
        continue

    recovered_any = False
    recovered_both = False
    same_processing = False
    alternate_processing = False
    historical_origins = set()
    historical_ids = set()
    historical_designations = set()

    for vp, vh, raw in con.execute(
        "SELECT processed,hash,payload "
        "FROM versions WHERE sid=?",
        (sid,)
    ):
        old = json.loads(raw)
        old_ev = evidence(old)

        if not old_ev["supplemental_any"]:
            continue

        recovered_any = True

        if old_ev["supplemental_both"]:
            recovered_both = True

        if vp == processed:
            same_processing = True
        else:
            alternate_processing = True

        historical_origins.update(
            exact_origins.get((sid, vp, vh), set())
        )

        old_result = classify_sso(
            old.get("diaSource"),
            old.get("ssSource")
        )

        historical_ids.update(old_result["ssObjectIds"])

        if old_result["designation"]:
            historical_designations.add(
                old_result["designation"]
            )

    if recovered_any:
        history["incomplete_with_any_historical_evidence"] += 1

    if recovered_both:
        history["incomplete_with_both_historical_fields"] += 1

    if not ev["supplemental_any"] and recovered_any:
        history["missing_with_recoverable_evidence"] += 1

        if same_processing:
            history["missing_recoverable_same_processing"] += 1

        if alternate_processing:
            history["missing_recoverable_other_processing"] += 1

        example("recoverable", {
            "sid": sid,
            "current_origin": current_origin,
            "historical_origins": sorted(historical_origins),
            "same_processing": same_processing,
            "alternate_processing": alternate_processing,
            "historical_ids": sorted(historical_ids),
            "historical_designations": sorted(
                historical_designations
            ),
        })

    if len(historical_ids) > 1:
        history["incomplete_historical_id_disagreement"] += 1

    if len(historical_designations) > 1:
        history["incomplete_historical_designation_disagreement"] += 1

all_sources = Counter(
    origin_label(kinds) for kinds in origins.values()
)

con.close()

def summarize(groups):
    result = {}

    for name, counts in sorted(groups.items()):
        n = counts["detections"]

        result[name] = {
            **dict(counts),
            "supplemental_any_percent":
                round(100 * counts["supplemental_any"] / n, 6),
            "supplemental_both_percent":
                round(100 * counts["supplemental_both"] / n, 6),
        }

    return result

report = {
    "investigation": "PSA-001",
    "phase": "1B",
    "generated_utc": datetime.now(timezone.utc).isoformat(),
    "database": str(DB),
    "classifier_sha256": hashlib.sha256(
        (SHARED / "rubin_identity.py").read_bytes()
    ).hexdigest(),
    "population": dict(population),
    "analysis_lower_mjd_tai": lower,
    "analysis_upper_mjd_tai": upper,
    "all_origin_populations": dict(all_sources),
    "known_sso_by_acquisition_origin": summarize(by_origin),
    "known_sso_by_exact_current_payload_origin":
        summarize(by_current_origin),
    "historical_metadata_recovery": dict(history),
    "examples": dict(examples),
    "limitations": [
        "Normalized payloads cannot distinguish original absent "
        "ssSource from null or empty representations.",
        "Historical evidence is not automatically authoritative.",
        "Same-processing versions do not establish arrival order.",
        "Historical recovery counters may overlap.",
        "Archive completeness remains unverified.",
        "No canonical records were modified."
    ]
}

with out.open("x") as stream:
    json.dump(report, stream, indent=2)
    stream.write("\n")

print("PSA-001 PHASE 1B COMPLETE")
print("Active detections:", population["active"])
print("Known SSO:", population["known_sso"])
print("Supplemental identification:",
      history["current_supplemental_any"])
print("Missing with recoverable evidence:",
      history["missing_with_recoverable_evidence"])
print("UPLOAD:", out)
