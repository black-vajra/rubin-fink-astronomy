"""Atomic selection of verified scientific generations.

Published generations are immutable by application policy.
Selection never deletes or modifies a generation.
"""

import fcntl
import json
import os
import re
import stat


from atomic_publication import publish_file_at, owned_fdopen
from generation_manifest import (
    ManifestError,
    verify_generation_at,
    _unique_json_object,
    _reject_json_constant,
)
from storage_policy import DIRECTORY_FLAGS


POINTER = "LATEST.json"
SCHEMA_VERSION = 1

NAME_PATTERN = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}"
)

DIGEST_PATTERN = re.compile(r"[0-9a-f]{64}")

STAGING_PATTERN = re.compile(
    r"(?:\.generation-[0-9a-f]{32}|\.publish-[0-9a-f]{32}\.tmp)"
)


class SelectionConflict(RuntimeError):
    """Current generation differs from caller expectation."""


def _validate_name(name):
    if (
        not isinstance(name, str)
        or NAME_PATTERN.fullmatch(name) is None
        or name == POINTER
    ):
        raise ValueError("Invalid generation name")

    return name


def _read_pointer(fd):
    try:
        pointer_fd = os.open(
            POINTER,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=fd,
        )
    except FileNotFoundError:
        return None

    with owned_fdopen(pointer_fd, "rb") as stream:
        info = os.fstat(stream.fileno())

        if not stat.S_ISREG(info.st_mode):
            raise ManifestError("Invalid pointer file type")

        # An atomic replacement may unlink an already-open
        # pointer while a reader still holds its descriptor.
        if info.st_nlink > 1:
            raise ManifestError("Hard-linked pointer")

        raw = stream.read(65537)

    if len(raw) > 65536:
        raise ManifestError("Oversized generation pointer")

    try:
        pointer = json.loads(
            raw,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
        )

        if (
            not isinstance(pointer, dict)
            or set(pointer) != {
                "schema_version",
                "generation",
                "manifest_sha256",
            }
            or type(pointer["schema_version"]) is not int
            or pointer["schema_version"] != SCHEMA_VERSION
        ):
            raise ValueError("Invalid pointer schema")

        _validate_name(pointer["generation"])

        digest = pointer["manifest_sha256"]

        if (
            not isinstance(digest, str)
            or DIGEST_PATTERN.fullmatch(digest) is None
        ):
            raise ValueError("Invalid manifest digest")

    except (ValueError, TypeError) as exc:
        raise ManifestError("Invalid generation pointer") from exc

    return pointer


def _verified_digest(parent_fd, name, required_files):
    _validate_name(name)

    generation_fd = os.open(
        name, DIRECTORY_FLAGS, dir_fd=parent_fd
    )

    try:
        if (
            os.fstat(generation_fd).st_dev
            != os.fstat(parent_fd).st_dev
        ):
            raise PermissionError("Generation filesystem mismatch")

        _, digest = verify_generation_at(
            generation_fd,
            required_files=required_files,
            expected_generation=name,
        )

        return digest

    finally:
        os.close(generation_fd)


def read_latest(storage, *, required_files):
    """Resolve and verify the authoritative pointer once."""

    with storage._open_parent(POINTER) as (fd, _):
        pointer = _read_pointer(fd)

        if pointer is None:
            return None

        digest = _verified_digest(
            fd, pointer["generation"], required_files
        )

        if digest != pointer["manifest_sha256"]:
            raise ManifestError("Selected manifest digest mismatch")

        return pointer


def select_generation(
    storage,
    name,
    *,
    required_files,
    expected_current,
):
    """Select a verified generation using compare-and-select.

    expected_current=None requires that no pointer exists.
    Otherwise the current generation must match exactly.
    """

    _validate_name(name)

    if expected_current is not None:
        _validate_name(expected_current)

    with storage._open_parent(POINTER) as (fd, filename):
        fcntl.flock(fd, fcntl.LOCK_EX)

        try:
            current = _read_pointer(fd)

            actual = (
                None if current is None
                else current["generation"]
            )

            if actual != expected_current:
                raise SelectionConflict(
                    f"Expected {expected_current!r}, found {actual!r}"
                )

            digest = _verified_digest(
                fd, name, required_files
            )

            pointer = {
                "schema_version": SCHEMA_VERSION,
                "generation": name,
                "manifest_sha256": digest,
            }

            content = (
                json.dumps(pointer, sort_keys=True, indent=2)
                + "\n"
            ).encode("utf-8")

            # Synchronize the generation's parent before
            # publishing a pointer that references it.
            os.fsync(fd)

            publish_file_at(
                fd,
                filename,
                lambda stream: stream.write(content),
                shared_gid=storage.shared_gid,
            )

            return pointer

        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)


def recovery_inventory(storage):
    """Report staging evidence without modifying anything.

    Presence does not establish that a writer is dead.
    No automatic cleanup or generation promotion.
    """

    with storage._open_parent(POINTER) as (fd, _):
        entries = []

        for name in sorted(os.listdir(fd)):
            if STAGING_PATTERN.fullmatch(name) is None:
                continue

            info = os.stat(
                name,
                dir_fd=fd,
                follow_symlinks=False,
            )

            if stat.S_ISDIR(info.st_mode):
                kind = "directory"
            elif stat.S_ISREG(info.st_mode):
                kind = "file"
            else:
                kind = "unexpected"

            entries.append({
                "name": name,
                "kind": kind,
                "uid": info.st_uid,
                "gid": info.st_gid,
                "mtime_ns": info.st_mtime_ns,
                "status": "UNCLASSIFIED_STAGING",
            })

        return entries
