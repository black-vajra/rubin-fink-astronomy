"""Content-only copying into a private generation staging directory."""

import os
import shutil
import stat

from pathlib import Path


class ProductCopyError(RuntimeError):
    """Invalid source artifact or destination storage policy."""


def copy_private_products(source, destination, *, shared_gid=None):
    """Copy a quiescent private product tree without importing metadata.

    Both trees must be trusted and exclusively controlled by the
    caller. The destination must be an existing empty private stage.

    Source ownership, ACLs, timestamps and permission metadata are
    deliberately not copied.

    Final synchronization and publication remain the responsibility
    of the atomic generation infrastructure.
    """

    source = Path(source)
    destination = Path(destination)

    for path in (source, destination):
        if (
            not path.is_absolute()
            or path.resolve() != path
            or not path.is_dir()
        ):
            raise ProductCopyError("Invalid copy root")

    if (
        source.is_relative_to(destination)
        or destination.is_relative_to(source)
    ):
        raise ProductCopyError("Overlapping copy trees")

    uid = os.geteuid()
    source_info = source.lstat()
    destination_info = destination.lstat()

    directory_mode = 0o700 if shared_gid is None else 0o2700

    if (
        destination_info.st_uid != uid
        or stat.S_IMODE(destination_info.st_mode) != directory_mode
        or (
            shared_gid is not None
            and destination_info.st_gid != shared_gid
        )
    ):
        raise ProductCopyError("Invalid private staging directory")

    if any(destination.iterdir()):
        raise ProductCopyError("Destination is not empty")

    def validate_source(path):

        info = path.lstat()

        if (
            info.st_uid != uid
            or info.st_dev != source_info.st_dev
            or info.st_mode & 0o077
        ):
            raise ProductCopyError(
                f"Invalid private source object: {path}"
            )

        if stat.S_ISDIR(info.st_mode):
            return

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
        ):
            raise ProductCopyError(
                f"Unsupported source object: {path}"
            )

    # Reject invalid source trees before copying anything.
    validate_source(source)

    for path in source.rglob("*"):
        validate_source(path)

    def validate_destination(path, mode):

        info = path.lstat()

        if (
            info.st_uid != uid
            or info.st_dev != destination_info.st_dev
            or stat.S_IMODE(info.st_mode) != mode
            or (
                shared_gid is not None
                and info.st_gid != shared_gid
            )
        ):
            raise ProductCopyError(
                f"Destination policy violation: {path}"
            )

    def transfer(src, dst):

        for item in sorted(src.iterdir()):

            validate_source(item)

            target = dst / item.name
            info = item.lstat()

            if stat.S_ISDIR(info.st_mode):

                target.mkdir(mode=0o700)

                # Preserve destination setgid inheritance.
                target.chmod(directory_mode)

                validate_destination(
                    target, directory_mode
                )

                transfer(item, target)

            else:

                with item.open("rb") as input_stream:

                    fd = os.open(
                        target,
                        os.O_WRONLY
                        | os.O_CREAT
                        | os.O_EXCL
                        | os.O_NOFOLLOW,
                        0o600,
                    )

                    with os.fdopen(fd, "wb") as output_stream:

                        os.fchmod(output_stream.fileno(), 0o600)

                        shutil.copyfileobj(
                            input_stream,
                            output_stream,
                            length=1024 * 1024,
                        )

                validate_destination(target, 0o600)

    transfer(source, destination)

    validate_destination(destination, directory_mode)

    return destination
