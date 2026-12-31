"""Verify and summarize a Roman metadata research cycle."""

import argparse
import hashlib
import json
import re

from pathlib import Path, PurePosixPath

from roman_storage import verify_query_run


def verify_cycle(directory):
    root = Path(directory)
    expected = {}

    for line in (root / "CYCLE-SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        relative = PurePosixPath(name)

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or name in expected
            or not re.fullmatch("[0-9a-f]{64}", digest)
            or name == "CYCLE-SHA256SUMS"
        ):
            raise ValueError("Invalid cycle manifest")

        expected[name] = digest

    paths = sorted(root.rglob("*"))

    if any(p.is_symlink() for p in paths):
        raise ValueError("Unexpected symbolic link")

    actual = {
        str(p.relative_to(root))
        for p in paths
        if p.is_file() and p.name != "CYCLE-SHA256SUMS"
    }

    if actual != set(expected):
        raise ValueError("Cycle inventory mismatch")

    for name, digest in expected.items():
        with (root / name).open("rb") as source:
            actual_digest = hashlib.file_digest(
                source, "sha256"
            ).hexdigest()

        if actual_digest != digest:
            raise ValueError(f"Cycle fingerprint mismatch: {name}")

    cycle = json.loads((root / "cycle.json").read_text())

    selected = json.loads(
        (root / "selected-requests.json").read_text()
    )

    if (
        len(selected) != cycle["selected_requests"]
        or len(selected) != len(cycle["results"])
        or len(selected) > 3
        or cycle["product_downloads"] != 0
        or cycle["approved_requests"] != (
            cycle["selected_requests"]
            + cycle["deferred_requests"]
        )
    ):
        raise ValueError("Cycle population mismatch")

    for request, result in zip(selected, cycle["results"]):
        for key in ("request_id", "origin", "purpose"):
            if request[key] != result[key]:
                raise ValueError("Request reconciliation failed")

        if result.get("integrity") != "PASS":
            continue

        relative = PurePosixPath(result["evidence"])

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not relative.parts
            or relative.parts[0] != "queries"
        ):
            raise ValueError("Invalid evidence reference")

        evidence = root / relative

        verified = verify_query_run(evidence)

        for key, value in verified.items():
            if result.get(key) != value:
                raise ValueError("Query reconciliation failed")

        receipt = json.loads(
            (evidence / "receipt.json").read_text()
        )

        if (
            receipt["target_id"] != request["request_id"]
            or receipt["ra_deg"] != request["ra_deg"]
            or receipt["dec_deg"] != request["dec_deg"]
        ):
            raise ValueError("Coordinate reconciliation failed")

    expected_status = (
        "NO_APPROVED_TARGETS" if not selected
        else "COMPLETE" if all(
            r.get("integrity") == "PASS"
            and r.get("query_status") != "QUERY_FAILED"
            for r in cycle["results"]
        )
        else "REVIEW_REQUIRED"
    )

    if cycle["status"] != expected_status:
        raise ValueError("Cycle status mismatch")

    return cycle


def render(cycle):
    lines = [
        "## Nancy Grace Roman Space Telescope",
        "",
        f"- Research cycle: {cycle['status']}",
        f"- Completed UTC: {cycle['completed_utc']}",
        f"- Approved targets: {cycle['approved_requests']}",
        f"- Reviewed targets: {cycle['selected_requests']}",
        f"- Deferred targets: {cycle['deferred_requests']}",
        f"- Science-product downloads: {cycle['product_downloads']}",
        ""
    ]

    for r in cycle["results"]:
        target = r["request_id"]

        if r["integrity"] != "PASS":
            description = "Evidence requires review."
        elif r["query_status"] == "NOMINAL_COVERAGE_FOUND":
            description = (
                f"{r['confirmed_nominal_containment']} nominal "
                "observation footprints contain the target."
            )
        elif r["query_status"] == "NO_PRODUCTS_RETURNED":
            description = (
                "No matching Roman products returned by "
                "the bounded search."
            )
        elif r["query_status"] == "QUERY_FAILED":
            description = "Remote query failed."
        else:
            description = "Geometric coverage requires review."

        lines.append(f"- {target}: {description}")

    lines += [
        "",
        "Nominal geometric coverage is not an astronomical detection.",
        "Missing products are not a qualified non-detection.",
        "This cycle did not acquire new scientific image or catalogue products."
    ]

    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cycle", type=Path)
    args = parser.parse_args()

    cycle = verify_cycle(args.cycle)
    print("Cycle manifest verification: PASS")
    print(render(cycle))
