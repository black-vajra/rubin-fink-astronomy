#!/usr/bin/env python3
"""Nightly weather comparison with independently collected Rubin evidence."""

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from astropy.time import Time

import weather_report as weather

UTC = timezone.utc
HERE = Path(__file__).resolve().parent
ROOT = Path("/srv/research/data/rubin/meteorology/nights")
DB = Path("/srv/research/data/rubin/live/cumulative/measurements.sqlite3")


def publish(path, content):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(content)
    os.replace(tmp, path)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dmc_acquire(month):
    output = subprocess.check_output([
        sys.executable, str(HERE / "dmc_acquire.py"),
        "--month", month,
    ], text=True)

    paths = [
        Path(line.split(":", 1)[1].strip())
        for line in output.splitlines()
        if line.startswith("Evidence:")
    ]

    if len(paths) != 1:
        raise ValueError("DMC evidence path unavailable")

    path = paths[0]

    if not path.stem.endswith(weather.fingerprint(path)):
        raise ValueError("DMC evidence fingerprint mismatch")

    return path


def surface_evidence(start, end, reports):
    months = sorted({
        start.strftime("%Y-%m"),
        end.strftime("%Y-%m"),
    })

    sources = [dmc_acquire(month) for month in months]

    if len(sources) == 1:
        return sources[0], sources

    # Preserve original monthly files and create a derived,
    # fingerprinted cross-month dataset.
    documents = [json.loads(p.read_text()) for p in sources]
    combined = documents[0]
    rows = []

    for month, document in zip(months, documents):
        if document["timezone"] != "UTC":
            raise ValueError("Unexpected DMC timescale")

        station = document["datosEstaciones"]["estacion"]

        if station["codigoNacional"] != "300034":
            raise ValueError("DMC station mismatch")

        rows.extend(
            r for r in document["datosEstaciones"]["datos"]
            if r["momento"].startswith(month)
        )

    combined["datosEstaciones"]["datos"] = sorted(
        rows, key=lambda r: r["momento"]
    )

    data = json.dumps(combined, sort_keys=True).encode()
    path = reports / f"dmc-derived-{sha(data)}.json"
    publish(path, data)

    return path, sources


def slot(t):
    return t.replace(
        minute=t.minute // 10 * 10,
        second=0, microsecond=0
    ).isoformat()


def collected_observations(start, end):
    lo = float(Time(start).tai.mjd)
    hi = float(Time(end).tai.mjd)

    con = sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)
    con.execute("BEGIN")

    records = []
    rejected = Counter()

    try:
        for sid, processed, source_hash, payload, mjd in con.execute(
            """SELECT sid, processed, hash, payload, mjd
               FROM current
               WHERE mjd >= ? AND mjd < ? AND conflict = 0""",
            (lo, hi)
        ):
            d = json.loads(payload)["diaSource"]

            if d.get("isWithdrawn"):
                rejected["withdrawn"] += 1
                continue

            if sha(json.dumps(d, sort_keys=True).encode()) != source_hash:
                rejected["source_hash_mismatch"] += 1
                continue

            full_hash = sha(payload.encode())

            provenance = con.execute(
                """SELECT 1 FROM versions v
                   JOIN origins o
                   ON v.sid=o.sid
                   AND v.processed=o.processed
                   AND v.hash=o.hash
                   JOIN files f
                   ON f.path=o.path AND f.sha256=o.file_sha
                   WHERE v.sid=? AND v.processed=? AND v.hash=?
                   LIMIT 1""",
                (sid, processed, full_hash)
            ).fetchone()

            if not provenance:
                rejected["unverified_indexed_provenance"] += 1
                continue

            t = Time(
                mjd, format="mjd", scale="tai"
            ).utc.to_datetime(timezone=UTC)

            visit = d.get("visit", d.get("visitId"))

            records.append({
                "sid": sid,
                "visit": str(visit) if visit is not None else None,
                "band": d.get("band"),
                "midpoint_mjd_tai": mjd,
                "midpoint_utc": t.isoformat(),
                "processed_mjd_tai": processed,
                "source_hash": source_hash,
                "payload_hash": full_hash,
                "slot_utc": slot(t),
            })
    finally:
        con.close()

    return records, dict(rejected)


