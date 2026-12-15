#!/usr/bin/env python3
"""RUB-MET consolidated astronomical weather assessment."""

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median, mean

from astro_context import (
    solar_altitudes,
    solar_boundaries,
    classify,
    parse_utc,
)

from site_reference import (
    LATITUDE, LONGITUDE, ELEVATION_M,
    SITE_NAME, OBSERVATORY_CODE,
    REFERENCE_VERSION, SOURCE_URL,
)

VERSION = "0.2.1"
RADII = (5, 10, 25, 50, 100)


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def statistics(values):
    values = [float(v) for v in values if v is not None]

    if not values:
        return {"count": 0, "minimum": None,
                "median": None, "mean": None,
                "maximum": None}

    return {
        "count": len(values),
        "minimum": min(values),
        "median": median(values),
        "mean": mean(values),
        "maximum": max(values),
    }


def resolve_source(directory, filename):
    """Resolve original evidence in supported directory layouts."""

    if (
        not isinstance(filename, str)
        or not filename
        or filename in (".", "..")
        or Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
        or not filename.endswith(".nc")
    ):
        raise ValueError(f"Invalid source filename: {filename!r}")

    candidates = (
        directory.parent / "raw" / filename,
        directory.parent / filename,
    )

    existing = [p for p in candidates if p.exists() or p.is_symlink()]

    if not existing:
        raise FileNotFoundError(
            f"Original evidence missing: {filename}; "
            f"searched {candidates}"
        )

    if len(existing) != 1:
        raise ValueError(
            f"Ambiguous original evidence: {existing}"
        )

    source = existing[0]

    if source.is_symlink() or not source.is_file():
        raise ValueError(
            f"Invalid original evidence file: {source}"
        )

    return source


def load_satellite(directory, start, end):
    records = {}

    for path in sorted(directory.glob("*.json")):
        d = json.loads(path.read_text())

        if d["schema_version"] != 1:
            raise ValueError("Unsupported satellite schema")

        timestamp = parse_utc(d["start_utc"])

        if not start <= timestamp < end:
            continue

        key = (
            d["satellite"],
            d["start_utc"],
            d["end_utc"],
        )

        if key in records:
            raise ValueError(f"Duplicate observation: {key}")

        source = resolve_source(directory, d["source_file"])

        if fingerprint(source) != d["source_sha256"]:
            raise ValueError(f"Source fingerprint mismatch: {source}")

        d["result_sha256"] = fingerprint(path)
        records[key] = d

    return records


def combined_state(mask, height):
    mc = mask["central_pixel"]
    hc = height["central_pixel"]

    acm = mc["acm"]
    ht = hc["cloud_top_m"]

    if mc["dqf"] != 0 or acm not in (0, 1, 2, 3):
        return "mask_indeterminate"

    if acm in (0, 1):
        if hc["dqf"] == 0 and ht is not None:
            return "local_clear_coarse_cloud_height"

        return "local_clear_or_probably_clear"

    if hc["dqf"] != 0 or ht is None:
        return "cloud_detected_height_indeterminate"

    return "cloud_detected_" + hc["summit_relation"]


def satellite_statistics(rows):
    counts = Counter(r["combined_state"] for r in rows)

    result = {
        "observations": len(rows),
        "combined_counts": dict(sorted(counts.items())),
        "combined_percentages": {
            k: 100 * v / len(rows)
            for k, v in sorted(counts.items())
        },
        "central_cloud_top_m": statistics(
            r["height"]["central_pixel"]["cloud_top_m"]
            for r in rows
            if r["height"]["central_pixel"]["dqf"] == 0
        ),
        "regions": {},
    }

    for radius in RADII:
        masks = [
            next(x for x in r["mask"]["regions"]
                 if x["radius_km"] == radius)
            for r in rows
        ]

        heights = [
            next(x for x in r["height"]["regions"]
                 if x["radius_km"] == radius)
            for r in rows
        ]

        result["regions"][str(radius)] = {
            "cloud_fraction": statistics(
                x["cloud_fraction"] for x in masks
            ),
            "valid_mask_fraction": statistics(
                x["valid_fraction"] for x in masks
            ),
            "regional_median_cloud_top_m": statistics(
                x["median_cloud_top_m"] for x in heights
            ),
            "good_height_fraction": statistics(
                x["good_height_fraction"] for x in heights
            ),
        }

    return result


SURFACE_FIELDS = {
    "temperature": ("temperatura", "°C"),
    "dew_point": ("puntoDeRocio", "°C"),
    "relative_humidity": ("humedadRelativa", "%"),
    "station_pressure": ("presionEstacion", "hPas."),
    "wind_10min": (
        "fuerzaDelVientoPromedio10Minutos", "kt"
    ),
    "minute_precipitation": ("aguaCaidaDelMinuto", "mm"),
    "rolling_24h_precipitation": ("aguaCaida24Horas", "mm"),
}


def numeric(value, unit):
    if value is None:
        return None

    match = re.fullmatch(
        r"\s*([+-]?\d+(?:\.\d+)?)\s*"
        + re.escape(unit) + r"\s*",
        value,
    )

    if match is None:
        raise ValueError(f"Unexpected measurement: {value!r}")

    return float(match.group(1))


def surface_statistics(records):
    result = {"observations": len(records), "measurements": {}}

    for name, (field, unit) in SURFACE_FIELDS.items():
        stats = statistics(
            numeric(r.get(field), unit) for r in records
        )

        stats["unit"] = unit
        stats["missing"] = len(records) - stats["count"]
        result["measurements"][name] = stats

    return result


