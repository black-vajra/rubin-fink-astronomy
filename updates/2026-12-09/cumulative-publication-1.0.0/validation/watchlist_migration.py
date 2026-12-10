"""Rehearse historical watchlist migration into verified generations."""

import hashlib
import json
import stat
import sys

from datetime import datetime, timezone
from pathlib import Path

from generation_manifest import verify_generation
from storage_policy import StorageRoot

from watchlist_storage import (
    REQUIRED_FILES,
    publish_retrieval,
    read_retrieval,
    validate_retrieval,
)


EXPECTED = {
    "170653056044630027": 5,
    "171141216913588260": 8,
    "313774266976305153": 9,
    "313862200773574662": 433,
}


source = Path(sys.argv[1]).resolve()
destination = Path(sys.argv[2]).resolve()

assert destination.is_relative_to(
    Path("/srv/research/staging")
)

assert destination.name.startswith(
    "watchlist-AN23E3Q."
)

assert source.is_dir()
assert destination.is_dir()
assert not list(destination.iterdir())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def normalize_id(value):

    if type(value) is int:
        assert value > 0
        return str(value)

    assert isinstance(value, str)
    assert value.isascii() and value.isdigit()
    assert int(value) > 0

    return str(int(value))


print("=== PREVALIDATE ALL HISTORICAL RETRIEVALS ===")

prepared = {}

for oid, expected_rows in sorted(EXPECTED.items()):

    meta_path = source / f"{oid}.json"
    raw_path = source / f"{oid}-response.json"

    metadata_bytes = meta_path.read_bytes()
    metadata = json.loads(metadata_bytes)

    raw = raw_path.read_bytes()

    rows = validate_retrieval(
        oid,
        metadata,
        raw,
    )

    assert len(rows) == expected_rows

    # Preserve the original coordinator's last-row-per-source
    # comparison behavior and canonical JSON hash calculation.
    sources = {
        normalize_id(row["r:diaSourceId"]): row
        for row in rows
    }

    hashes = {
        sid: digest(
            json.dumps(row, sort_keys=True).encode()
        )
        for sid, row in sources.items()
    }

    assert metadata["source_hashes"] == hashes, oid

    assert metadata["unique_source_ids"] == len(sources)

    prepared[oid] = (
        metadata,
        metadata_bytes,
        raw,
    )

    print(
        "PASS:", oid,
        "rows:", len(rows),
        "unique sources:", len(sources),
    )

print("PASS: All source-level fingerprints reconciled")


print()
print("=== PUBLISH HISTORICAL RETRIEVAL GENERATIONS ===")

cache = destination / "watchlist-cache-v2"

cache.mkdir(mode=0o770)
cache.chmod(0o2770)

total_rows = 0

for oid, values in prepared.items():

    metadata, metadata_bytes, raw = values

    root = cache / oid

    root.mkdir(mode=0o770)
    root.chmod(0o2770)

    storage = StorageRoot(
        root,
        shared_gid=3000,
    )

    assert read_retrieval(storage, oid) is None

    retrieved = datetime.fromisoformat(
        metadata["retrieved_utc"]
    )

    generation = retrieved.strftime(
        "retrieval-%Y%m%dT%H%M%S%fZ"
    )

    output, pointer = publish_retrieval(
        storage,
        oid,
        generation,
        metadata,
        raw,
        expected_current=None,
        provenance={
            "origin": "legacy-watchlist-cache",
            "validation": "AN23E3Q",
            "original_metadata_sha256": digest(
                metadata_bytes
            ),
            "original_response_sha256": digest(raw),
            "original_retrieved_utc": (
                metadata["retrieved_utc"]
            ),
            "migration_utc": (
                datetime.now(timezone.utc).isoformat()
            ),
        },
    )

    selected = read_retrieval(storage, oid)

    assert selected["pointer"] == pointer
    assert selected["metadata"] == metadata
    assert selected["raw"] == raw

    assert (
        selected["metadata"]["retrieved_utc"]
        == metadata["retrieved_utc"]
    )

    verify_generation(
        output,
        required_files=REQUIRED_FILES,
    )

    total_rows += len(selected["rows"])

    print()
    print("PASS: Migrated object:", oid)
    print("  Selected generation:", generation)
    print("  Original retrieval:", metadata["retrieved_utc"])
    print("  Rows preserved:", len(selected["rows"]))
    print("  Response SHA256:", digest(selected["raw"]))
    print("  Manifest SHA256:", pointer["manifest_sha256"])


assert total_rows == sum(EXPECTED.values()) == 455

print()
print("=== VALIDATE SHARED STORAGE POLICY ===")

files = directories = 0

for path in (cache, *cache.rglob("*")):

    info = path.lstat()

    assert info.st_gid == 3000, path

    if stat.S_ISDIR(info.st_mode):

        assert stat.S_IMODE(info.st_mode) == 0o2770, path

        directories += 1

    else:

        assert stat.S_ISREG(info.st_mode), path
        assert stat.S_IMODE(info.st_mode) == 0o660, path
        assert info.st_nlink == 1, path

        files += 1


assert files == 16
assert directories == 9

assert not list(cache.rglob(".generation-*"))
assert not list(cache.rglob(".publish-*.tmp"))

print("PASS: Shared directories:", directories)
print("PASS: Shared files:", files)
print("PASS: Four independently selected retrievals")
print("PASS: All 455 historical rows preserved")
print("PASS: Original retrieval epochs preserved")
print("PASS: No incomplete publication artifacts")
print("PASS: Historical watchlist migration rehearsal")
