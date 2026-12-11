"""Production watchlist migration failure and recovery acceptance."""

import hashlib
import json
import shutil
import stat
import sys

from pathlib import Path
from unittest.mock import patch

import migrate_watchlist as m

from watchlist_storage import WatchlistStorageError
from generation_manifest import ManifestError

fixture = Path(sys.argv[1]).resolve()
work = Path(sys.argv[2]).resolve()

source = fixture / "source"
manifest = fixture / "SOURCE.sha256"


def fingerprints(root):

    return {
        str(path.relative_to(root)):
            hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file()
    }


def reject(action, expected, label):

    try:
        action()

    except expected as exc:

        print(
            "PASS:", label,
            "-", type(exc).__name__, str(exc),
        )

    else:

        raise AssertionError(
            "Invalid migration accepted: " + label
        )


def prepare(name):

    root = work / name
    root.mkdir(mode=0o700)

    inputs = root / "source"
    destination = root / "destination"

    shutil.copytree(source, inputs)
    destination.mkdir(mode=0o700)

    checksums = root / "SOURCE.sha256"
    shutil.copyfile(manifest, checksums)

    return inputs, destination, checksums


def assert_unpublished(parent):

    assert not list(parent.iterdir()), (
        "Incomplete destination remains", parent
    )


def regenerate_manifest(inputs, checksums):

    checksums.write_text(
        "".join(
            hashlib.sha256(path.read_bytes()).hexdigest()
            + "  ./" + path.name + "\n"
            for path in sorted(inputs.iterdir())
        )
    )


original = fingerprints(source)

print("=== REJECT CHANGED FROZEN RESPONSE ===")

inputs, dest, checksums = prepare("changed-response")

path = inputs / "313862200773574662-response.json"

path.write_bytes(b"[]")

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    RuntimeError,
    "Changed frozen response",
)

assert_unpublished(dest)

print()
print("=== REJECT INVALID SCIENTIFIC SOURCE ===")

inputs, dest, checksums = prepare("invalid-science")

path = inputs / "313862200773574662.json"

metadata = json.loads(path.read_bytes())
metadata["rows"] += 1

path.write_text(json.dumps(metadata))

# Synthetic checksum manifest for this deliberately
# invalid fixture only. Never alter production hashes.
regenerate_manifest(inputs, checksums)

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    WatchlistStorageError,
    "Scientifically inconsistent retrieval",
)

assert_unpublished(dest)

print()
print("=== REJECT MISSING SOURCE FILE ===")

inputs, dest, checksums = prepare("missing-source")

(inputs / "170653056044630027.json").unlink()

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    RuntimeError,
    "Missing source metadata",
)

assert_unpublished(dest)

print()
print("=== REJECT UNEXPECTED SOURCE FILE ===")

inputs, dest, checksums = prepare("unexpected-source")

(inputs / "unexpected.json").write_bytes(b"{}")

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    RuntimeError,
    "Unexpected source artifact",
)

assert_unpublished(dest)

print()
print("=== REJECT SYMBOLIC LINK SOURCE ===")

inputs, dest, checksums = prepare("symlink-source")

name = "170653056044630027.json"

(inputs / name).unlink()
(inputs / name).symlink_to(source / name)

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    OSError,
    "Symbolic link source",
)

assert_unpublished(dest)

print()
print("=== REJECT INCOMPATIBLE EXISTING DESTINATION ===")

inputs, dest, checksums = prepare("existing-destination")

existing = dest / m.DESTINATION
existing.mkdir(mode=0o700)

sentinel = existing / "preserve-me"
sentinel.write_text("Existing unrelated data\n")

before = fingerprints(existing)

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    RuntimeError,
    "Incompatible existing destination",
)

assert fingerprints(existing) == before

print("PASS: Existing destination preserved")

print()
print("=== REJECT CORRUPTED MIGRATED DESTINATION ===")

inputs, dest, checksums = prepare("corrupted-destination")

shutil.copytree(
    fixture / "destination" / m.DESTINATION,
    dest / m.DESTINATION,
)

existing = dest / m.DESTINATION

path = next(
    existing.rglob("response.json")
)

path.write_bytes(b"[]")

before = fingerprints(existing)

reject(
    lambda: m.migrate(
        inputs, dest, checksums, apply=True
    ),
    (ManifestError, WatchlistStorageError, RuntimeError),
    "Corrupted existing destination",
)

assert fingerprints(existing) == before

print("PASS: Corrupted destination not silently replaced")

print()
print("=== INJECT PARTIAL MIGRATION FAILURE ===")

inputs, dest, checksums = prepare("interrupted-migration")

real_publish = m.publish_retrieval
calls = []


def interrupted(*args, **kwargs):

    calls.append(1)

    if len(calls) == 3:

        raise OSError(
            "Injected interruption after two retrievals"
        )

    return real_publish(*args, **kwargs)


with patch.object(
    m,
    "publish_retrieval",
    side_effect=interrupted,
):

    reject(
        lambda: m.migrate(
            inputs, dest, checksums, apply=True
        ),
        OSError,
        "Partial migration interruption",
    )

assert len(calls) == 3
assert_unpublished(dest)

print("PASS: Partial cache never became authoritative")
print("PASS: Temporary staging directory removed")

result = m.migrate(
    inputs, dest, checksums, apply=True
)

assert result["status"] == "migrated"
assert result["targets"] == 4
assert result["total_rows"] == 463

print("PASS: Successful retry after interrupted migration")

print()
print("=== VERIFY ORIGINAL FIXTURE PRESERVATION ===")

assert fingerprints(source) == original

print("PASS: Original source remains unchanged")
print("PASS: Eight migration failure scenarios rejected")
print("PASS: Migration failure acceptance complete")
