"""Construct and finalize unpublished scientific report products."""

import os
import stat

from pathlib import Path

from analytical_workspace import open_analytical_database
from derived_database import finalize_derived_database


class ProductError(RuntimeError):
    """Scientific product construction or validation failure."""


def build_scientific_products(workspace, builder):
    """Build products using a read-only analytical connection.

    The builder receives the analytical connection and a private
    output directory.

    The builder must finish all subprocesses and close all
    derived database connections before returning.

    The caller retains ownership of the analytical workspace.
    No publication or generation selection occurs here.
    """

    # Shared-storage preparation may have changed the caller's
    # umask. Private backend construction requires a separate
    # restrictive permission boundary.
    previous_umask = os.umask(0o077)

    try:
        output = workspace.directory / "products"

        output.mkdir(mode=0o700)

        with open_analytical_database(workspace) as analytical:
            result = builder(analytical, output)

        finalize_scientific_products(output)

        return output, result

    finally:
        os.umask(previous_umask)


def finalize_scientific_products(output):
    """Validate private product topology and finalize databases."""

    root = Path(output)

    if not root.is_absolute() or root.resolve() != root:
        raise ProductError("Canonical product directory required")

    uid = os.geteuid()
    root_info = root.lstat()

    if (
        not stat.S_ISDIR(root_info.st_mode)
        or root_info.st_uid != uid
        or root_info.st_mode & 0o077
    ):
        raise ProductError("Product root is not private")

    databases = []

    for path in sorted(root.rglob("*")):

        info = path.lstat()

        if (
            info.st_uid != uid
            or info.st_dev != root_info.st_dev
            or info.st_mode & 0o077
        ):
            raise ProductError(f"Invalid private artifact: {path}")

        if stat.S_ISDIR(info.st_mode):
            continue

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
        ):
            raise ProductError(f"Invalid artifact type: {path}")

        if path.suffix == ".sqlite3":
            databases.append(path)

    for database in databases:
        finalize_derived_database(database, root)

    # A successful backend has finished and released its writer
    # lock. The known empty lock file is not a scientific product.
    lock = root / "distant/distant-watch.lock"

    if os.path.lexists(lock):
        info = lock.lstat()

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_uid != uid
            or info.st_size != 0
        ):
            raise ProductError("Unexpected distant writer lock")

        lock.unlink()

    for path in root.rglob("*"):
        if path.name.endswith(("-wal", "-shm", "-journal")):
            raise ProductError(
                f"Unfinalized transaction artifact: {path}"
            )

    return databases
