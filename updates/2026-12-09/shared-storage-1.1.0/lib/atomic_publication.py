"""Atomic file publication for Linux filesystems."""

import os
import secrets
import stat
from pathlib import Path
from contextlib import contextmanager


class PublicationDurabilityError(OSError):
    """Replacement succeeded, but directory durability is uncertain."""


@contextmanager
def owned_fdopen(fd, mode):
    """Own and close a descriptor even if fdopen fails."""

    try:
        with os.fdopen(fd, mode, closefd=False) as stream:
            yield stream
    finally:
        os.close(fd)


def publish_file(destination, writer, *, shared_gid=None):
    """Low-level pathname interface.

    Application code should use StorageRoot instead.
    """
    destination = Path(destination)

    directory_fd = os.open(
        destination.parent,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        publish_file_at(
            directory_fd, destination.name, writer,
            shared_gid=shared_gid,
        )
    finally:
        os.close(directory_fd)


def publish_file_at(directory_fd, name, writer, *, shared_gid=None):
    """Publish into an already validated directory descriptor."""
    if (
        not isinstance(name, str)
        or name in ("", ".", "..")
        or Path(name).name != name
    ):
        raise ValueError("Expected a single filename")

    destination = Path(name)
    mode = 0o600 if shared_gid is None else 0o660
    directory_fd = os.dup(directory_fd)

    temporary = None
    committed = False

    def check_destination():
        try:
            existing = os.stat(
                destination.name,
                dir_fd=directory_fd,
                follow_symlinks=False,
            )
        except FileNotFoundError:
            return

        if not stat.S_ISREG(existing.st_mode):
            raise ValueError(
                f"Destination is not a regular file: {destination}"
            )

    try:
        parent = os.fstat(directory_fd)

        if shared_gid is not None:
            if shared_gid not in {os.getegid(), *os.getgroups()}:
                raise PermissionError("Missing shared group")

            if parent.st_gid != shared_gid:
                raise PermissionError("Incorrect directory group")

            if stat.S_IMODE(parent.st_mode) != 0o2770:
                raise PermissionError("Incorrect shared directory mode")

        check_destination()

        name = f".publish-{secrets.token_hex(16)}.tmp"

        fd = os.open(
            name,
            os.O_WRONLY | os.O_CREAT |
            os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=directory_fd,
        )

        temporary = name

        with owned_fdopen(fd, "wb") as stream:
            writer(stream)
            stream.flush()

            os.fchmod(stream.fileno(), mode)

            info = os.fstat(stream.fileno())

            if stat.S_IMODE(info.st_mode) != mode:
                raise PermissionError("Incorrect output mode")

            if shared_gid is not None:
                if info.st_gid != shared_gid:
                    raise PermissionError("Incorrect output group")

            os.fsync(stream.fileno())

        check_destination()

        os.replace(
            temporary,
            destination.name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
        )

        committed = True

        try:
            os.fsync(directory_fd)
        except OSError as exc:
            raise PublicationDurabilityError(
                f"Published but durability uncertain: {destination}"
            ) from exc

    finally:
        try:
            if temporary is not None and not committed:
                try:
                    os.unlink(temporary, dir_fd=directory_fd)
                except FileNotFoundError:
                    pass
        finally:
            os.close(directory_fd)


def publish_bytes(destination, content, *, shared_gid=None):
    publish_file(
        destination,
        lambda stream: stream.write(content),
        shared_gid=shared_gid,
    )


def publish_text(
    destination, content, *,
    encoding="utf-8", shared_gid=None,
):
    publish_bytes(
        destination,
        content.encode(encoding),
        shared_gid=shared_gid,
    )