def morning(night, start, end, reports, date):
    cutoff = end - timedelta(hours=2)

    dmc, sources = surface_evidence(start, cutoff, reports)

    report = weather.build_report(
        night / "goes19/results",
        night / "goes19-height/results",
        dmc, start.isoformat(), cutoff.isoformat()
    )

    cod = weather.load_satellite(
        night / "goes19-codf/results", start, cutoff
    )

    phase = weather.load_satellite(
        night / "goes19-actpf/results", start, cutoff
    )

    records, rejected = collected_observations(start, cutoff)

    grouped = defaultdict(list)

    for record in records:
        grouped[record["slot_utc"]].append(record)

    surface = json.loads(dmc.read_text())
    surface_rows = [
        (weather.parse_utc(r["momento"] + "+00:00"), r)
        for r in surface["datosEstaciones"]["datos"]
    ]

    by_state = defaultdict(
        lambda: {"scans": 0, "detections": 0, "visits": set()}
    )

    dark_records = []
    matched = set()

    for row in report["observations"]:
        mask = row["mask"]
        key = (mask["satellite"], mask["start_utc"], mask["end_utc"])

        row["optical_depth"] = cod[key]
        row["cloud_phase"] = phase[key]

        t = weather.parse_utc(row["midpoint_utc"])
        s = slot(weather.parse_utc(mask["start_utc"]))
        matched.add(s)

        observations = grouped[s]

        visits = {
            r["visit"] for r in observations
            if r["visit"] not in (None, "0")
        }

        row["rubin_evidence"] = {
            "detections": len(observations),
            "distinct_visits": len(visits),
            "missing_visit_identifier": sum(
                r["visit"] in (None, "0") for r in observations
            ),
        }

        row["surface_nearest"] = None

        if surface_rows:
            st, sr = min(surface_rows, key=lambda x: abs(x[0] - t))
            offset = (st - t).total_seconds()

            if abs(offset) <= 900:
                row["surface_nearest"] = {
                    "timestamp_utc": st.isoformat(),
                    "offset_seconds": offset,
                    "measurements": sr,
                }

        if row["solar_period"] == "astronomical_darkness":
            result = by_state[row["combined_state"]]
            result["scans"] += 1
            result["detections"] += len(observations)
            result["visits"].update(visits)
            dark_records.append(row)

    if len(cod) != len(report["observations"]) or len(phase) != len(cod):
        raise ValueError("Supplemental product alignment mismatch")

    comparison = {
        state: {
            "scans": value["scans"],
            "detections": value["detections"],
            "distinct_visits": len(value["visits"]),
        }
        for state, value in sorted(by_state.items())
    }

    report["comparison_version"] = "0.1.0"
    report["dmc_provider_evidence"] = [
        {"path": str(p), "sha256": weather.fingerprint(p)}
        for p in sources
    ]
    report["rubin_records"] = records
    report["rubin_rejected_records"] = rejected
    report["unmatched_rubin_records"] = [
        r for r in records if r["slot_utc"] not in matched
    ]
    report["darkness_comparison"] = comparison
    report["rubin_operating_status"] = (
        "partial_collector_evidence_not_observatory_log"
    )
    report["limitations"].extend([
        "Rubin/Fink sampling is not complete observatory exposure coverage.",
        "No collected detections does not establish telescope inactivity.",
        "Comparison uses nominal ten-minute UTC scan bins.",
        "Surface measurements are matched within fifteen minutes.",
        "Cloud-motion and exploitable-window models remain uncalibrated.",
    ])

    data = json.dumps(
        report, indent=2, allow_nan=False
    ).encode()

    fingerprint = sha(data)
    evidence = reports / f"comparison-{fingerprint}.json"
    publish(evidence, data)

    lines = [
        f"# Rubin nightly weather and observability — {night.name}",
        "",
        f"Generated: {datetime.now(UTC).isoformat()}",
        f"Evidence: `{evidence}`",
        f"SHA256: `{fingerprint}`",
        "",
        "## Astronomical context",
        "",
        f"- Darkness begins: {report['astronomical_context']['darkness_start_utc']}",
        f"- Darkness ends: {report['astronomical_context']['darkness_end_utc']}",
        f"- Satellite scans: {len(report['observations'])} per product",
        f"- DMC observations: {report['surface']['full_window']['observations']}",
        f"- Verified Rubin detections: {len(records)}",
        f"- Excluded records: {rejected}",
        "",
        "## Darkness comparison",
        "",
        "| Satellite state | Scans | Rubin detections | Distinct visits |",
        "|---|---:|---:|---:|",
    ]

    for state, value in comparison.items():
        lines.append(
            f"| {state} | {value['scans']} | "
            f"{value['detections']} | {value['distinct_visits']} |"
        )

    lines.extend([
        "", "## Observational timeline", "",
        "| UTC | Sky state | Cloud fraction 5 km | Detections | Visits |",
        "|---|---|---:|---:|---:|",
    ])

    for row in dark_records:
        region = next(
            r for r in row["mask"]["regions"] if r["radius_km"] == 5
        )

        fraction = region["cloud_fraction"]
        fraction = "NA" if fraction is None else f"{fraction * 100:.1f}%"

        lines.append(
            f"| {row['midpoint_utc']} | {row['combined_state']} | "
            f"{fraction} | {row['rubin_evidence']['detections']} | "
            f"{row['rubin_evidence']['distinct_visits']} |"
        )

    lines.extend(["", "## Limitations", ""])
    lines.extend("- " + item for item in report["limitations"])

    markdown = "\n".join(lines).encode()

    publish(reports / f"comparison-{fingerprint}.md", markdown)
    publish(reports / "morning.md", markdown)

    destination = (
        Path.home() / "rubin-fink-astronomy/reports/daily"
        / date.strftime("%Y/%m/%d")
    )
    destination.mkdir(parents=True, exist_ok=True)

    publish(destination / "weather-observability.md", markdown)

    print("Report:", destination / "weather-observability.md")


