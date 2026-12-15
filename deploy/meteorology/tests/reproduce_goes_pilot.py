#!/usr/bin/env python3
"""Reproduce preserved official-coordinate GOES-19 pilot results."""

import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from site_reference import LATITUDE, LONGITUDE, ELEVATION_M
from goes_cloud import analyze as analyze_mask
from goes_cloud_height import analyze as analyze_height
from goes_microphysics import analyze as analyze_microphysics

REL_TOL = 1e-10
ABS_TOL = 1e-8

PRODUCTS = (
    ("goes19", analyze_mask),
    ("goes19-height", analyze_height),
    ("goes19-codf", analyze_microphysics),
    ("goes19-actpf", analyze_microphysics),
)

PROVENANCE_FIELDS = {
    "source_key",
    "source_etag",
    "source_bytes",
    "inventory_sha256",
    "processed_utc",
    "acquisition_state",
}


def compare(expected, actual, path="$"):
    differences = []

    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return [(path, expected, actual)]

        for key in sorted(expected.keys() | actual.keys()):
            if key not in expected:
                differences.append(
                    (f"{path}.{key}", "<absent>", actual[key])
                )
            elif key not in actual:
                differences.append(
                    (f"{path}.{key}", expected[key], "<absent>")
                )
            else:
                differences.extend(
                    compare(expected[key], actual[key], f"{path}.{key}")
                )

    elif isinstance(expected, list):
        if not isinstance(actual, list):
            return [(path, expected, actual)]

        if len(expected) != len(actual):
            return [(path + ".length", len(expected), len(actual))]

        for i, (a, b) in enumerate(zip(expected, actual)):
            differences.extend(compare(a, b, f"{path}[{i}]"))

    elif isinstance(expected, float):
        if (
            type(actual) not in (float, int)
            or not math.isclose(
                expected, actual,
                rel_tol=REL_TOL,
                abs_tol=ABS_TOL,
            )
        ):
            differences.append((path, expected, actual))

    elif type(expected) is not type(actual) or expected != actual:
        differences.append((path, expected, actual))

    return differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot_root", type=Path)
    args = parser.parse_args()

    root = args.pilot_root.resolve()
    started = time.monotonic()
    summary = {}

    print("=== RUB-MET NATIVE REPRODUCTION ===", flush=True)
    print("Latitude:", LATITUDE)
    print("Longitude:", LONGITUDE)
    print("Elevation:", ELEVATION_M)

    for product, analyzer in PRODUCTS:
        directory = root / product
        reference_dir = (
            directory / "results-official-v1-20261212-20261213"
        )

        references = sorted(reference_dir.glob("*.json"))

        print(f"\n=== {product} ===", flush=True)
        print("Reference results:", len(references), flush=True)

        if len(references) != 96:
            raise SystemExit("HOLD: Unexpected reference population")

        passed = failed = 0
        seen = set()

        for index, reference in enumerate(references, 1):
            try:
                expected = json.loads(reference.read_text())
                source = (directory / expected["source_file"]).resolve()

                if not source.is_relative_to(directory.resolve()):
                    raise ValueError("Source outside product directory")

                if source in seen:
                    raise ValueError("Duplicate reference dataset")

                seen.add(source)

                if product == "goes19-height":
                    actual = analyzer(
                        source, LATITUDE, LONGITUDE,
                        summit=ELEVATION_M,
                        margin=500.0,
                    )
                else:
                    actual = analyzer(source, LATITUDE, LONGITUDE)

                expected = {
                    k: v for k, v in expected.items()
                    if k not in PROVENANCE_FIELDS
                }

                differences = compare(expected, actual)

                if differences:
                    failed += 1
                    print("MISMATCH:", reference.name, flush=True)

                    for field, old, new in differences[:10]:
                        print(
                            f"  {field}: expected={old!r}, actual={new!r}",
                            flush=True,
                        )
                else:
                    passed += 1

            except Exception as exc:
                failed += 1
                print("ERROR:", reference.name, repr(exc), flush=True)

            if index % 12 == 0:
                print(
                    f"Processed {index}/96 | "
                    f"PASS={passed} FAIL={failed}",
                    flush=True,
                )

        summary[product] = (passed, failed)

    total_pass = sum(p for p, f in summary.values())
    total_fail = sum(f for p, f in summary.values())

    print("\n=== FINAL REPRODUCTION SUMMARY ===")

    for product, (passed, failed) in summary.items():
        print(f"{product}: PASS={passed} FAIL={failed}")

    print("Total passed:", total_pass)
    print("Total failed:", total_fail)
    print("Elapsed seconds:", round(time.monotonic() - started, 1))

    success = total_pass == 384 and total_fail == 0

    print("OVERALL:", "PASS" if success else "HOLD")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
