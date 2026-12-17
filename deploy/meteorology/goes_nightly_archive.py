#!/usr/bin/env python3
"""Build a verified compact regional archive for an observing night."""

import argparse
import contextlib
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path

import goes_regional_archive as regional
import goes_regional_reproduce as reproduction

PRODUCTS = {
    "ACMF": "goes19",
    "ACHAF": "goes19-height",
    "CODF": "goes19-codf",
    "ACTPF": "goes19-actpf",
}


def main(night):

    if not os.path.ismount("/srv/research"):
        raise RuntimeError("Research storage unavailable")

    manifest = {
        "schema_version": 1,
        "archive_version": regional.VERSION,
        "night": night.name,
        "radius_km": regional.RADIUS_KM,
        "original_cleanup": "disabled",
        "entries": [],
    }

    reference = None

    for product, directory in PRODUCTS.items():

        base = night / directory
        results = sorted((base / "results").glob("*.nc.json"))

        if len(results) != 96:
            raise ValueError(f"{product}: incomplete nightly inventory")

        regional_dir = base / "regional"
        regional_dir.mkdir(exist_ok=True)

        identities = set()

        for index, result_path in enumerate(results, 1):

            result = json.loads(result_path.read_text())
            name = result["source_file"]

            if Path(name).name != name or not name.endswith(".nc"):
                raise ValueError("Invalid source filename")

            source = base / "raw" / name
            target = regional_dir / (name + ".npz")

            if regional.fingerprint(source) != result["source_sha256"]:
                raise ValueError("Original source fingerprint mismatch")

            with contextlib.redirect_stdout(io.StringIO()):

                if not target.exists():
                    regional.extract(source, target, product)

                reproduction.reproduce(target, result_path)

            identities.add((
                result["satellite"],
                result["start_utc"],
                result["end_utc"],
            ))

            manifest["entries"].append({
                "product": product,
                "source_file": name,
                "source_key": result["source_key"],
                "source_etag": result["source_etag"],
                "source_sha256": result["source_sha256"],
                "source_bytes": source.stat().st_size,
                "inventory_sha256": result["inventory_sha256"],
                "result_path": str(result_path.relative_to(night)),
                "result_sha256": regional.fingerprint(result_path),
                "archive_path": str(target.relative_to(night)),
                "archive_sha256": regional.fingerprint(target),
                "archive_bytes": target.stat().st_size,
                "scientific_reproduction": "PASS",
            })

            if index % 12 == 0:
                print(f"{product}: {index}/96 verified", flush=True)

        if len(identities) != 96:
            raise ValueError("Duplicate scan identities")

        if reference is None:
            reference = identities
        elif identities != reference:
            raise ValueError("Cross-product scan mismatch")

    entries = manifest["entries"]

    if len(entries) != 384:
        raise ValueError("Incomplete final archive")

    manifest["original_bytes"] = sum(
        e["source_bytes"] for e in entries
    )

    manifest["archive_bytes"] = sum(
        e["archive_bytes"] for e in entries
    )

    encoded = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()

    digest = hashlib.sha256(encoded).hexdigest()
    destination = night / f"regional-manifest-{digest}.json"

    if not destination.exists():
        with tempfile.NamedTemporaryFile(
            dir=night, delete=False
        ) as f:
            temporary = Path(f.name)
            f.write(encoded)
            f.flush()
            os.fsync(f.fileno())

        try:
            temporary.chmod(0o660)
            os.link(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    if destination.read_bytes() != encoded:
        raise ValueError("Manifest verification failed")

    print("\n=== NIGHTLY ARCHIVE SUMMARY ===")
    print("Validated datasets:", len(entries))
    print("Original bytes:", manifest["original_bytes"])
    print("Archive bytes:", manifest["archive_bytes"])
    print("Storage reduction: %.4f%%" % (
        100 * (1 - manifest["archive_bytes"]/manifest["original_bytes"])
    ))
    print("Manifest:", destination)
    print("Original datasets: RETAINED")
    print("Nightly scientific archival: PASS")


if __name__ == "__main__":
    os.umask(0o007)
    parser = argparse.ArgumentParser()
    parser.add_argument("night", type=Path)
    args = parser.parse_args()
    main(args.night)