def load_surface(path, start, end, dark_start, dark_end):
    digest = fingerprint(path)

    if not path.stem.endswith(digest):
        raise ValueError("DMC source fingerprint mismatch")

    data = json.loads(path.read_text())

    if data["timezone"] != "UTC":
        raise ValueError("Unexpected DMC timezone")

    station = data["datosEstaciones"]["estacion"]

    if station["codigoNacional"] != "300034":
        raise ValueError("Unexpected DMC station")

    records = {}

    for row in data["datosEstaciones"]["datos"]:
        t = parse_utc(row["momento"] + "+00:00")

        if not start <= t < end:
            continue

        if t in records:
            raise ValueError(f"Duplicate DMC record: {t}")

        records[t] = row

    expected = set()
    t = start

    while t < end:
        expected.add(t)
        t += timedelta(minutes=15)

    dark_records = [
        r for t, r in records.items()
        if dark_start <= t < dark_end
    ]

    return {
        "station": station,
        "source_sha256": digest,
        "source_file": path.name,
        "expected_observations": len(expected),
        "missing_slots_utc": [
            t.isoformat() for t in sorted(expected - records.keys())
        ],
        "unexpected_slots_utc": [
            t.isoformat() for t in sorted(records.keys() - expected)
        ],
        "full_window": surface_statistics(records.values()),
        "darkness": surface_statistics(dark_records),
    }


def build_report(mask_dir, height_dir, dmc_path, start, end):
    begin = parse_utc(start)
    finish = parse_utc(end)

    mask = load_satellite(mask_dir, begin, finish)
    height = load_satellite(height_dir, begin, finish)

    if not mask or mask.keys() != height.keys():
        raise ValueError("Incomplete satellite product alignment")

    boundaries = solar_boundaries(start, end)

    dark_start, = [
        parse_utc(b["utc"]) for b in boundaries
        if b["threshold_deg"] == -18
        and b["direction"] == "descending"
    ]

    dark_end, = [
        parse_utc(b["utc"]) for b in boundaries
        if b["threshold_deg"] == -18
        and b["direction"] == "ascending"
    ]

    keys = sorted(mask)

    midpoints = [
        parse_utc(k[1]) +
        (parse_utc(k[2]) - parse_utc(k[1])) / 2
        for k in keys
    ]

    altitudes = solar_altitudes(midpoints)
    rows = []

    for key, midpoint, altitude in zip(keys, midpoints, altitudes):
        m, h = mask[key], height[key]

        for field in ("target_latitude", "target_longitude"):
            if m[field] != h[field]:
                raise ValueError("Target coordinate mismatch")

        if (m["target_latitude"], m["target_longitude"]) != (
            LATITUDE, LONGITUDE
        ):
            raise ValueError("Unexpected astronomical target")

        if (h["summit_reference_m"],
            h["comparison_margin_m"]) != (ELEVATION_M, 500.0):
            raise ValueError("Unexpected summit comparison parameters")

        rows.append({
            "midpoint_utc": midpoint.isoformat(),
            "solar_altitude_deg": float(altitude),
            "solar_period": classify(altitude),
            "combined_state": combined_state(m, h),
            "mask": m,
            "height": h,
        })

    darkness = [
        r for r in rows
        if r["solar_period"] == "astronomical_darkness"
    ]

    expected_count = int(
        (finish - begin).total_seconds() / 600
    )

    expected_slots = {
        begin + timedelta(minutes=10*i)
        for i in range(expected_count)
    }

    actual_slots = {
        parse_utc(k[1]).replace(second=0, microsecond=0)
        for k in keys
    }

    if actual_slots != expected_slots or len(keys) != expected_count:
        raise ValueError("Satellite temporal coverage mismatch")

    return {
        "schema_version": 1,
        "report_version": VERSION,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "window_start_utc": start,
        "window_end_utc": end,
        "site_reference": {
            "version": REFERENCE_VERSION,
            "name": SITE_NAME,
            "observatory_code": OBSERVATORY_CODE,
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "elevation_m": ELEVATION_M,
            "source": SOURCE_URL,
        },
        "astronomical_context": {
            "boundaries": boundaries,
            "darkness_start_utc": dark_start.isoformat(),
            "darkness_end_utc": dark_end.isoformat(),
            "darkness_hours": (
                dark_end - dark_start
            ).total_seconds() / 3600,
            "classification_time": "scan_midpoint",
            "period_counts": dict(Counter(
                r["solar_period"] for r in rows
            )),
        },
        "satellite": {
            "expected_pairs": expected_count,
            "validated_pairs": len(rows),
            "full_window": satellite_statistics(rows),
            "darkness": satellite_statistics(darkness),
        },
        "surface": load_surface(
            dmc_path, begin, finish, dark_start, dark_end
        ),
        "observations": rows,
        "rubin_operating_status": "unverified",
        "limitations": [
            "Uncorrected cloud parallax",
            "Cloud-top height does not establish optical depth",
            "Different spatial resolutions between products",
            "Surface station is not located at Rubin",
            "Scan fractions are not observing-time losses",
            "Historical precipitation samples are not rainfall totals",
            "Site parameters use the published Rubin reference",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    for name in ("mask_dir", "height_dir", "dmc_path"):
        parser.add_argument(name, type=Path)

    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)

    args = parser.parse_args()

    report = build_report(
        args.mask_dir,
        args.height_dir,
        args.dmc_path,
        args.start,
        args.end,
    )

    print(json.dumps(report, indent=2, allow_nan=False))
