"""Finalized SQLite snapshots for unpublished scientific generations."""

import math
import os
import sqlite3
import stat
import time

from contextlib import closing
from pathlib import Path


SIDECARS = ("-wal", "-shm", "-journal")


class SnapshotError(RuntimeError):
    """Snapshot creation or validation failed."""


def _sidecars(path):
    return [Path(str(path) + suffix) for suffix in SIDECARS]


def _require_no_sidecars(path):
    for sidecar in _sidecars(path):
        if os.path.lexists(sidecar):
            raise SnapshotError(f"Unexpected sidecar: {sidecar}")


def validate_sqlite_snapshot(destination):
    """Validate a finalized, closed and immutable-by-policy snapshot."""

    path = Path(destination)

    if not path.is_absolute():
        raise SnapshotError("Absolute snapshot path required")

    info = path.lstat()

    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise SnapshotError("Expected an independent regular file")

    _require_no_sidecars(path)

    with path.open("rb") as stream:
        header = stream.read(100)

    if (
        len(header) != 100
        or not header.startswith(b"SQLite format 3\x00")
        or header[18:20] != b"\x01\x01"
    ):
        raise SnapshotError("Snapshot is not finalized in rollback mode")

    uri = path.as_uri() + "?mode=ro&immutable=1"

    with closing(sqlite3.connect(uri, uri=True)) as db:
        if db.execute(
            "PRAGMA integrity_check(1)"
        ).fetchall() != [("ok",)]:
            raise SnapshotError("SQLite integrity check failed")

        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise SnapshotError("SQLite foreign key check failed")

    _require_no_sidecars(path)


def create_sqlite_snapshot(
    source, destination, *, timeout_seconds=60.0
):
    """Copy committed main-database state into a new private file.

    The caller owns the source connection and must not use it
    concurrently. Active source transactions are rejected.

    The destination must be inside a trusted, unpublished,
    private staging directory. Existing files are never replaced.

    The timeout is checked through SQLite backup progress
    callbacks; it is not a hard operating-system deadline.

    Final publication and durability belong to atomic_generation.
    """

    path = Path(destination)

    if not path.is_absolute() or ".." in path.parts:
        raise SnapshotError("Absolute canonical destination required")

    if source.in_transaction:
        raise SnapshotError("Source transaction is active")

    if (
        not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise ValueError("Invalid backup timeout")

    parent = path.parent.lstat()

    if (
        not stat.S_ISDIR(parent.st_mode)
        or parent.st_uid != os.geteuid()
        or parent.st_mode & 0o077
    ):
        raise SnapshotError("Destination parent must be private")

    _require_no_sidecars(path)

    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT |
        os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )

    try:
        try:
            os.fchmod(fd, 0o600)
        finally:
            os.close(fd)

        deadline = time.monotonic() + timeout_seconds

        def progress(status, remaining, total):
            if time.monotonic() >= deadline:
                raise SnapshotError("SQLite backup deadline exceeded")

        uri = path.as_uri() + "?mode=rw"

        with closing(
            sqlite3.connect(uri, uri=True, timeout=1.0)
        ) as target:

            source.backup(
                target,
                pages=256,
                progress=progress,
                name="main",
                sleep=0.05,
            )

            target.commit()

            mode = target.execute(
                "PRAGMA journal_mode=DELETE"
            ).fetchone()[0]

            if mode.lower() != "delete":
                raise SnapshotError("Could not finalize journal mode")

        validate_sqlite_snapshot(path)

        return path

    except BaseException:
        # Only remove artifacts belonging to this newly created
        # snapshot inside the caller's private staging directory.
        for artifact in [*_sidecars(path), path]:
            artifact.unlink(missing_ok=True)
        raise
