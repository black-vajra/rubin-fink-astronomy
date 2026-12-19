#!/usr/bin/env python3

import sys
import json
import hashlib
import math
import sqlite3
import statistics
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

from rubin_population import publication, classify
from observational_selection import replay, require, digest, number, flag, ident, stats, FLAGS, EXTRA

def now():
    return datetime.now(timezone.utc).isoformat()

def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()

FIELDS = (
    "ra", "dec", "raErr", "decErr", "ra_dec_Cov",
    "psfFlux", "psfFluxErr", "snr",
    "midpointMjdTai", "timeWithdrawnMjdTai",
    "trailAlgorithm", "templateMjdMean"
)

def separation(a, b):
    a1, d1 = map(math.radians, (a["ra"], a["dec"]))
    a2, d2 = map(math.radians, (b["ra"], b["dec"]))

    h = (
        math.sin((d2-d1)/2)**2
        + math.cos(d1)*math.cos(d2)
        * math.sin((a2-a1)/2)**2
    )

    return math.degrees(
        2*math.asin(math.sqrt(max(0.0, min(1.0, h))))
    ) * 3600

def band_results(rows):

    result = {}

    for band in sorted({r["band"] or "unknown" for r in rows}):

        b = [r for r in rows if (r["band"] or "unknown") == band]

        eligible = [
            r for r in b
            if r["psfFlux"] is not None
            and r["psfFluxErr"] is not None
            and r["psfFluxErr"] > 0
        ]

        reduced_chi2 = None
        weighted_mean = None

        if eligible:
            weights = [1/r["psfFluxErr"]**2 for r in eligible]
            weighted_mean = sum(
                w*r["psfFlux"] for w, r in zip(weights, eligible)
            ) / sum(weights)

            if len(eligible) > 1:
                reduced_chi2 = sum(
                    ((r["psfFlux"]-weighted_mean) /
                     r["psfFluxErr"])**2
                    for r in eligible
                ) / (len(eligible)-1)

        result[band] = {
            "detections": len(b),
            "distinct_visits": len({r["visit"] for r in b} - {None}),
            "snr": stats([r["snr"] for r in b]),
            "difference_flux": stats([r["psfFlux"] for r in b]),
            "flux_uncertainty": stats([r["psfFluxErr"] for r in b]),
            "weighted_mean_difference_flux": weighted_mean,
            "descriptive_reduced_chi2": reduced_chi2,
            "uncertainty_eligible": len(eligible)
        }

    return result

DIAGNOSTIC_FLAGS = tuple(k for k in FLAGS if k != "isNegative")

def diagnostic_clear(row):
    return all(row["flags"].get(k) is False for k in DIAGNOSTIC_FLAGS)

def controlled_bands(rows):
    groups = defaultdict(list)
    for r in rows:
        if diagnostic_clear(r) and r["templateMjdMean"] is not None:
            groups[(r["band"] or "unknown", r["templateMjdMean"])].append(r)
    return [{"band": band, "template_mjd_mean_tai": epoch,
             "diagnostic_subset": band_results(group)[band]}
            for (band, epoch), group in sorted(groups.items(), key=lambda item: (item[0][0],str(item[0][1])))]

