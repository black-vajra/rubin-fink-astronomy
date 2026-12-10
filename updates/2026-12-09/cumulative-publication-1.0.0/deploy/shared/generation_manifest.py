"""Integrity manifests for complete scientific generations."""

import hashlib
import json
import os
from atomic_publication import owned_fdopen
import stat

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

from atomic_generation import publish_generation
from storage_policy import DIRECTORY_FLAGS


MANIFEST = "MANIFEST.json"
SCHEMA_VERSION = 1


class ManifestError(ValueError):
    """Generation integrity or completeness failure."""


def _required_paths(paths):
    result = set()

    for raw in paths:
        path = PurePosixPath(raw)

        if (
            path.is_absolute()
            or not path.parts
            or ".." in path.parts
            or str(path) != raw
            or raw == MANIFEST
        ):
            raise ManifestError(f"Invalid required path: {raw}")

        result.add(raw)

    if not result:
        raise ManifestError("Required artifact list is empty")

    return sorted(result)


def _fingerprint(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
        info.st_nlink,
    )


@contextmanager
def _regular_file(directory_fd, name, device):
    entry = os.stat(
        name, dir_fd=directory_fd, follow_symlinks=False
    )

    if (
        not stat.S_ISREG(entry.st_mode)
        or entry.st_nlink != 1
        or entry.st_dev != device
    ):
        raise ManifestError(f"Invalid file: {name}")

    fd = os.open(
        name,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
        dir_fd=directory_fd,
    )

    try:
        before = os.fstat(fd)

        if (
            not stat.S_ISREG(before.st_mode)
            or _fingerprint(entry) != _fingerprint(before)
            or before.st_nlink != 1
            or before.st_dev != device
        ):
            raise ManifestError(f"Invalid file: {name}")

        with os.fdopen(fd, "rb", closefd=False) as stream:
            yield stream, before

        after = os.fstat(fd)

        if _fingerprint(before) != _fingerprint(after):
            raise ManifestError(f"File changed while reading: {name}")

    finally:
        os.close(fd)


def _raise_walk_error(error):
    raise error


def _inventory(root_fd):
    device = os.fstat(root_fd).st_dev

    directories = []
    files = {}

    for relative, children, names, directory_fd in os.fwalk(
        ".",
        dir_fd=root_fd,
        follow_symlinks=False,
        onerror=_raise_walk_error,
    ):
        prefix = PurePosixPath(relative)

        for child in sorted(children):
            info = os.stat(
                child,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )

            if (
                not stat.S_ISDIR(info.st_mode)
                or info.st_dev != device
            ):
                raise ManifestError(
                    f"Invalid directory: {prefix / child}"
                )

            directories.append(str(prefix / child))

        for name in sorted(names):
            path = str(prefix / name)

            if path == MANIFEST:
                continue

            # Published SQLite snapshots must be finalized.
            # Do not publish live transaction sidecars.
            if name.endswith(("-wal", "-shm", "-journal")):
                raise ManifestError(
                    f"Unfinalized database sidecar: {path}"
                )

            with _regular_file(
                directory_fd, name, device
            ) as (stream, info):

                digest = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()

                files[path] = {
                    "bytes": info.st_size,
                    "sha256": digest,
                }

    return {
        "directories": sorted(directories),
        "files": files,
    }


def _check_required(inventory, required):
    missing = set(required) - set(inventory["files"])

    if missing:
        raise ManifestError(
            "Missing required artifacts: "
            + ", ".join(sorted(missing))
        )


def _json_bytes(value):
    return (
        json.dumps(
            value,
            sort_keys=True,
            indent=2,
            ensure_ascii=True,
            allow_nan=False,
        ) + "\n"
    ).encode("utf-8")


