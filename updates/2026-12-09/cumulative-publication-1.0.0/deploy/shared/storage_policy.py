"""Explicit, descriptor-anchored publication roots."""

import os
import stat
from contextlib import contextmanager
from pathlib import Path

from atomic_publication import publish_file_at


DIRECTORY_FLAGS = (
    os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
)


class StorageRoot:
    """An explicitly configured local or shared storage root.

    All destination paths are relative to this root.
    Existing directories only; no implicit directory creation.
    """

    def __init__(self, root, *, shared_gid=None):
        self.root = Path(root)
        self.shared_gid = shared_gid

        if not self.root.is_absolute():
            raise ValueError("Storage root must be absolute")

        if ".." in self.root.parts:
            raise ValueError("Invalid storage root")

        if shared_gid is not None:
            if shared_gid not in {os.getegid(), *os.getgroups()}:
                raise PermissionError("Missing configured group")

    def _validate_directory(self, fd):
        info = os.fstat(fd)
        mode = stat.S_IMODE(info.st_mode)

        if self.shared_gid is None:
            if info.st_uid != os.geteuid():
                raise PermissionError("Local directory owner mismatch")

            if mode & 0o022:
                raise PermissionError("Local directory is not owner-controlled")

        else:
            if info.st_gid != self.shared_gid:
                raise PermissionError("Shared directory group mismatch")

            if mode != 0o2770:
                raise PermissionError("Shared directory mode mismatch")

        return info

    @contextmanager
    def _open_parent(self, relative_path):
        relative = Path(relative_path)

        if (
            relative.is_absolute()
            or not relative.parts
            or ".." in relative.parts
        ):
            raise ValueError("Invalid relative publication path")

        fd = os.open("/", DIRECTORY_FLAGS)

        try:
            # Open every component without following symlinks.
            for component in self.root.parts[1:]:
                next_fd = os.open(
                    component, DIRECTORY_FLAGS, dir_fd=fd
                )
                os.close(fd)
                fd = next_fd

            root_info = self._validate_directory(fd)

            for component in relative.parts[:-1]:
                next_fd = os.open(
                    component, DIRECTORY_FLAGS, dir_fd=fd
                )
                os.close(fd)
                fd = next_fd

                info = self._validate_directory(fd)

                if info.st_dev != root_info.st_dev:
                    raise PermissionError("Filesystem boundary crossed")

            yield fd, relative.name

        finally:
            os.close(fd)

    def publish_file(self, relative_path, writer):
        with self._open_parent(relative_path) as (fd, name):
            publish_file_at(
                fd, name, writer,
                shared_gid=self.shared_gid,
            )

    def publish_bytes(self, relative_path, content):
        self.publish_file(
            relative_path,
            lambda stream: stream.write(content),
        )

    def publish_text(self, relative_path, content, *, encoding="utf-8"):
        self.publish_bytes(
            relative_path, content.encode(encoding)
        )
