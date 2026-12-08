"""Atomic replacement of group-accessible research output."""

import os
import tempfile
from pathlib import Path


def atomic_write_text(destination, content, encoding="utf-8"):
    """Replace shared text output with mode 0660 and GID 3000.

    The caller must validate mounted research storage before use.
    This function is not intended for private credentials.
    """

    destination = Path(destination)
    directory = destination.parent

    info = directory.stat()

    if info.st_gid != 3000:
        raise PermissionError(
            f"Incorrect research group: {directory}"
        )

    if not info.st_mode & 0o2000:
        raise PermissionError(
            f"Missing directory setgid: {directory}"
        )

    if destination.is_symlink():
        raise ValueError(
            f"Refusing symbolic link destination: {destination}"
        )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            dir=directory,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:

            temporary_path = Path(temporary.name)

            temporary.write(content)
            temporary.flush()

            os.fchmod(temporary.fileno(), 0o660)

            info = os.fstat(temporary.fileno())

            if info.st_gid != 3000:
                raise PermissionError(
                    "Temporary file has incorrect group ownership"
                )

            os.fsync(temporary.fileno())

        os.replace(temporary_path, destination)

        directory_fd = os.open(
            directory,
            os.O_RDONLY | os.O_DIRECTORY
        )

        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
