"""Publish complete directory generations without replacement.

Linux-specific implementation. No non-atomic fallback.
Builders must finish all writes and close their files before returning.
"""

import ctypes
import os
import secrets
import shutil
import stat
from pathlib import Path

from storage_policy import DIRECTORY_FLAGS


RENAME_NOREPLACE = 1


class GenerationDurabilityError(OSError):
    """Generation is visible, but durable publication is uncertain."""

    committed = True


def _rename_noreplace(parent_fd, source, destination):
    libc = ctypes.CDLL(None, use_errno=True)

    try:
        rename = libc.renameat2
    except AttributeError as exc:
        raise NotImplementedError(
            "renameat2 is required for generation publication"
        ) from exc

    rename.argtypes = [
        ctypes.c_int, ctypes.c_char_p,
        ctypes.c_int, ctypes.c_char_p,
        ctypes.c_uint,
    ]
    rename.restype = ctypes.c_int

    result = rename(
        parent_fd, os.fsencode(source),
        parent_fd, os.fsencode(destination),
        RENAME_NOREPLACE,
    )

    if result != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), destination)


def _identity(info):
    return info.st_dev, info.st_ino


def _validate(info, device, shared_gid):
    if info.st_dev != device:
        raise PermissionError("Generation crosses filesystem boundary")

    if info.st_uid != os.geteuid():
        raise PermissionError("Unexpected generation object owner")

    if shared_gid is not None and info.st_gid != shared_gid:
        raise PermissionError("Unexpected generation object group")


def _sync_tree(fd, device, shared_gid):
    """Validate, normalize permissions and synchronize bottom-up."""

    directory_mode = 0o700 if shared_gid is None else 0o2770
    file_mode = 0o600 if shared_gid is None else 0o660

    _validate(os.fstat(fd), device, shared_gid)

    count = 0

    for name in sorted(os.listdir(fd)):
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)

        _validate(info, device, shared_gid)

        if stat.S_ISDIR(info.st_mode):
            child = os.open(name, DIRECTORY_FLAGS, dir_fd=fd)

            try:
                if _identity(os.fstat(child)) != _identity(info):
                    raise RuntimeError("Directory changed during validation")

                count += _sync_tree(child, device, shared_gid)
            finally:
                os.close(child)

        elif stat.S_ISREG(info.st_mode):
            if info.st_nlink != 1:
                raise PermissionError("Hard-linked generation file")

            child = os.open(
                name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=fd,
            )

            try:
                opened = os.fstat(child)

                if (
                    _identity(opened) != _identity(info)
                    or not stat.S_ISREG(opened.st_mode)
                    or opened.st_nlink != 1
                ):
                    raise RuntimeError("File changed during validation")

                _validate(opened, device, shared_gid)

                os.fchmod(child, file_mode)
                os.fsync(child)
                count += 1
            finally:
                os.close(child)

        else:
            raise PermissionError(
                f"Unsupported generation object: {name}"
            )

    os.fchmod(fd, directory_mode)
    os.fsync(fd)

    return count


def publish_generation(storage, relative_path, builder):
    """Build and publish one new generation.

    The builder receives an unpublished staging directory.
    The destination must not already exist.
    """

    relative = Path(relative_path)

    with storage._open_parent(relative) as (parent_fd, name):
        if name.startswith("."):
            raise ValueError("Generation name must not be hidden")

        device = os.fstat(parent_fd).st_dev
        shared_gid = storage.shared_gid

        stage = ".generation-" + secrets.token_hex(16)
        stage_path = storage.root / relative.parent / stage

        stage_fd = None
        committed = False

        os.mkdir(stage, mode=0o700, dir_fd=parent_fd)

        try:
            stage_fd = os.open(
                stage, DIRECTORY_FLAGS, dir_fd=parent_fd
            )

            _validate(os.fstat(stage_fd), device, shared_gid)

            os.fchmod(
                stage_fd,
                0o700 if shared_gid is None else 0o2700,
            )

            builder(stage_path)

            count = _sync_tree(stage_fd, device, shared_gid)

            if count == 0:
                raise ValueError("Empty generation")

            current = os.stat(
                stage, dir_fd=parent_fd, follow_symlinks=False
            )

            if _identity(current) != _identity(os.fstat(stage_fd)):
                raise RuntimeError("Staging directory changed")

            _rename_noreplace(parent_fd, stage, name)
            committed = True

            try:
                os.fsync(parent_fd)
            except OSError as exc:
                raise GenerationDurabilityError(
                    f"Generation published but parent sync failed: {name}"
                ) from exc

            return storage.root / relative

        except BaseException as exc:
            if not committed:
                try:
                    shutil.rmtree(stage, dir_fd=parent_fd)
                except OSError as cleanup_error:
                    exc.add_note(
                        f"Staging cleanup failed: {cleanup_error}"
                    )

            raise

        finally:
            if stage_fd is not None:
                os.close(stage_fd)
