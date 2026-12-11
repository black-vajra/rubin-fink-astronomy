#!/usr/bin/env python3
"""Euclid targeted scientific acquisition, version 0.1.2."""

import csv
import io
import json
import math
import hashlib
import sqlite3
import argparse
import time
from euclid_storage import connect, check, lock, parse, identifier, import_supplementary
import urllib.parse
import urllib.request

from pathlib import Path
from datetime import datetime, timezone


VERSION = "0.1.2"

ROOT = Path.home() / "rubin-euclid"
DB = ROOT / "euclid.sqlite3"

TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
SIA = "https://irsa.ipac.caltech.edu/SIA"

CATALOGS = {
    f"euclid_dr1_mer_catalogue_{mode}":
    f"euclid_dr1_mer_catalogue_{mode}.moc.fits"
    for mode in (
        "wide_survey", "wide_mode",
        "deep_survey", "deep_mode"
    )
}

CATALOGS["euclid_q1_mer_catalogue"] = \
    "euclid_q1.moc.fits"

IMAGE_MAPS = (
    "euclid_dr1_wide.moc.moc.fits",
    "euclid_dr1_deep.moc.moc.fits",
    "euclid_q1.moc.fits",
)

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def load_maps(con):
    from mocpy import MOC
    maps = {}
    hashes = {}

    for name, sha, relative in con.execute("""
        SELECT catalog, sha256, raw_path
        FROM coverage_maps
        ORDER BY retrieved_utc
    """):
        path = ROOT / relative

        if digest(path.read_bytes()) != sha:
            raise RuntimeError(
                f"Coverage checksum mismatch: {path}"
            )

        maps[name] = MOC.from_fits(str(path))
        hashes[name] = sha

    required = set(CATALOGS.values()) | set(IMAGE_MAPS)

    if not required.issubset(maps):
        raise RuntimeError("Missing required coverage maps")

    return maps, hashes

def overlaps(moc, ra, dec, radius):
    from mocpy import MOC
    from astropy.coordinates import Angle, Longitude, Latitude
    import astropy.units as u
    cone = MOC.from_cone(
        lon=Longitude(ra, unit=u.deg),
        lat=Latitude(dec, unit=u.deg),
        radius=Angle(radius, unit=u.arcsec),
        max_depth=15,
    )

    return not moc.intersection(cone).empty()

def separation(ra1, dec1, ra2, dec2):
    a, b, c, d = map(
        math.radians, (ra1, dec1, ra2, dec2)
    )

    h = (
        math.sin((b-d)/2)**2
        + math.cos(b)*math.cos(d)
        * math.sin((a-c)/2)**2
    )

    return math.degrees(
        2*math.asin(math.sqrt(
            min(1.0, max(0.0, h))
        ))
    ) * 3600

