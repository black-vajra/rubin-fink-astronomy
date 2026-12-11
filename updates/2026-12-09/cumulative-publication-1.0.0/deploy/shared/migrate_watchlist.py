"""Migrate a frozen legacy watchlist into verified retrieval storage.

Run only while all acquisition and cumulative writers are stopped.

The source remains unchanged. The entire destination cache is
published atomically, without replacing an existing cache.
"""

import argparse
import hashlib
import json
import os
import re
import stat

from datetime import datetime
from pathlib import Path

from atomic_generation import publish_generation
from generation_manifest import verify_generation
from storage_policy import StorageRoot
from output_policy import is_shared
from watchlist_artifacts import WATCH

from watchlist_storage import (
    REQUIRED_FILES,
    decode_json,
    publish_retrieval,
    read_retrieval,
    validate_retrieval,
)


DESTINATION = "watchlist-cache-v2"


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def digest(content):

    return hashlib.sha256(content).hexdigest()


def canonical_directory(path):

    path = Path(path)

    require(
        path.is_absolute()
        and path.resolve() == path
        and path.is_dir(),
        f"Canonical directory required: {path}",
    )

    return path


def expected_names():

    return {
        name
        for oid in WATCH
        for name in (
            f"{oid}.json",
            f"{oid}-response.json",
        )
    }


def read_frozen_manifest(path):

    result = {}

    for line in Path(path).read_text().splitlines():

        match = re.fullmatch(
            r"([0-9a-f]{64})  \./([0-9]+(?:-response)?\.json)",
            line,
        )

        require(
            match is not None,
            "Invalid source checksum manifest",
        )

        fingerprint, name = match.groups()

        require(
            name not in result,
            "Duplicate source checksum entry",
        )

        result[name] = fingerprint

    require(
        set(result) == expected_names(),
        "Source checksum manifest inventory mismatch",
    )

    return result


def read_source_file(path, expected):

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as stream:

        before = os.fstat(stream.fileno())

        require(
            stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1
            and before.st_size <= 16 * 1024 * 1024,
            f"Invalid source file: {path}",
        )

        content = stream.read(
            16 * 1024 * 1024 + 1
        )

        after = os.fstat(stream.fileno())

        current = path.lstat()

        def fingerprint(info):
            return (
                info.st_dev,
                info.st_ino,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )

        require(
            fingerprint(before)
            == fingerprint(after)
            == fingerprint(current)
            and len(content) == before.st_size,
            f"Source changed while reading: {path}",
        )

    require(
        digest(content) == expected,
        f"Frozen source fingerprint mismatch: {path.name}",
    )

    return content


def capture_source(source, manifest):

    require(
        {p.name for p in source.iterdir()}
        == expected_names(),
        "Legacy source inventory mismatch",
    )

    prepared = {}

    for oid in sorted(WATCH):

        meta_name = f"{oid}.json"
        raw_name = f"{oid}-response.json"

        metadata_bytes = read_source_file(
            source / meta_name,
            manifest[meta_name],
        )

        raw = read_source_file(
            source / raw_name,
            manifest[raw_name],
        )

        metadata = decode_json(metadata_bytes)

        rows = validate_retrieval(
            oid, metadata, raw
        )

        require(
            metadata.get("label") == WATCH[oid],
            f"Unexpected target label: {oid}",
        )

        generation = datetime.fromisoformat(
            metadata["retrieved_utc"]
        ).strftime(
            "retrieval-%Y%m%dT%H%M%S%fZ"
        )

        prepared[oid] = {
            "metadata": metadata,
            "metadata_sha256": digest(metadata_bytes),
            "raw": raw,
            "rows": len(rows),
            "generation": generation,
        }

    return prepared


def provenance(record):

    return {
        "origin": "legacy-watchlist-cache",
        "migration_schema_version": 1,
        "original_metadata_sha256":
            record["metadata_sha256"],
        "original_response_sha256":
            digest(record["raw"]),
        "original_retrieved_utc":
            record["metadata"]["retrieved_utc"],
    }


