"""Independent Roman query evidence verification."""

import hashlib
import json
import re
from pathlib import Path

from roman_coverage import assess_response


def verify_query_run(directory):
    root = Path(directory)
    manifest = root / "SHA256SUMS"

    expected = {}

    for line in manifest.read_text().splitlines():
        digest, name = line.split("  ", 1)

        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid fingerprint")

        if name not in {
            "receipt.json", "response.json", "coverage.json"
        }:
            raise ValueError("Unexpected evidence filename")

        if name in expected:
            raise ValueError("Duplicate evidence entry")

        expected[name] = digest

    actual = {
        p.name for p in root.iterdir()
        if p.name != "SHA256SUMS"
    }

    if actual != set(expected):
        raise ValueError("Evidence inventory mismatch")

    for name, digest in expected.items():
        path = root / name

        if path.is_symlink() or not path.is_file():
            raise ValueError("Evidence is not a regular file")

        actual_digest = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if actual_digest != digest:
            raise ValueError("Evidence fingerprint mismatch")

    receipt = json.loads(
        (root / "receipt.json").read_text()
    )

    if receipt.get("science_detection_established") is not False:
        raise ValueError("Unsupported astronomical conclusion")

    if receipt["status"] == "QUERY_FAILED":
        if "coverage.json" in expected:
            raise ValueError("Conflicting failure evidence")

        return {
            "integrity": "PASS",
            "query_status": "QUERY_FAILED",
            "science_detection_established": False
        }

    if receipt["status"] not in {
        "NOMINAL_COVERAGE_FOUND",
        "NO_PRODUCTS_RETURNED",
        "FOOTPRINT_REVIEW_REQUIRED"
    }:
        raise ValueError("Unknown query outcome")

    if not 200 <= receipt["http_status"] < 300:
        raise ValueError("Unsuccessful HTTP response")

    payload = json.loads(
        (root / "response.json").read_text()
    )

    original = json.loads(
        (root / "coverage.json").read_text()
    )

    limit = receipt["result_limit"]

    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Invalid result limit")

    if len(payload["results"]) > limit:
        raise ValueError("Result limit exceeded")

    replay = assess_response(
        payload,
        receipt["ra_deg"],
        receipt["dec_deg"],
        limit
    )

    if replay != original:
        raise ValueError("Coverage replay mismatch")

    count = replay["returned_records"]
    inside = replay["confirmed_nominal_containment"]

    status = (
        "NO_PRODUCTS_RETURNED" if count == 0
        else "NOMINAL_COVERAGE_FOUND" if inside
        else "FOOTPRINT_REVIEW_REQUIRED"
    )

    if (
        status != receipt["status"]
        or count != receipt["returned_records"]
        or inside != receipt["confirmed_nominal_containment"]
    ):
        raise ValueError("Receipt reconciliation failed")

    return {
        "integrity": "PASS",
        "query_status": status,
        "returned_records": count,
        "confirmed_nominal_containment": inside,
        "science_detection_established": False
    }