def acquire(con, target, interface, catalog,
            endpoint, params, directory):

    label = catalog or "image-coverage"
    path = directory / (label + ".csv")

    url = endpoint + "?" + urllib.parse.urlencode(params)

    metadata = {
        "url": url,
        "requested_utc": utc_now(),
        "target_id": target,
        "interface": interface,
        "catalog": catalog,
    }

    result = {
        "interface": interface,
        "catalog": catalog,
    }

    started = time.monotonic()
    print("REQUEST:", target, label, flush=True)
    with con:
        aid = con.execute("INSERT INTO acquisition_attempts(target_id,interface,catalog,url,raw_path,started_utc,status) VALUES(?,?,?,?,?,?,?)", (target,interface,catalog,url,str(path.relative_to(ROOT)),utc_now(),"STARTED")).lastrowid
    data = None
    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Rubin-Euclid-Research/0.1"
            }
        )

        with urllib.request.urlopen(
            request, timeout=120
        ) as response:
            data = response.read(32*1024*1024 + 1)

        path.write_bytes(data)

        if len(data) > 32*1024*1024:
            raise ValueError("Response exceeds size limit")

        print("RECEIVED:", len(data), "bytes", flush=True)
        required = ({"object_id", "ra", "dec"} if interface == "TAP" else {"obs_collection", "obs_id", "access_url", "instrument_name"})
        header, rows, repaired = parse(data, required, repair=interface == "SIA2")
        if repaired:
            derived = path.with_name(path.stem + "-repaired.csv")
            with derived.open("x", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=header)
                writer.writeheader(); writer.writerows(rows)
            if parse(derived.read_bytes(), required)[1] != rows:
                raise ValueError("Repair round-trip mismatch")
            metadata["repair"] = {"method": "cloud_access JSON fragment rejoin", "rows": repaired, "raw_sha256": digest(data), "derived_path": str(derived.relative_to(ROOT)), "derived_sha256": digest(derived.read_bytes())}
        status = "ROWS_RETURNED" if rows else "ZERO_ROWS"

        with con:
            cur = con.execute("""
                INSERT INTO queries (
                    target_id, interface, catalog,
                    raw_path, sha256, imported_utc,
                    row_count, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                target, interface, catalog,
                str(path.relative_to(ROOT)),
                digest(data), utc_now(),
                len(rows), status
            ))

            qid = cur.lastrowid

            for number, row in enumerate(rows):
                if interface == "TAP":
                    oid = identifier(row["object_id"])
                    ra, dec = float(row["ra"]), float(row["dec"])
                    if not (0 <= ra < 360 and -90 <= dec <= 90):
                        raise ValueError("Invalid source coordinates")

                    if not oid:
                        raise ValueError("Empty Euclid ID")

                    con.execute("""
                        INSERT OR IGNORE INTO catalog_sources
                        VALUES (?, ?, ?, ?)
                    """, (
                        catalog, oid,
                        float(row["ra"]),
                        float(row["dec"])
                    ))

                    con.execute("""
                        INSERT INTO catalog_matches
                        VALUES (?, ?, ?, ?)
                    """, (
                        qid, catalog, oid, json.dumps(row)
                    ))

                else:
                    con.execute("""
                        INSERT INTO image_products
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        qid, number,
                        row.get("obs_collection"),
                        row.get("obs_id"),
                        row.get("instrument_name"),
                        row.get("access_url"),
                        json.dumps(row)
                    ))

        result.update(
            status=status,
            rows=len(rows),
            sha256=digest(data),
            repaired_rows=repaired,
        )

        if interface == "TAP":
            result["cap_reached"] = len(rows) >= 100

    except Exception as exc:
        result.update(
            status="QUERY_FAILED",
            error=str(exc),
        )

    result["elapsed_seconds"] = round(time.monotonic()-started, 3)
    with con:
        con.execute("UPDATE acquisition_attempts SET completed_utc=?,status=?,error=?,sha256=?,bytes=? WHERE attempt_id=?", (utc_now(),result["status"],result.get("error"),digest(data) if data is not None else None,len(data) if data is not None else None,aid))
    metadata["result"] = result
    metadata["completed_utc"] = utc_now()

    path.with_suffix(".json").write_text(
        json.dumps(metadata, indent=2)
    )

    return result

