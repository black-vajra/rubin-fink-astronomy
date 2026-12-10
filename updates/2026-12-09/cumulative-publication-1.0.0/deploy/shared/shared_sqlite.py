"""SQLite initialization for group-accessible research storage.

The caller must validate mounted research storage and hold the
appropriate application writer lock before calling this module.

Not intended for private application databases or credentials.
"""

import os
import sqlite3
import stat
from pathlib import Path


RESEARCH_GID = 3000
DATABASE_MODE = 0o660


def validate_file(path, info):
    if not stat.S_ISREG(info.st_mode):
        raise PermissionError(f"Not a regular file: {path}")

    if info.st_gid != RESEARCH_GID:
        raise PermissionError(f"Incorrect research group: {path}")

    if stat.S_IMODE(info.st_mode) != DATABASE_MODE:
        raise PermissionError(f"Incompatible database permissions: {path}")


def prepare_shared_database(destination):
    """Initialize or validate a shared SQLite database.

    Existing database contents and permissions are never modified.
    """

    path = Path(destination)
    path = path.parent.resolve(strict=True) / path.name

    directory = path.parent
    info = directory.stat()

    if info.st_gid != RESEARCH_GID:
        raise PermissionError(f"Incorrect directory group: {directory}")

    if not info.st_mode & stat.S_ISGID:
        raise PermissionError(f"Missing directory setgid: {directory}")

    if RESEARCH_GID not in {os.getegid(), *os.getgroups()}:
        raise PermissionError("Research group membership required")

    try:
        existing = path.lstat()
    except FileNotFoundError:
        existing = None

    if existing is not None:
        validate_file(path, existing)

    for suffix in ("-wal", "-shm", "-journal"):
        sidecar = Path(str(path) + suffix)

        try:
            sidecar_info = sidecar.lstat()
        except FileNotFoundError:
            continue

        if existing is None:
            raise PermissionError(f"Orphaned SQLite sidecar: {sidecar}")

        validate_file(sidecar, sidecar_info)

    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK

    if existing is not None:
        fd = os.open(path, flags)

        try:
            validate_file(path, os.fstat(fd))
        finally:
            os.close(fd)

        return path

    fd = os.open(
        path,
        flags | os.O_CREAT | os.O_EXCL,
        DATABASE_MODE
    )

    try:
        os.fchmod(fd, DATABASE_MODE)
        validate_file(path, os.fstat(fd))
        os.fsync(fd)

    except BaseException:
        path.unlink()
        raise

    finally:
        os.close(fd)

    return path


def connect_shared(destination, *, timeout=30):
    """Open a validated shared database without implicit creation."""

    path = prepare_shared_database(destination)

    return sqlite3.connect(
        path.as_uri() + "?mode=rw",
        uri=True,
        timeout=timeout
    )
