"""Finalize closed databases in trusted private report workspaces."""

import os
import sqlite3
import stat

from contextlib import closing
from pathlib import Path

from sqlite_snapshot import (
    SnapshotError,
    validate_sqlite_snapshot,
)


def finalize_derived_database(database, private_root):
    """Finalize a derived database before generation publication.

    All previous connections and backend processes must be closed.

    This function is restricted to caller-owned files within a
    canonical private workspace. It is not an operational database
    maintenance function.

    A failure invalidates the unpublished generation. No manual
    deletion of SQLite transaction sidecars is performed.

    Final durability is provided by generation publication.
    """

    root = Path(private_root)
    path = Path(database)

    if (
        not root.is_absolute()
        or root.resolve() != root
        or not path.is_absolute()
        or path.resolve() != path
        or not path.is_relative_to(root)
        or path == root
    ):
        raise SnapshotError("Invalid private database location")

    uid = os.geteuid()

    for directory in (path.parent, *path.parent.parents):
        info = directory.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != uid
            or info.st_mode & 0o077
        ):
            raise SnapshotError(
                f"Nonprivate database directory: {directory}"
            )

        if directory == root:
            break
    else:
        raise SnapshotError("Private workspace boundary not found")

    info = path.lstat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or info.st_uid != uid
        or info.st_mode & 0o077
    ):
        raise SnapshotError("Invalid private database file")

    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(str(path) + suffix)

        if os.path.lexists(sidecar):
            info = sidecar.lstat()

            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_uid != uid
                or info.st_mode & 0o077
            ):
                raise SnapshotError(
                    f"Invalid transaction sidecar: {sidecar}"
                )

    uri = path.as_uri() + "?mode=rw"

    with closing(
        sqlite3.connect(uri, uri=True, timeout=2.0)
    ) as db:

        mode = db.execute(
            "PRAGMA journal_mode"
        ).fetchone()[0].lower()

        if mode == "wal":
            result = db.execute(
                "PRAGMA wal_checkpoint(TRUNCATE)"
            ).fetchone()

            if result != (0, 0, 0):
                raise SnapshotError(
                    f"WAL checkpoint incomplete: {result}"
                )

        mode = db.execute(
            "PRAGMA journal_mode=DELETE"
        ).fetchone()[0].lower()

        if mode != "delete":
            raise SnapshotError(
                "Could not finalize derived database"
            )

    validate_sqlite_snapshot(path)

    return path