def run():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--coverage-only", action="store_true"
    )
    parser.add_argument(
        "--include-control", action="store_true"
    )
    parser.add_argument(
        "--radius", type=float, default=10.0
    )

    parser.add_argument("--init-only", action="store_true")
    parser.add_argument("--import-supplementary", action="store_true")
    parser.add_argument("--target", action="append")
    args = parser.parse_args()

    if not 0 < args.radius <= 60:
        parser.error("Radius must be within 0–60 arcsec")

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    con = connect(ROOT)
    if args.init_only or args.import_supplementary:
        if args.import_supplementary:
            import_supplementary(con, ROOT)
        check(con)
        con.close()
        print("Database integrity and foreign keys: PASS")
        return 0
    (ROOT / "reports").mkdir(exist_ok=True)

    maps, hashes = load_maps(con)

    report = {
        "version": VERSION,
        "started_utc": utc_now(),
        "radius_arcsec": args.radius,
        "coverage_only": args.coverage_only,
        "coverage_map_hashes": hashes,
        "targets": [],
    }

    targets = list(con.execute("""
        SELECT target_id, name, ra, dec
        FROM targets ORDER BY target_id
    """))

    if args.target and not set(args.target).issubset({t[0] for t in targets}):
        parser.error("Unknown target")
    print("=== EUCLID ACQUISITION", VERSION, "===", flush=True)

    for target, name, ra, dec in targets:

        if args.target and target not in args.target:
            continue
        if target.startswith("control:") \
                and not args.include_control:
            continue

        print("\nTARGET:", target, name)

        directory = (
            ROOT / "raw" / "runs" / stamp
            / target.replace(":", "_")
        )

        directory.mkdir(parents=True, exist_ok=True)

        coverage = {
            label: overlaps(
                moc, ra, dec, args.radius
            )
            for label, moc in maps.items()
        }

        entry = {
            "target_id": target,
            "name": name,
            "ra": ra,
            "dec": dec,
            "coverage": coverage,
            "queries": [],
        }

        for label, inside in sorted(coverage.items()):
            print(
                "OVERLAP" if inside else "OUTSIDE",
                label
            )

        if not any(coverage.values()):
            entry["status"] = "OUTSIDE_CACHED_FOOTPRINT"

        elif args.coverage_only:
            entry["status"] = "COVERAGE_OVERLAP"

        else:
            for catalog, mapname in CATALOGS.items():

                if not coverage[mapname]:
                    continue

                adql = f"""
                SELECT TOP 100 *
                FROM {catalog}
                WHERE 1=CONTAINS(
                    POINT('ICRS',ra,dec),
                    CIRCLE(
                        'ICRS',{ra},{dec},
                        {args.radius/3600}
                    )
                )
                """

                result = acquire(
                    con, target, "TAP", catalog, TAP,
                    {
                        "REQUEST": "doQuery",
                        "LANG": "ADQL",
                        "FORMAT": "CSV",
                        "QUERY": adql,
                    },
                    directory
                )

                entry["queries"].append(result)
                print(result, flush=True)

            if any(coverage[m] for m in IMAGE_MAPS):
                result = acquire(
                    con, target, "SIA2", None, SIA,
                    {
                        "POS": (
                            f"CIRCLE {ra} {dec} "
                            f"{args.radius/3600}"
                        ),
                        "FACILITY": "Euclid",
                        "RESPONSEFORMAT": "CSV",
                    },
                    directory
                )

                entry["queries"].append(result)
                print(result, flush=True)

            if any(
                q["status"] == "QUERY_FAILED"
                for q in entry["queries"]
            ) or any(q.get("cap_reached") for q in entry["queries"]):
                entry["status"] = "ACQUISITION_INCOMPLETE"

            elif any(
                q["interface"] == "TAP"
                and q["status"] == "ROWS_RETURNED"
                for q in entry["queries"]
            ):
                entry["status"] = "CATALOG_SOURCES_FOUND"

            else:
                entry["status"] = "NO_CATALOG_MATCH_RETURNED"

        print("STATUS:", entry["status"])
        report["targets"].append(entry)

    report["completed_utc"] = utc_now()

    out = ROOT / "reports" / f"euclid-{stamp}.json"

    out.write_text(json.dumps(report, indent=2))

    print("\n=== ACQUISITION SUMMARY ===")

    for entry in report["targets"]:
        print(entry["target_id"], entry["status"])

    print("\nReport:", out)
    print("Database integrity:", con.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0])

    check(con)
    con.close()
    return int(any(e["status"] == "ACQUISITION_INCOMPLETE" for e in report["targets"]))

def main():
    with lock(ROOT):
        return run()

if __name__ == "__main__":
    raise SystemExit(main())
