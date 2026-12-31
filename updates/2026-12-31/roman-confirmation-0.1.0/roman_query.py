#!/usr/bin/env python3
"""Bounded fixed-coordinate Roman WFI metadata retrieval."""

import argparse
import hashlib
import json
import math
import re
import tempfile

from datetime import datetime, timezone
from pathlib import Path

from roman_coverage import assess_response


MAX_RESULTS = 50
MAX_RADIUS_ARCMIN = 5
MAX_RESPONSE_BYTES = 4 * 1024 * 1024


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, data):
    path.write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n"
    )


def run_query(
    target_id, ra, dec, output_parent,
    radius=1.0, limit=20, program=None, client=None
):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", target_id):
        raise ValueError("Invalid target identifier")

    if not (
        math.isfinite(ra) and math.isfinite(dec)
        and 0 <= ra < 360 and -90 <= dec <= 90
    ):
        raise ValueError("Invalid ICRS coordinates")

    if not 0 < radius <= MAX_RADIUS_ARCMIN:
        raise ValueError("Radius exceeds pilot policy")

    if not isinstance(limit, int) or not 1 <= limit <= MAX_RESULTS:
        raise ValueError("Result limit exceeds pilot policy")

    parent = Path(output_parent)
    parent.mkdir(parents=True, exist_ok=True)

    out = Path(tempfile.mkdtemp(
        prefix=f"{target_id}-", dir=parent
    ))

    receipt = {
        "target_id": target_id,
        "target_type": "fixed_coordinate",
        "ra_deg": ra,
        "dec_deg": dec,
        "frame": "ICRS",
        "mission": "roman_wfi",
        "provider": "MAST",
        "radius_arcmin": radius,
        "result_limit": limit,
        "program": program,
        "started_utc": now(),
        "status": "STARTED"
    }

    write_json(out / "receipt.json", receipt)

    try:
        if client is None:
            import astroquery
            from astroquery.mast import MastMissions

            receipt["astroquery_version"] = astroquery.__version__
            client = MastMissions(mission="roman_wfi")

        criteria = {}
        if program is not None:
            criteria["program"] = program

        response = client.query_region_async(
            f"{ra} {dec}",
            radius=f"{radius} arcmin",
            limit=limit,
            **criteria
        )

        responses = (
            response if isinstance(response, (list, tuple))
            else [response]
        )

        if len(responses) != 1:
            raise ValueError("Unexpected response count")

        response = responses[0]

        receipt["http_status"] = response.status_code

        raw = response.content

        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Response exceeds storage budget")

        (out / "response.json").write_bytes(raw)

        response.raise_for_status()

        payload = json.loads(raw)
        rows = payload.get("results")

        if (
            not isinstance(rows, list)
            or len(rows) > limit
            or not all(isinstance(r, dict) for r in rows)
        ):
            raise ValueError("Unexpected result schema")

        assessment = assess_response(payload, ra, dec, limit)

        write_json(out / "coverage.json", assessment)

        if not rows:
            status = "NO_PRODUCTS_RETURNED"
        elif assessment["confirmed_nominal_containment"]:
            status = "NOMINAL_COVERAGE_FOUND"
        else:
            status = "FOOTPRINT_REVIEW_REQUIRED"

        receipt["status"] = status
        receipt["returned_records"] = len(rows)
        receipt["confirmed_nominal_containment"] = (
            assessment["confirmed_nominal_containment"]
        )

    except Exception as exc:
        receipt["status"] = "QUERY_FAILED"
        receipt["error_type"] = type(exc).__name__
        receipt["error"] = str(exc)

    receipt["completed_utc"] = now()
    receipt["science_detection_established"] = False

    write_json(out / "receipt.json", receipt)

    files = sorted(out.glob("*.json"))

    with (out / "SHA256SUMS").open("x") as stream:
        for path in files:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            stream.write(f"{digest}  {path.name}\n")

    return out, receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target-id", required=True)
    parser.add_argument("--ra", type=float, required=True)
    parser.add_argument("--dec", type=float, required=True)
    parser.add_argument("--radius", type=float, default=1.0)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--program", type=int)
    parser.add_argument("--output-parent", type=Path, required=True)

    args = parser.parse_args()

    out, receipt = run_query(
        args.target_id, args.ra, args.dec,
        args.output_parent, args.radius,
        args.limit, args.program
    )

    print(json.dumps(receipt, indent=2))
    print("Evidence directory:", out)

    return int(receipt["status"] == "QUERY_FAILED")


if __name__ == "__main__":
    raise SystemExit(main())
