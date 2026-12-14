#!/usr/bin/env python3
"""Resumable RUB-MET satellite acquisition and analysis."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import goes_cloud
import goes_cloud_height
from site_reference import LATITUDE, LONGITUDE, ELEVATION_M
import goes_microphysics
import re

BASE = "https://noaa-goes19.s3.amazonaws.com/"


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def utcnow():
    return datetime.now(timezone.utc).isoformat()


def preserve_json(path, data):
    raw = (
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    ).encode()

    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False
    ) as f:
        temporary = Path(f.name)
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

    try:
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

    assert path.read_bytes() == raw


def acquire(obj, target):
    expected = obj["bytes"]

    if target.exists():
        if target.stat().st_size != expected:
            raise ValueError("Existing dataset size mismatch")
        return "REUSED"

    if shutil.disk_usage(target.parent).free < expected + 100_000_000:
        raise RuntimeError("Insufficient staging capacity")

    request = urllib.request.Request(
        BASE + obj["key"],
        headers={"If-Match": obj["etag"]}
    )

    temporary = None

    try:
        with urllib.request.urlopen(
            request, timeout=180
        ) as response:

            if response.headers.get("ETag") != obj["etag"]:
                raise ValueError("Provider ETag mismatch")

            with tempfile.NamedTemporaryFile(
                dir=target.parent,
                suffix=".partial",
                delete=False
            ) as f:
                temporary = Path(f.name)

                while chunk := response.read(1024 * 1024):
                    f.write(chunk)

                f.flush()
                os.fsync(f.fileno())

        if temporary.stat().st_size != expected:
            raise ValueError("Downloaded size mismatch")

        os.link(temporary, target)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    return "DOWNLOADED"


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("inventory", type=Path)
    parser.add_argument("--staging", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--latitude", type=float, default=LATITUDE)
    parser.add_argument("--longitude", type=float, default=LONGITUDE)

    args = parser.parse_args()

    manifest = json.loads(args.inventory.read_text())
    inventory_sha = fingerprint(args.inventory)

    if not args.inventory.stem.endswith(inventory_sha):
        raise ValueError("Inventory fingerprint mismatch")

    product = manifest["product"]

    if manifest["schema_version"] != 1:
        raise ValueError("Unsupported inventory schema")

    supplemental = product in (
        "ABI-L2-CODF", "ABI-L2-ACTPF"
    )

    if supplemental:
        if manifest["source"] != BASE:
            raise ValueError("Unexpected provider")

        if manifest["matched_scans"] != manifest["expected_scans"]:
            raise ValueError("Supplemental inventory incomplete")

        seen = set()

        for obj in manifest["objects"]:
            match = re.search(
                r"_(G\d{2})_(s\d+)_(e\d+)_c\d+\.nc$",
                obj["filename"]
            )

            if match is None:
                raise ValueError("Invalid supplemental filename")

            identity = match.groups()

            if identity != (
                obj["satellite"],
                obj["scan_start_native"],
                obj["scan_end_native"]
            ):
                raise ValueError("Scan identity mismatch")

            if identity in seen:
                raise ValueError("Duplicate supplemental scan")

            seen.add(identity)

            if Path(obj["key"]).name != obj["filename"]:
                raise ValueError("Object filename mismatch")

            if not obj["key"].startswith(product + "/"):
                raise ValueError("Object product mismatch")

            obj["bytes"] = obj["size"]

    else:
        for field in (
            "missing_slots", "duplicate_slots",
            "unexpected_slots", "inventory_failures"
        ):
            if manifest[field]:
                raise ValueError("Inventory requires review: " + field)

    if product == "ABI-L2-ACMF":
        analyzer = goes_cloud
    elif product == "ABI-L2-ACHAF":
        analyzer = goes_cloud_height
    elif product in ("ABI-L2-CODF", "ABI-L2-ACTPF"):
        analyzer = goes_microphysics
    else:
        raise ValueError("Unsupported product: " + product)

    analyze = analyzer.analyze
    VERSION = analyzer.VERSION

    objects = manifest["objects"]

    if len(objects) != manifest["expected_scans"]:
        raise ValueError("Inventory object count mismatch")

    args.staging.mkdir(parents=True, exist_ok=True)
    args.results.mkdir(parents=True, exist_ok=True)

    completed = 0
    failed = 0

    print("=== RUB-MET-005B ===", flush=True)
    print("UTC:", utcnow(), flush=True)
    print("Inventory SHA256:", inventory_sha, flush=True)

    for index, obj in enumerate(objects, 1):
        name = Path(obj["key"]).name

        target = args.staging / name
        output = args.results / (name + ".json")

        try:
            if output.exists():
                result = json.loads(output.read_text())

                assert result["source_key"] == obj["key"]
                assert result["inventory_sha256"] == inventory_sha
                assert result["analysis_version"] == VERSION
                if product == "ABI-L2-ACHAF":
                    assert result["summit_reference_m"] == ELEVATION_M
                assert result["target_latitude"] == args.latitude
                assert result["target_longitude"] == args.longitude
                assert target.exists()
                assert fingerprint(target) == result["source_sha256"]

                state = "VERIFIED_EXISTING"

            else:
                state = acquire(obj, target)

                result = analyze(
                    target, args.latitude, args.longitude
                )

                if result["satellite"] != "G19":
                    raise ValueError("Unexpected satellite")

                result["source_key"] = obj["key"]
                result["source_etag"] = obj["etag"]
                result["source_bytes"] = obj["bytes"]
                result["inventory_sha256"] = inventory_sha
                result["processed_utc"] = utcnow()
                result["acquisition_state"] = state

                preserve_json(output, result)

            regions = {
                r["radius_km"]: r for r in result["regions"]
            }

            def fraction(radius):
                value = regions[radius]["cloud_fraction"]
                return (
                    "NA" if value is None
                    else f"{100 * value:.2f}%"
                )

            if product == "ABI-L2-ACMF":
                print(
                    f"[{index:02d}/{len(objects)}]",
                    result["start_utc"],
                    state,
                    "| ACM:", result["central_pixel"]["acm"],
                    "| DQF:", result["central_pixel"]["dqf"],
                    "| 5km:", fraction(5),
                    "| 25km:", fraction(25),
                    "| 50km:", fraction(50),
                    "| 100km:", fraction(100),
                    flush=True
                )
            elif product == "ABI-L2-ACHAF":
                central = result["central_pixel"]

                def height_text(value):
                    return (
                        "NA" if value is None
                        else f"{value:.1f}m"
                    )

                print(
                    f"[{index:02d}/{len(objects)}]",
                    result["start_utc"],
                    state,
                    "| HT:", height_text(
                        central["cloud_top_m"]
                    ),
                    "| DQF:", central["dqf"],
                    "| 25km median:", height_text(
                        regions[25]["median_cloud_top_m"]
                    ),
                    "| 50km median:", height_text(
                        regions[50]["median_cloud_top_m"]
                    ),
                    "|", central["summit_relation"],
                    flush=True
                )

            if product in (
                "ABI-L2-CODF", "ABI-L2-ACTPF"
            ):
                central = result["central_pixel"]

                if result["product"] != product:
                    raise ValueError("Analyzed product mismatch")

                r50 = regions[50]

                print(
                    f"[{index:02d}/{len(objects)}]",
                    result["start_utc"],
                    state,
                    "|", product,
                    "| central:", central.get(
                        "optical_depth",
                        central.get("phase")
                    ),
                    "| DQF:", central["dqf"],
                    "| quality:", central["quality_state"],
                    "| 50km good:", r50["good_retrievals"],
                    "| degraded:", r50["degraded_retrievals"],
                    "| missing:", r50["missing_retrievals"],
                    flush=True
                )

            completed += 1

        except Exception as exc:
            failed += 1
            print(
                f"[{index:02d}/{len(objects)}] FAILED",
                name, type(exc).__name__, str(exc),
                flush=True
            )

    print("\n=== BATCH SUMMARY ===")
    print("Expected:", len(objects))
    print("Completed:", completed)
    print("Failed:", failed)
    print("Original dataset cleanup: DISABLED")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
