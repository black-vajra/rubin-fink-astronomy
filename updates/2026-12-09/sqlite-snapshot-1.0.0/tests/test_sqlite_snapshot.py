import os
import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from sqlite_snapshot import (
    SnapshotError,
    create_sqlite_snapshot,
    validate_sqlite_snapshot,
)

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)

from generation_selection import (
    read_latest,
    select_generation,
)

from storage_policy import StorageRoot


class SnapshotTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.source_path = self.root / "source.sqlite3"
        self.destination = self.root / "snapshot.sqlite3"

        self.source = sqlite3.connect(self.source_path)
        self.addCleanup(self.source.close)

        self.source.execute("PRAGMA journal_mode=WAL")
        self.source.execute("PRAGMA wal_autocheckpoint=0")

        self.source.executescript("""
            CREATE TABLE objects (
                id INTEGER PRIMARY KEY
            );

            CREATE TABLE measurements (
                id INTEGER PRIMARY KEY,
                object_id INTEGER REFERENCES objects(id),
                magnitude REAL
            );

            INSERT INTO objects VALUES (1001);
            INSERT INTO measurements VALUES (1, 1001, 19.25);
        """)

        self.source.commit()

    def snapshot(self):
        return create_sqlite_snapshot(
            self.source, self.destination
        )

    def rows(self, path):
        uri = path.as_uri() + "?mode=ro&immutable=1"

        with closing(sqlite3.connect(uri, uri=True)) as db:
            return db.execute(
                "SELECT * FROM measurements ORDER BY id"
            ).fetchall()

    def test_committed_wal_preserved(self):
        wal = Path(str(self.source_path) + "-wal")
        self.assertGreater(wal.stat().st_size, 32)

        self.snapshot()

        self.assertEqual(
            self.rows(self.destination),
            [(1, 1001, 19.25)],
        )

        self.assertEqual(
            self.source.execute(
                "PRAGMA journal_mode"
            ).fetchone()[0],
            "wal",
        )

        self.assertEqual(
            self.destination.stat().st_mode & 0o777,
            0o600,
        )

        validate_sqlite_snapshot(self.destination)

        self.source.execute(
            "INSERT INTO measurements VALUES (2, 1001, 19.50)"
        )
        self.source.commit()

        self.assertEqual(
            self.rows(self.destination),
            [(1, 1001, 19.25)],
        )

    def test_read_only_source(self):
        uri = self.source_path.as_uri() + "?mode=ro"

        with closing(sqlite3.connect(uri, uri=True)) as reader:
            create_sqlite_snapshot(reader, self.destination)

        self.assertEqual(
            self.rows(self.destination),
            [(1, 1001, 19.25)],
        )

    def test_existing_destination_preserved(self):
        self.destination.write_bytes(b"previous")

        with self.assertRaises(FileExistsError):
            self.snapshot()

        self.assertEqual(
            self.destination.read_bytes(), b"previous"
        )

    def test_existing_sidecar_preserved(self):
        sidecar = Path(str(self.destination) + "-wal")
        sidecar.write_bytes(b"previous")

        with self.assertRaises(SnapshotError):
            self.snapshot()

        self.assertEqual(sidecar.read_bytes(), b"previous")
        self.assertFalse(self.destination.exists())

    def test_symlink_destination_rejected(self):
        self.destination.symlink_to(self.source_path)

        with self.assertRaises(FileExistsError):
            self.snapshot()

        self.assertTrue(self.destination.is_symlink())

    def test_nonprivate_parent_rejected(self):
        self.root.chmod(0o770)

        with self.assertRaises(SnapshotError):
            self.snapshot()

        self.assertFalse(self.destination.exists())

    def test_active_transaction_rejected(self):
        self.source.execute(
            "INSERT INTO measurements VALUES (2, 1001, 20.0)"
        )

        with self.assertRaises(SnapshotError):
            self.snapshot()

        self.assertTrue(self.source.in_transaction)
        self.assertFalse(self.destination.exists())

    def test_foreign_key_failure_cleans_snapshot(self):
        self.source.execute(
            "INSERT INTO measurements VALUES (2, 9999, 20.0)"
        )
        self.source.commit()

        with self.assertRaises(SnapshotError):
            self.snapshot()

        self.assertFalse(self.destination.exists())

        self.assertEqual(
            self.source.execute(
                "SELECT COUNT(*) FROM measurements"
            ).fetchone()[0],
            2,
        )

    def test_backup_timeout_cleans_snapshot(self):
        with patch(
            "sqlite_snapshot.time.monotonic",
            side_effect=[0.0, 61.0],
        ):
            with self.assertRaises(SnapshotError):
                self.snapshot()

        self.assertFalse(self.destination.exists())

        for suffix in ("-wal", "-shm", "-journal"):
            self.assertFalse(
                Path(str(self.destination) + suffix).exists()
            )

    def test_invalid_header_rejected(self):
        self.destination.write_bytes(b"not a database")

        with self.assertRaises(SnapshotError):
            validate_sqlite_snapshot(self.destination)

    def test_verified_generation_integration(self):
        reports = self.root / "reports"
        reports.mkdir(mode=0o700)

        storage = StorageRoot(reports)
        required = ["measurements.sqlite3"]

        def builder(stage):
            create_sqlite_snapshot(
                self.source,
                stage / "measurements.sqlite3",
            )

        def validator(stage):
            snapshot = stage / "measurements.sqlite3"

            validate_sqlite_snapshot(snapshot)

            self.assertEqual(
                self.rows(snapshot),
                [(1, 1001, 19.25)],
            )

        output = publish_verified_generation(
            storage,
            "generation-001",
            builder,
            required_files=required,
            provenance={"application": "snapshot-test"},
            validator=validator,
        )

        manifest = verify_generation(
            output, required_files=required
        )

        pointer = select_generation(
            storage,
            "generation-001",
            required_files=required,
            expected_current=None,
        )

        self.source.execute(
            "INSERT INTO measurements VALUES (2, 1001, 20.0)"
        )
        self.source.commit()

        validator(output)

        self.assertEqual(
            verify_generation(output, required_files=required),
            manifest,
        )

        self.assertEqual(
            read_latest(storage, required_files=required),
            pointer,
        )


if __name__ == "__main__":
    unittest.main()
