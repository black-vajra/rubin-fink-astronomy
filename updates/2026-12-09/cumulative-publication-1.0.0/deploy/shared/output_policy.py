"""Select private or shared scientific output behavior."""

import os
import sqlite3
import stat
import subprocess
from pathlib import Path

from shared_atomic import atomic_write_text
from shared_sqlite import connect_shared


SHARED_ROOT = Path("/srv/research")

GUARD = (
    Path.home()
    / "sablelinux/tools/maintenance"
    / "research-storage-guard.sh"
)


def is_shared(destination):
    path = Path(destination)
    lexical = Path(os.path.abspath(path))
    resolved = path.resolve()

    if (
        (lexical.is_relative_to(SHARED_ROOT)
         or path.parent.resolve().is_relative_to(SHARED_ROOT))
        and not resolved.is_relative_to(SHARED_ROOT)
    ):
        raise PermissionError(
            f"Shared destination escapes research storage: {path}"
        )

    return resolved.is_relative_to(SHARED_ROOT)


def verify_shared_directory(directory):
    subprocess.run(
        ["bash", str(GUARD), str(directory)],
        check=True
    )

    info = Path(directory).stat()

    if (
        info.st_gid != 3000
        or stat.S_IMODE(info.st_mode) != 0o2770
    ):
        raise PermissionError(
            f"Incompatible shared directory: {directory}"
        )


def prepare_output_directory(destination):
    path = Path(destination)

    if is_shared(path):
        resolved = path.resolve()
        ancestor = resolved

        while not ancestor.exists():
            if ancestor == SHARED_ROOT:
                break
            ancestor = ancestor.parent

        verify_shared_directory(ancestor)

        os.umask(0o007)

        path.mkdir(parents=True, exist_ok=True)

        verify_shared_directory(path.resolve())

    else:
        path.mkdir(parents=True, exist_ok=True)

    return path


def write_output_text(destination, content):
    path = Path(destination)

    if is_shared(path):
        verify_shared_directory(path.parent.resolve())
        return atomic_write_text(path, content)

    return path.write_text(content)


def connect_output_database(destination, *, timeout=5):
    path = Path(destination)

    if is_shared(path):
        verify_shared_directory(path.parent.resolve())
        return connect_shared(path, timeout=timeout)

    return sqlite3.connect(path, timeout=timeout)


def open_writer_lock(destination):
    path = Path(destination)

    if not is_shared(path):
        return path.open("a")

    verify_shared_directory(path.parent.resolve())

    flags = (
        os.O_WRONLY | os.O_APPEND
        | os.O_NOFOLLOW | os.O_NONBLOCK
    )

    try:
        fd = os.open(
            path,
            flags | os.O_CREAT | os.O_EXCL,
            0o660
        )
    except FileExistsError:
        fd = os.open(path, flags)
    else:
        try:
            os.fchmod(fd, 0o660)
        except BaseException:
            os.close(fd)
            raise

    try:
        info = os.fstat(fd)

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_gid != 3000
            or stat.S_IMODE(info.st_mode) != 0o660
        ):
            raise PermissionError(
                f"Incompatible shared writer lock: {path}"
            )

        return os.fdopen(fd, "a")

    except BaseException:
        os.close(fd)
        raise