def _unique_json_object(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise ManifestError(f"Duplicate JSON key: {key}")

        result[key] = value

    return result


def _reject_json_constant(value):
    raise ManifestError(f"Invalid JSON constant: {value}")


def verify_generation_at(
    root_fd, *, required_files, expected_generation
):
    """Authoritative verifier for an opened generation directory.

    Returns the parsed manifest and its exact SHA-256 digest.
    Does not take ownership of the supplied descriptor.
    """

    required = _required_paths(required_files)
    device = os.fstat(root_fd).st_dev

    with _regular_file(
        root_fd, MANIFEST, device
    ) as (stream, _):
        raw = stream.read()

    try:
        manifest = json.loads(
            raw,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )

        if not isinstance(manifest, dict):
            raise ManifestError("Invalid manifest object")

        if set(manifest) != {
            "schema_version",
            "generation",
            "created_utc",
            "provenance",
            "required_files",
            "inventory",
        }:
            raise ManifestError("Invalid manifest fields")

        if (
            type(manifest["schema_version"]) is not int
            or manifest["schema_version"] != SCHEMA_VERSION
        ):
            raise ManifestError("Unsupported manifest schema")

        if manifest["generation"] != expected_generation:
            raise ManifestError("Generation identifier mismatch")

        if manifest["required_files"] != required:
            raise ManifestError("Required artifact policy mismatch")

        provenance = manifest["provenance"]

        if not isinstance(provenance, dict) or not provenance:
            raise ManifestError("Missing provenance")

        created = datetime.fromisoformat(
            manifest["created_utc"]
        )

        if created.utcoffset() != timezone.utc.utcoffset(created):
            raise ManifestError("Expected UTC timestamp")

    except ManifestError:
        raise
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise ManifestError("Malformed generation manifest") from exc

    actual = _inventory(root_fd)
    _check_required(actual, required)

    # Canonical serialization also distinguishes booleans
    # from integers, unlike ordinary Python equality.
    if _json_bytes(manifest["inventory"]) != _json_bytes(actual):
        raise ManifestError("Generation inventory mismatch")

    return manifest, hashlib.sha256(raw).hexdigest()


def verify_generation(
    directory, *, required_files, expected_generation=None
):
    """Pathname wrapper around the authoritative verifier."""

    directory = Path(directory)

    generation = (
        directory.name
        if expected_generation is None
        else expected_generation
    )

    root_fd = os.open(directory, DIRECTORY_FLAGS)

    try:
        manifest, _ = verify_generation_at(
            root_fd,
            required_files=required_files,
            expected_generation=generation,
        )

        return manifest

    finally:
        os.close(root_fd)


def publish_verified_generation(
    storage,
    relative_path,
    builder,
    *,
    required_files,
    provenance,
    validator,
):
    """Validate scientific output before atomic publication.

    The validator must raise on failure and must not modify output.
    All builder and validator file handles must be closed on return.
    """

    required = _required_paths(required_files)

    if not isinstance(provenance, dict) or not provenance:
        raise ManifestError("Explicit provenance is required")

    # Normalize and validate serializability before building.
    provenance = json.loads(_json_bytes(provenance))

    generation = Path(relative_path).name

    def build_and_verify(stage):
        builder(stage)

        manifest_path = stage / MANIFEST

        if os.path.lexists(manifest_path):
            raise ManifestError("Reserved manifest path already exists")

        root_fd = os.open(stage, DIRECTORY_FLAGS)

        try:
            # Structural validation precedes scientific validation.
            inventory = _inventory(root_fd)
            _check_required(inventory, required)

            validator(stage)

            if os.path.lexists(manifest_path):
                raise ManifestError(
                    "Validator created reserved manifest path"
                )

            if _inventory(root_fd) != inventory:
                raise ManifestError(
                    "Validator modified generation contents"
                )

            manifest = {
                "schema_version": SCHEMA_VERSION,
                "generation": generation,
                "created_utc": datetime.now(
                    timezone.utc
                ).isoformat(),
                "provenance": provenance,
                "required_files": required,
                "inventory": inventory,
            }

            fd = os.open(
                MANIFEST,
                os.O_WRONLY | os.O_CREAT |
                os.O_EXCL | os.O_NOFOLLOW,
                0o600,
                dir_fd=root_fd,
            )

            with owned_fdopen(fd, "wb") as stream:
                stream.write(_json_bytes(manifest))

        finally:
            os.close(root_fd)

        verify_generation(
            stage,
            required_files=required,
            expected_generation=generation,
        )

    return publish_generation(
        storage, relative_path, build_and_verify
    )
