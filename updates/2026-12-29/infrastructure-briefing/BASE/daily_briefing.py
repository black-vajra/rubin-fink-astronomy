#!/usr/bin/env python3

import argparse
import hashlib
import json
import math
import os
import sqlite3
import statistics

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from astropy.time import Time
from briefing_context import collect_context, render_context
from population_briefing import build as build_population, render as render_population
from selection_briefing import build as build_selection, render as render_selection
from recurrence_briefing import build as build_recurrence, render as render_recurrence
from euclid_briefing import build as build_euclid, render as render_euclid
from radio_briefing import build as build_radio, render as render_radio
from operations_briefing import build as build_operations, render as render_operations
from weather_calibration_briefing import build as build_weather_calibration, render as render_weather_calibration
from integrity_briefing import build as build_integrity, render as render_integrity
from interpretation_briefing import build as build_interpretation, render as render_interpretation
from infrastructure_briefing import build as build_infrastructure, render as render_infrastructure
from infrastructure_briefing import render_daily_security


HOME = Path.home()
TZ = ZoneInfo("America/New_York")
UTC = timezone.utc

DB = HOME / "rubin-live/cumulative/measurements.sqlite3"
PRODUCTION = HOME / "rubin-fink-astronomy"

FLAGS = (
    "isNegative",
    "isDipole",
    "trail_flag",
    "centroid_flag",
    "psfFlux_flag",
    "pixelFlags_saturated",
    "pixelFlags_cr",
    "pixelFlags_edge",
    "pixelFlags_injected",
    "pixelFlags_streak",
)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def atomic_write(path, content):
    temporary = path.with_name(
        f".{path.name}.{os.getpid()}.tmp"
    )
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=datetime.now(TZ).date().isoformat(),
    )
    parser.add_argument("--mode", choices=("morning", "afternoon", "evening"), default="morning")
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()

    day = date.fromisoformat(args.date)
    previous = day - timedelta(days=1)

    start = datetime.combine(previous, time(17), TZ)
    end = datetime.combine(day, time(9), TZ)
    briefing_time = {
        "morning": time(9, 30),
        "afternoon": time(13, 20),
        "evening": time(18, 15),
    }[args.mode]
    scheduled = datetime.combine(day, briefing_time, TZ)
    mode_title = (
        "Evening Summary" if args.mode == "evening"
        else args.mode.capitalize() + " Briefing"
    )

    start_tai = float(Time(start).tai.mjd)
    end_tai = float(Time(end).tai.mjd)

    snapshot_started = datetime.now(UTC)

    bands = Counter()
    flags = Counter()
    missing_flags = Counter()
    objects = Counter()
    origins = Counter()
    hours = Counter()
    visits = set()

    snrs = []
    extremes = []
    evidence = []

    conflict_count = 0
    invalid_count = 0
    provenance_failures = 0
    consistent_origin_count = 0

    con = sqlite3.connect(
        DB.as_uri() + "?mode=ro",
        uri=True,
        timeout=30,
    )

    try:
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")

        cumulative_count = con.execute(
            "SELECT COUNT(*) FROM current"
        ).fetchone()[0]

        rows = con.execute("""
            SELECT sid, processed, hash, payload, mjd, conflict
            FROM current
            WHERE mjd >= ? AND mjd < ?
            ORDER BY mjd, sid
        """, (start_tai, end_tai))

        for sid, processed, detection_hash, raw, mjd, conflict in rows:

            if conflict:
                conflict_count += 1
                continue

            payload_hash = sha256(raw.encode("utf-8"))

            try:
                payload = json.loads(raw)
                src = payload["diaSource"]

                native_mjd = src["midpointMjdTai"]

                if str(src["diaSourceId"]) != str(sid):
                    raise ValueError("Source identity mismatch")

                if not finite_number(native_mjd):
                    raise ValueError("Invalid native observation time")

                if abs(native_mjd - mjd) > 1e-9:
                    raise ValueError("Observation time mismatch")

            except (ValueError, KeyError, TypeError):
                invalid_count += 1
                continue

            version_ok = bool(con.execute("""
                SELECT 1 FROM versions
                WHERE sid = ? AND processed = ? AND hash = ?
                LIMIT 1
            """, (sid, processed, payload_hash)).fetchone())

            registered = con.execute("""
                SELECT o.kind, o.file_sha, f.sha256
                FROM origins AS o
                LEFT JOIN files AS f
                  ON f.path = o.path
                 AND f.sha256 = o.file_sha
                WHERE o.sid = ?
                  AND o.processed = ?
                  AND o.hash = ?
            """, (sid, processed, payload_hash)).fetchall()

            provenance_ok = (
                version_ok
                and bool(registered)
                and all(item[2] is not None for item in registered)
            )

            if provenance_ok:
                consistent_origin_count += 1
            else:
                provenance_failures += 1

            kinds = sorted({
                item[0] for item in registered
                if item[0] is not None
            })

            for kind in kinds:
                origins[kind] += 1

            band = str(src.get("band") or "unknown")
            bands[band] += 1

            obj = src.get("diaObjectId")
            if obj not in (None, 0, "0", ""):
                objects[str(obj)] += 1

            visit = src.get("visit")
            if visit is not None:
                visits.add(str(visit))

            for flag in FLAGS:
                value = src.get(flag)
                if value is None:
                    missing_flags[flag] += 1
                elif value is True or value == 1:
                    flags[flag] += 1

            snr = src.get("snr")

            if finite_number(snr):
                snrs.append(float(snr))
                extremes.append({
                    "sid": str(sid),
                    "dia_object_id": (
                        str(obj) if obj is not None else None
                    ),
                    "band": band,
                    "snr": float(snr),
                    "mjd_tai": mjd,
                    "provenance_ok": provenance_ok,
                })

            evidence.append({
                "sid": str(sid),
                "mjd_tai": mjd,
                "processed_mjd_tai": processed,
                "detection_sha256": detection_hash,
                "payload_sha256": payload_hash,
                "version_ok": version_ok,
                "provenance_ok": provenance_ok,
                "origins": [
                    {
                        "kind": item[0],
                        "file_sha256": item[1],
                        "registered": item[2] is not None,
                    }
                    for item in registered
                ],
            })

        historical_counts = []

        for offset in range(1, 8):
            historical_day = day - timedelta(days=offset)
            historical_start = datetime.combine(
                historical_day - timedelta(days=1), time(17), TZ
            )
            historical_end = datetime.combine(
                historical_day, time(9), TZ
            )

            lo = float(Time(historical_start).tai.mjd)
            hi = float(Time(historical_end).tai.mjd)

            total, conflicts = con.execute("""
                SELECT COUNT(*),
                       COALESCE(SUM(CASE WHEN conflict != 0
                                         THEN 1 ELSE 0 END), 0)
                FROM current
                WHERE mjd >= ? AND mjd < ?
            """, (lo, hi)).fetchone()

            historical_counts.append({
                "day": historical_day.isoformat(),
                "nonconflicting": total - conflicts,
                "conflicts": conflicts,
            })

        con.rollback()

    finally:
        con.close()

    if evidence:
        utc_times = Time(
            [row["mjd_tai"] for row in evidence],
            format="mjd",
            scale="tai",
        ).utc.to_datetime(timezone=UTC)

        for row, epoch in zip(evidence, utc_times):
            row["observation_utc"] = epoch.isoformat()
            hours[epoch.strftime("%Y-%m-%d %H:00")] += 1

        first_obs = utc_times[0].isoformat()
        last_obs = utc_times[-1].isoformat()

    else:
        first_obs = None
        last_obs = None

    generated = datetime.now(UTC)

    weather = (
        PRODUCTION / "reports/daily"
        / day.strftime("%Y/%m/%d")
        / "weather-observability.md"
    )

    weather_hash = (
        sha256(weather.read_bytes())
        if weather.is_file() else None
    )

    late_run = (
        snapshot_started < scheduled.astimezone(UTC)
        or snapshot_started
        > scheduled.astimezone(UTC) + timedelta(minutes=5)
    )

    morning_comparison = None

    if args.mode == "afternoon":
        morning_dir = (
            args.output_root / day.strftime("%Y/%m/%d") / "evidence"
        )

        candidates = sorted(morning_dir.glob("morning-*.json"))

        if candidates:
            baseline_file = candidates[-1]
            baseline_raw = baseline_file.read_bytes()
            baseline = json.loads(baseline_raw)

            if (baseline.get("mode") == "morning"
                    and baseline.get("report_day") == day.isoformat()):

                before = {
                    row["sid"]: row["payload_sha256"]
                    for row in baseline["measurements"]
                }
                after = {
                    row["sid"]: row["payload_sha256"]
                    for row in evidence
                }

                morning_comparison = {
                    "baseline": baseline_file.name,
                    "baseline_sha256": sha256(baseline_raw),
                    "baseline_snapshot_utc": baseline["snapshot_started_utc"],
                    "baseline_retrospective": baseline["late_or_retrospective"],
                    "new_ids": sorted(after.keys() - before.keys()),
                    "removed_ids": sorted(before.keys() - after.keys()),
                    "revised_ids": sorted(
                        sid for sid in before.keys() & after.keys()
                        if before[sid] != after[sid]
                    ),
                }

    context = collect_context(day, visits, args.output_root)

    report = {
        "schema_version": 1,
        "mode": args.mode,
        "report_day": day.isoformat(),
        "snapshot_started_utc": snapshot_started.isoformat(),
        "generated_utc": generated.isoformat(),
        "scheduled_eastern": scheduled.isoformat(),
        "late_or_retrospective": late_run,
        "observation_window_utc": [
            start.astimezone(UTC).isoformat(),
            end.astimezone(UTC).isoformat(),
        ],
        "observation_window_mjd_tai": [start_tai, end_tai],
        "cumulative_count": cumulative_count,
        "night_count": len(evidence),
        "conflicts": conflict_count,
        "invalid_records": invalid_count,
        "provenance_consistent": consistent_origin_count,
        "provenance_failures": provenance_failures,
        "first_observation_utc": first_obs,
        "last_observation_utc": last_obs,
        "bands": dict(bands),
        "hours_utc": dict(sorted(hours.items())),
        "origin_kinds": dict(origins),
        "distinct_visits": len(visits),
        "distinct_dia_objects": len(objects),
        "flags": dict(flags),
        "missing_flags": dict(missing_flags),
        "snr_count": len(snrs),
        "snr_median": statistics.median(snrs) if snrs else None,
        "snr_max": max(snrs) if snrs else None,
        "top_objects": objects.most_common(10),
        "extreme_snr": sorted(
            extremes,
            key=lambda row: row["snr"],
            reverse=True,
        )[:5],
        "weather_report_sha256": weather_hash,
        "historical_counts": historical_counts,
        "morning_comparison": morning_comparison,
        "context": context,
        "measurements": evidence,
    }

    output = args.output_root / day.strftime("%Y/%m/%d")
    evidence_dir = output / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    generation = generated.strftime("%Y%m%dT%H%M%S%fZ")
    evidence_file = evidence_dir / f"{args.mode}-{generation}.json"

    try:
        report["population_accounting"] = build_population(report, output, generation)
    except Exception as exc:
        report["population_accounting"] = {"status": "UNAVAILABLE", "reason": str(exc)}
        print("Population accounting unavailable:", exc)

    report["observational_selection"] = build_selection(report, output, generation)

    report["recurring_object_investigation"] = build_recurrence(report, output, generation)

    report["euclid_scientific_evidence"] = build_euclid(report, output, generation)

    report["radio_followup"] = build_radio(report, output, generation)

    report["rubin_operations"] = build_operations(report, output, generation)

    report["weather_calibration"] = build_weather_calibration(report, output, generation)

    report["scientific_integrity"] = build_integrity(report, output, generation)

    report["scientific_interpretation"] = build_interpretation(report, output, generation)
    report["infrastructure_availability"] = build_infrastructure(report, output, generation)

    serialized = json.dumps(
        report,
        indent=2,
        allow_nan=False,
    ) + "\n"

    with evidence_file.open("x", encoding="utf-8") as handle:
        handle.write(serialized)

    digest = sha256(serialized.encode("utf-8"))

    lines = [
        f"# Rubin/Fink {mode_title} — {day}",
        "",
        f"- Generated UTC: {generated.isoformat()}",
        f"- Snapshot started UTC: {snapshot_started.isoformat()}",
        f"- Scheduled Eastern: {scheduled.isoformat()}",
        f"- Retrospective or late run: {late_run}",
        f"- Observation window Eastern: {start} to {end}",
        f"- Evidence: `evidence/{evidence_file.name}`",
        f"- Evidence SHA256: `{digest}`",
        *render_interpretation(report["scientific_interpretation"]),
        "## Acquisition and scientific population",
        "",
        f"- Cumulative canonical detections: {cumulative_count:,}",
        f"- Valid non-conflicting overnight records: {len(evidence):,}",
        f"- Overnight quarantined conflicts: {conflict_count}",
        f"- Invalid records: {invalid_count}",
        f"- Provenance linkage passed: {consistent_origin_count:,}",
        f"- Provenance linkage failures: {provenance_failures}",
        f"- Distinct visits: {len(visits)}",
        f"- Distinct nonzero DIA objects: {len(objects):,}",
        f"- First observation UTC: {first_obs}",
        f"- Latest observation UTC: {last_obs}",
        "",
        "## Hourly detection activity",
        "",
        "| UTC hour | Detections |",
        "|---|---:|",
    ]

    for hour, count in sorted(hours.items()):
        lines.append(f"| {hour} | {count:,} |")

    lines += [
        "",
        "## Previous seven observing windows",
        "",
        "| Ending date (Eastern) | Non-conflicting | Conflicts |",
        "|---|---:|---:|",
    ]

    for row in historical_counts:
        lines.append(
            f"| {row['day']} | {row['nonconflicting']:,} | "
            f"{row['conflicts']} |"
        )

    lines += [
        "",
        "Historical counts use the current archive, not reconstructed",
        "historical receipt snapshots. Zero records does not establish",
        "zero telescope activity.",
    ]

    if args.mode == "afternoon":
        lines += ["", "## Changes since morning", ""]

        if morning_comparison:
            mc = morning_comparison
            lines += [
                f"- Baseline snapshot UTC: {mc['baseline_snapshot_utc']}",
                f"- Baseline retrospective: {mc['baseline_retrospective']}",
                f"- Added source IDs: {len(mc['new_ids']):,}",
                f"- Removed source IDs: {len(mc['removed_ids']):,}",
                f"- Revised payloads: {len(mc['revised_ids']):,}",
                "- Exact affected IDs are preserved in the evidence package.",
            ]
        else:
            lines.append("- Morning baseline unavailable.")

    lines += [
        "",
        "## Photometric bands",
        "",
        "| Band | Detections |",
        "|---|---:|",
    ]

    for band, count in sorted(bands.items()):
        lines.append(f"| {band} | {count:,} |")

    lines += [
        "",
        "## Acquisition origins",
        "",
        "A detection may have multiple acquisition origins.",
        "",
    ]

    for kind, count in origins.most_common():
        lines.append(f"- {kind}: {count:,}")

    lines += [
        "",
        "## Measurement quality",
        "",
        f"- Finite SNR measurements: {len(snrs):,}",
        f"- Median SNR: {report['snr_median']}",
        f"- Maximum SNR: {report['snr_max']}",
        "",
        "| Quality flag | Set | Missing |",
        "|---|---:|---:|",
    ]

    for flag in FLAGS:
        lines.append(
            f"| {flag} | {flags[flag]} | {missing_flags[flag]} |"
        )

    lines += [
        "",
        "## Frequently observed DIA objects",
        "",
        "| DIA object ID | Detections |",
        "|---|---:|",
    ]

    for obj, count in report["top_objects"]:
        lines.append(f"| {obj} | {count} |")

    lines += [
        "",
        "## Extreme SNR measurements for review",
        "",
        "| Source ID | Band | SNR | Provenance linked |",
        "|---|---|---:|---|",
    ]

    for row in report["extreme_snr"]:
        lines.append(
            f"| {row['sid']} | {row['band']} | "
            f"{row['snr']:.2f} | {row['provenance_ok']} |"
        )

    lines += [
        "",
        "## Meteorology and observability",
        "",
        (
            f"- Weather report present; SHA256: `{weather_hash}`"
            if weather_hash else
            "- Weather report unavailable."
        ),
        "- Weather interpretation remains a separate evidence product.",
        "",
        "## Scientific limitations",
        "",
        "- Local receipt does not establish complete telescope coverage.",
        "- A retrospective run cannot reconstruct historical receipt state.",
        "- Missing detections do not establish telescope inactivity.",
        "- Extreme SNR and recurrence do not establish astronomical novelty.",
        "- Complete-payload provenance linkage is database-level only.",
        "- Detection-only and full-payload hashes replayed from retained database versions; see selection evidence.",
        "- Original acquisition-file checksum replay is bounded; see scientific evidence integrity."
        "- Existing moving-object acceptance criteria remain unchanged.",
        "",
    ]

    lines.extend(render_population(report["population_accounting"]))
    lines.extend(render_selection(report["observational_selection"]))
    lines.extend(render_recurrence(report["recurring_object_investigation"]))
    lines.extend(render_euclid(report["euclid_scientific_evidence"]))
    lines.extend(render_radio(report["radio_followup"]))
    lines.extend(render_operations(report["rubin_operations"]))
    lines.extend(render_weather_calibration(report["weather_calibration"]))
    lines.extend(render_integrity(report["scientific_integrity"]))
    if args.mode == "evening":
        lines.extend(render_daily_security(report["infrastructure_availability"]))
    else:
        lines.extend(render_infrastructure(report["infrastructure_availability"]))
    lines.extend(render_context(context, args.mode))

    destination = output / (
        "evening-summary.md" if args.mode == "evening"
        else f"{args.mode}-briefing.md"
    )
    atomic_write(destination, "\n".join(lines))

    print(f"{mode_title} generated:", destination)
    print("Evidence:", evidence_file)
    print("Evidence SHA256:", digest)
    print("Overnight records:", len(evidence))
    print("Provenance failures:", provenance_failures)
    print("Invalid records:", invalid_count)


if __name__ == "__main__":
    main()