def investigate(ev, db, runs, official_root, reference_sha256=None):
    records, errors = replay(db, ev)

    require(not errors, f"Replay failures: {len(errors)}")
    require(len(records) == ev["night_count"],
            "Incomplete historical replay")

    historical = {r["sid"]: r for r in records}
    reference_metadata = {
        str(r["sid"]): r for r in ev["measurements"]
    }

    recurring = {str(i): n for i, n in ev["top_objects"]}
    extremes = {str(r["sid"]): r for r in ev["extreme_snr"]}

    night_counts = Counter(
        ident(r["src"].get("diaObjectId")) for r in records
    )

    for oid, count in recurring.items():
        require(night_counts[oid] == count,
                f"Historical recurrence mismatch: {oid}")

    for sid, r in extremes.items():
        src = historical[sid]["src"]
        require(number(src.get("snr")) == r["snr"],
                f"Historical SNR mismatch: {sid}")

    targets = set(recurring)

    for sid in extremes:
        oid = ident(historical[sid]["src"].get("diaObjectId"))
        if oid:
            targets.add(oid)

    print("Exact historical replay:", len(records), flush=True)
    print("Recurring objects:", len(recurring), flush=True)
    print("Extreme measurements:", len(extremes), flush=True)
    print("Distinct investigation objects:", len(targets), flush=True)

    # Revalidate the historical cumulative-science publication.

    ctx = ev["context"]["cumulative_science"]

    require(ctx["status"] == "VERIFIED",
            "Cumulative publication not verified")

    pub = publication(
        runs,
        ctx["generation"],
        expected_report=ctx["report_sha256"]
    )

    candidate_groups = defaultdict(list)

    for oid, band in pub["passing_groups"]:
        candidate_groups[oid].append(band)

    print("Historical candidate publication: VERIFIED", flush=True)

    # Associate historical observations with official Rubin exposures.

    import pyarrow.parquet as pq

    official = ev["context"]["official_visits"]

    require(official["status"] == "VERIFIED",
            "Official visit evidence unavailable")

    official_report = official["report"]
    parquet_hash = official_report["official_parquet_sha256"]

    day_obs = datetime.strptime(
        str(official_report["day_obs"]), "%Y%m%d"
    ).date().isoformat()

    parquet = (
        official_root
        / day_obs / (parquet_hash + ".parquet")
    )

    require(digest(parquet) == parquet_hash,
            "Official visit dataset fingerprint mismatch")

    require(digest(Path(official["reconciliation_path"])) == official["reconciliation_sha256"], "Official reconciliation fingerprint mismatch")
    official_rows = pq.read_table(parquet).to_pylist()
    require(all(r["day_obs"] == official_report["day_obs"] for r in official_rows), "Official date mismatch")

    visits = {
        str(r["visit_id"]): r for r in official_rows
    }

    require(len(visits) == len(official_rows),
            "Duplicate official visits")

    # Extract native measurements without replacing measured values.

    def measurement(sid, src, meta, state, origin_status):

        result = {
            "source_id": sid,
            "object_id": ident(src.get("diaObjectId")),
            "visit": ident(src.get("visit")),
            "detector": src.get("detector"),
            "band": src.get("band"),
            "state": state,
            "processed_mjd_tai": meta.get("processed"),
            "payload_sha256": meta.get("payload_sha256"),
            "detection_sha256": meta.get("detection_sha256"),
            "database_provenance": origin_status,
            "flags": {k: flag(src.get(k)) for k in FLAGS + EXTRA}
        }

        result.update({k: number(src.get(k)) for k in FIELDS})

        f = result["psfFlux"]
        e = result["psfFluxErr"]

        result["flux_over_uncertainty"] = (
            f/e if f is not None and e is not None and e > 0
            else None
        )

        v = visits.get(result["visit"])

        result["official_reference_visit"] = (
            {
                "reason": v.get("observation_reason"),
                "target": v.get("target_name"),
                "band": v.get("band"),
                "seeing": number(v.get("seeingFwhmGeom")),
                "sky_brightness": number(v.get("skyBrightness")),
                "five_sigma_depth": number(v.get("fiveSigmaDepth"))
            }
            if v is not None else None
        )

        return result

    reference_rows = []

    for sid, r in historical.items():

        src = r["src"]

        if ident(src.get("diaObjectId")) not in targets and sid not in extremes:
            continue

        m = reference_metadata[sid]

        reference_rows.append(measurement(
            sid, src,
            {
                "processed": m["processed_mjd_tai"],
                "payload_sha256": m["payload_sha256"],
                "detection_sha256": m["detection_sha256"]
            },
            "historical_reference",
            m["provenance_ok"]
        ))

    # One read-only snapshot and one archive pass.

    con = sqlite3.connect(
        db.resolve().as_uri() + "?mode=ro",
        uri=True, timeout=15
    )

    con.execute("PRAGMA query_only=ON")
    con.execute("BEGIN")

    current_rows = []
    snapshot_started = now()

    try:
        total = con.execute(
            "SELECT COUNT(*) FROM current"
        ).fetchone()[0]

        marks = ",".join("?" for _ in targets)
        query = f"""
            SELECT sid, processed, hash, payload, mjd, conflict
            FROM current
            WHERE CAST(
                json_extract(payload, '$.diaSource.diaObjectId')
                AS TEXT
            ) IN ({marks})
        """

        for sid, processed, detection_hash, raw, mjd, conflict in (
            con.execute(query, sorted(targets)) if targets else ()
        ):
            src, state, _ = classify(raw, conflict)

            require(str(src["diaSourceId"]) == sid,
                    f"Current identity mismatch: {sid}")

            require(abs(float(src["midpointMjdTai"]) - mjd) <= 1e-9,
                    f"Current observation epoch mismatch: {sid}")

            payload_hash = sha(raw)

            require(
                sha(json.dumps(src, sort_keys=True)) == detection_hash,
                f"Current detection hash mismatch: {sid}"
            )

            retained = con.execute("""
                SELECT 1 FROM versions
                WHERE sid=? AND processed=? AND hash=?
            """, (sid, processed, payload_hash)).fetchone()

            links = con.execute("""
                SELECT o.kind, f.sha256
                FROM origins o
                LEFT JOIN files f
                    ON o.path=f.path AND o.file_sha=f.sha256
                WHERE o.sid=? AND o.processed=? AND o.hash=?
            """, (sid, processed, payload_hash)).fetchall()

            linked = bool(
                retained and links and
                all(r[1] is not None for r in links)
            )

            result = measurement(
                sid, src,
                {
                    "processed": processed,
                    "payload_sha256": payload_hash,
                    "detection_sha256": detection_hash
                },
                state, linked
            )

            result["origin_kinds"] = sorted({r[0] for r in links})
            current_rows.append(result)

    finally:
        con.rollback()
        con.close()

    snapshot_finished = now()

    # Keep native TAI epochs and add UTC representations.
    from astropy.time import Time
    from astropy.utils import iers
    iers.conf.auto_download = False

    for rows in (reference_rows, current_rows):
        timed = [r for r in rows if r["midpointMjdTai"] is not None]

        if timed:
            utc = Time(
                [r["midpointMjdTai"] for r in timed],
                format="mjd", scale="tai"
            ).utc.isot.tolist()

            for r, t in zip(timed, utc):
                r["utc"] = t + "Z"

    summaries = {}

    for oid in sorted(targets):

        rr = [r for r in reference_rows if r["object_id"] == oid]
        cr = [r for r in current_rows if r["object_id"] == oid]

        active = [
            r for r in cr
            if r["state"] == "active" and r["database_provenance"]
        ]

        ids = {r["source_id"] for r in active}
        ref_ids = {r["source_id"] for r in rr}

        coords = [
            r for r in active
            if r["ra"] is not None and r["dec"] is not None
        ]

        coords.sort(key=lambda r: r["midpointMjdTai"])

        offsets = (
            [separation(coords[0], r) for r in coords]
            if coords else []
        )

        summaries[oid] = {
            "reference_detections": len(rr),
            "current_records": len(cr),
            "current_states": dict(Counter(r["state"] for r in cr)),
            "active_provenance_verified": len(active),
            "reference_ids_still_represented": len(ids & ref_ids),
            "reference_ids_not_in_active_object": sorted(ref_ids - ids),
            "distinct_visits": len({r["visit"] for r in active} - {None}),
            "utc_dates": sorted({r["utc"][:10] for r in active if "utc" in r}),
            "historical_candidate_bands": sorted(candidate_groups[oid]),
            "diagnostic_clear_missing_template": sum(diagnostic_clear(r) and r["templateMjdMean"] is None for r in active),
            "astrometric_offset_arcsec": stats(offsets),
            "photometric_bands": band_results(active),
            "quality_controlled_template_groups": controlled_bands(active),
            "quality_flags": {
                k: {
                    "set": sum(r["flags"][k] is True for r in active),
                    "clear": sum(r["flags"][k] is False for r in active),
                    "missing": sum(r["flags"][k] is None for r in active)
                }
                for k in FLAGS + EXTRA
            }
        }

    extreme_details = [
        r for r in reference_rows if r["source_id"] in extremes
    ]

    extreme_details.sort(key=lambda r: r["snr"], reverse=True)

    result = {
        "reference_sha256": reference_sha256,
        "reference_membership_sha256": sha(json.dumps(ev["measurements"], sort_keys=True, separators=(",", ":"))),
        "report_day": ev["report_day"],
        "status": "PASS",
        "historical_provenance_failures": sum(not r["provenance_ok"] for r in records),
        "current_target_provenance_failures": sum(not r["database_provenance"] for r in current_rows),
        "reference_measurements_replayed": len(records),
        "snapshot_started_utc": snapshot_started,
        "snapshot_finished_utc": snapshot_finished,
        "canonical_population": total,
        "candidate_generation": pub["generation"],
        "official_visit_sha256": parquet_hash,
        "object_summaries": summaries,
        "extreme_measurements": extreme_details,
        "reference_measurements": reference_rows,
        "current_measurements": current_rows,
        "limitations": [
            "Current archive history is separate from historical report membership.",
            "Database provenance does not replay raw acquisition files.",
            "Reduced chi-square is descriptive; systematic errors and covariance are not modeled.",
            "Astrometric offsets are descriptive, not a motion significance test.",
            "Difference flux is not total source luminosity.",
            "No external classification or image-level validation is implied.",
            "Negative difference flux is retained; the diagnostic subset is not a new acceptance criterion.",
            "A common template mean epoch does not prove identical template pixels or calibration.",
            "No new acceptance criteria, classifications or referrals are issued."
        ]
    }

    result["status"] = "REVIEW" if result["historical_provenance_failures"] or result["current_target_provenance_failures"] else "PASS"
    return result
