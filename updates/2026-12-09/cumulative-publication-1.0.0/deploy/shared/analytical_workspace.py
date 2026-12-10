"""Private, temporary, consistent SQLite analytical workspaces."""

import hashlib
import os
import sqlite3
import stat
import tempfile

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from sqlite_snapshot import create_sqlite_snapshot


def utc():
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class AnalyticalWorkspace:
    directory: Path
    snapshot: Path
    provenance: dict


@contextmanager
def analytical_workspace(
    source,
    scratch_root,
    *,
    timeout_seconds=300.0,
):
    """Create a temporary, validated analytical database.

    The source connection remains caller-owned.

    Scratch storage must be explicitly configured, outside
    the published generation tree, and private to the
    effective user.

    All analytical connections and subprocesses must finish
    before the workspace context exits.
    """

    scratch_root = Path(scratch_root)

    if (
        not scratch_root.is_absolute()
        or ".." in scratch_root.parts
        or scratch_root.resolve() != scratch_root
    ):
        raise ValueError("Canonical scratch root required")

    info = scratch_root.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
    ):
        raise PermissionError("Scratch root must be private")

    started = utc()

    with tempfile.TemporaryDirectory(
        prefix="analysis-",
        dir=scratch_root,
    ) as temporary:

        directory = Path(temporary)
        snapshot = directory / "measurements.sqlite3"

        create_sqlite_snapshot(
            source,
            snapshot,
            timeout_seconds=timeout_seconds,
        )

        with snapshot.open("rb") as stream:
            digest = hashlib.file_digest(
                stream, "sha256"
            ).hexdigest()

        provenance = {
            "schema_version": 1,
            "snapshot_started_utc": started,
            "snapshot_completed_utc": utc(),
            "snapshot_bytes": snapshot.stat().st_size,
            "snapshot_sha256": digest,
            "sqlite_version": sqlite3.sqlite_version,
            "snapshot_retained": False,
        }

        yield AnalyticalWorkspace(
            directory=directory,
            snapshot=snapshot,
            provenance=provenance,
        )


@contextmanager
def open_analytical_database(workspace):
    """Open an exclusively read-only analytical connection."""

    uri = workspace.snapshot.as_uri() + "?mode=ro&immutable=1"

    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")

        yield db