def archive(night, end):
    if datetime.now(UTC) < end + timedelta(minutes=10):
        raise ValueError("Full acquisition window not yet complete")

    existing = list(night.glob("regional-manifest-*.json"))

    for path in existing:
        if not path.stem.endswith(weather.fingerprint(path)):
            continue

        manifest = json.loads(path.read_text())
        entries = manifest.get("entries", [])

        if len(entries) == 384 and all(
            e["scientific_reproduction"] == "PASS"
            and weather.fingerprint(night / e["archive_path"])
                == e["archive_sha256"]
            for e in entries
        ):
            print("Verified existing regional archive:", path)
            return

    subprocess.run([
        sys.executable,
        str(HERE / "goes_nightly_archive.py"),
        str(night)
    ], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["morning", "archive"])
    args = parser.parse_args()

    os.umask(0o007)

    if not os.path.ismount("/srv/research"):
        raise RuntimeError("Research storage unavailable")

    date = datetime.now(ZoneInfo("America/New_York")).date()
    end = datetime.combine(
        date, datetime.min.time(), UTC
    ).replace(hour=14)

    start = end - timedelta(hours=16)

    night = ROOT / (
        start.strftime("%Y-%m-%d") + "_" + end.strftime("%d")
    )

    reports = night / "reports"
    reports.mkdir(parents=True, exist_ok=True)

    if args.mode == "archive":
        archive(night, end)
    else:
        morning(night, start, end, reports, date)


if __name__ == "__main__":
    main()
