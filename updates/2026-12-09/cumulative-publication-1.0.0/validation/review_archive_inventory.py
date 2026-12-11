"""Verify a review subset against an accepted scientific inventory."""

import hashlib
import json
import sys
import tarfile

from pathlib import Path, PurePosixPath


def verify(archive, accepted):

    expected_roots = [
        "report.json",
        "index.html",
        "distant.log",
        "extragalactic.log",
        "extragalactic",
        "watchlist",
        "distant/reports",
    ]

    inventory = accepted["inventory"]

    expected_files = {
        name for name in inventory
        if any(
            name == root or name.startswith(root + "/")
            for root in expected_roots
        )
    }

    expected_dirs = {
        root for root in expected_roots
        if root not in inventory
    }

    for name in expected_files:

        for parent in PurePosixPath(name).parents:

            directory = parent.as_posix()

            if any(
                directory == root
                or directory.startswith(root + "/")
                for root in expected_roots
            ):

                expected_dirs.add(directory)

    metadata = {
        "SOURCE-MANIFEST.json",
        "REVIEW-EXPORT.json",
    }

    with tarfile.open(archive, "r:gz") as bundle:

        members = bundle.getmembers()
        names = [member.name for member in members]

        assert len(names) == len(set(names))

        for member in members:

            path = PurePosixPath(member.name)

            assert not path.is_absolute()
            assert ".." not in path.parts
            assert path.as_posix() == member.name

            assert member.isfile() or member.isdir()

        receipt = json.load(
            bundle.extractfile("REVIEW-EXPORT.json")
        )

        assert receipt["schema_version"] == 1

        assert receipt["export_type"] == (
            "scientific-review-subset"
        )

        assert receipt["complete_generation"] is False

        assert receipt["selected_generation"] == (
            accepted["selected_generation"]
        )

        assert receipt["included_products"] == expected_roots

        actual_files = {
            member.name for member in members
            if member.isfile()
        }

        actual_dirs = {
            member.name for member in members
            if member.isdir()
        }

        assert actual_files == expected_files | metadata, {
            "missing": sorted(
                (expected_files | metadata) - actual_files
            ),
            "unexpected": sorted(
                actual_files - (expected_files | metadata)
            ),
        }

        assert actual_dirs == expected_dirs

        print("PASS: Exact recursive export inventory")
        print("PASS: No missing or unexpected members")
        print("PASS: No duplicate or unsafe members")

        for name in sorted(expected_files):

            member = bundle.getmember(name)

            raw = bundle.extractfile(member).read()

            expected = inventory[name]

            assert len(raw) == expected["bytes"], name

            assert hashlib.sha256(
                raw
            ).hexdigest() == expected["sha256"], name

            print("PASS:", name)

        source = bundle.extractfile(
            "SOURCE-MANIFEST.json"
        ).read()

        assert hashlib.sha256(
            source
        ).hexdigest() == accepted[
            "selected_generation"
        ]["manifest_sha256"]

        print("PASS: Original source manifest")

    assert archive.stat().st_mode & 0o777 == 0o600

    return {
        "schema_version": 1,
        "status": "PASS",
        "selected_generation": receipt["selected_generation"],
        "declared_products": len(expected_roots),
        "verified_products": len(expected_files),
        "directory_members": len(expected_dirs),
        "source_manifest_verified": True,
        "complete_generation": False,
        "archive_bytes": archive.stat().st_size,
        "archive_sha256": hashlib.sha256(
            archive.read_bytes()
        ).hexdigest(),
    }


if __name__ == "__main__":

    archive, receipt, destination = map(
        Path, sys.argv[1:]
    )

    accepted = json.loads(receipt.read_bytes())

    result = verify(archive, accepted)

    with destination.open("x") as stream:

        json.dump(
            result,
            stream,
            indent=2,
            sort_keys=True,
        )

        stream.write("\n")

    print(json.dumps(result, indent=2))
    print("PASS: Review archive acceptance")