def verify_cache(cache, prepared, *, shared_gid=None):

    require(
        {p.name for p in cache.iterdir()} == set(WATCH),
        "Destination target inventory mismatch",
    )

    result = {}

    for oid, record in prepared.items():

        root = cache / oid

        storage = StorageRoot(
            root,
            shared_gid=shared_gid,
        )

        retained = read_retrieval(storage, oid)

        require(
            retained is not None,
            f"Missing migrated retrieval: {oid}",
        )

        require(
            retained["pointer"]["generation"]
            == record["generation"],
            f"Different selected generation: {oid}",
        )

        require(
            retained["metadata"] == record["metadata"]
            and retained["raw"] == record["raw"],
            f"Existing destination differs from source: {oid}",
        )

        generation = root / record["generation"]

        require(
            {p.name for p in root.iterdir()} == {
                "LATEST.json",
                record["generation"],
            },
            f"Unexpected migrated object inventory: {oid}",
        )

        require(
            {p.name for p in generation.iterdir()} == {
                "MANIFEST.json",
                "metadata.json",
                "response.json",
            },
            f"Unexpected retrieval inventory: {oid}",
        )

        manifest = verify_generation(
            generation,
            required_files=REQUIRED_FILES,
        )

        require(
            manifest["provenance"] == provenance(record),
            f"Migration provenance mismatch: {oid}",
        )

        result[oid] = {
            "rows": record["rows"],
            "retrieved_utc":
                record["metadata"]["retrieved_utc"],
            "original_metadata_sha256":
                record["metadata_sha256"],
            "response_sha256":
                digest(record["raw"]),
            "selection": retained["pointer"],
        }

    return result


def migrate(source, parent, checksum_manifest, *, apply=False):

    source = canonical_directory(source)
    parent = canonical_directory(parent)

    destination = parent / DESTINATION

    require(
        not source.is_relative_to(destination)
        and not destination.is_relative_to(source),
        "Source and destination overlap",
    )

    manifest = read_frozen_manifest(checksum_manifest)

    prepared = capture_source(source, manifest)

    shared_gid = 3000 if is_shared(parent) else None

    storage = StorageRoot(
        parent,
        shared_gid=shared_gid,
    )

    result = {
        "schema_version": 1,
        "source": str(source),
        "destination": str(destination),
        "targets": len(prepared),
        "total_rows": sum(
            r["rows"] for r in prepared.values()
        ),
        "status": "validated",
        "retrievals": None,
    }

    if os.path.lexists(destination):

        require(
            destination.is_dir()
            and not destination.is_symlink(),
            "Invalid existing destination",
        )

        result["retrievals"] = verify_cache(
            destination,
            prepared,
            shared_gid=shared_gid,
        )

        result["status"] = "already_migrated"

    elif apply:

        def builder(stage):

            for oid, record in prepared.items():

                root = stage / oid

                root.mkdir(mode=0o700)

                if shared_gid is not None:

                    require(
                        root.stat().st_gid == shared_gid,
                        "Nested retrieval group inheritance failed",
                    )

                    root.chmod(0o2770)

                publish_retrieval(
                    StorageRoot(
                        root,
                        shared_gid=shared_gid,
                    ),
                    oid,
                    record["generation"],
                    record["metadata"],
                    record["raw"],
                    expected_current=None,
                    provenance=provenance(record),
                )

            verify_cache(
                stage,
                prepared,
                shared_gid=shared_gid,
            )

            require(
                capture_source(source, manifest)
                == prepared,
                "Legacy source changed during migration",
            )

        output = publish_generation(
            storage,
            DESTINATION,
            builder,
        )

        result["retrievals"] = verify_cache(
            output,
            prepared,
            shared_gid=shared_gid,
        )

        result["status"] = "migrated"

    require(
        capture_source(source, manifest) == prepared,
        "Legacy source changed during verification",
    )

    return result


def main():

    parser = argparse.ArgumentParser(
        description=__doc__,
    )

    parser.add_argument(
        "--source", type=Path, required=True
    )

    parser.add_argument(
        "--destination-parent",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--source-checksums",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Publish the cache; default is verification only",
    )

    args = parser.parse_args()

    result = migrate(
        args.source,
        args.destination_parent,
        args.source_checksums,
        apply=args.apply,
    )

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
