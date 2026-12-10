import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path

from derived_database import finalize_derived_database
from sqlite_snapshot import SnapshotError


class DerivedDatabaseTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.path = self.root / "derived.sqlite3"

    def create(self, mode="WAL", invalid=False):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(f"PRAGMA journal_mode={mode}")

            db.executescript("""
                CREATE TABLE objects (
                    id INTEGER PRIMARY KEY
                );

                CREATE TABLE measurements (
                    id INTEGER PRIMARY KEY,
                    object_id INTEGER REFERENCES objects(id),
                    magnitude REAL
                );

                INSERT INTO objects VALUES (1001);
                INSERT INTO measurements VALUES (1,1001,19.25);
            """)

            if invalid:
                db.execute(
                    "INSERT INTO measurements VALUES (2,9999,20.0)"
                )

            db.commit()

        self.path.chmod(0o600)

    def finalize(self):
        return finalize_derived_database(
            self.path, self.root
        )

    def assert_finalized(self):
        with self.path.open("rb") as stream:
            self.assertEqual(
                stream.read(100)[18:20], b"\x01\x01"
            )

        for suffix in ("-wal", "-shm", "-journal"):
            self.assertFalse(
                Path(str(self.path) + suffix).exists()
            )

        uri = self.path.as_uri() + "?mode=ro&immutable=1"

        with closing(sqlite3.connect(uri, uri=True)) as db:
            self.assertEqual(
                db.execute(
                    "SELECT * FROM measurements"
                ).fetchall(),
                [(1, 1001, 19.25)],
            )

    def test_wal_database_finalized(self):
        self.create()
        self.finalize()
        self.assert_finalized()

    def test_delete_database_finalized(self):
        self.create(mode="DELETE")
        self.finalize()
        self.assert_finalized()

    def test_repeated_finalization(self):
        self.create()
        self.finalize()
        self.finalize()
        self.assert_finalized()

    def test_invalid_foreign_key_rejected(self):
        self.create(invalid=True)

        with self.assertRaises(SnapshotError):
            self.finalize()

    def test_nonprivate_workspace_rejected(self):
        self.create()
        self.root.chmod(0o770)

        with self.assertRaises(SnapshotError):
            self.finalize()

    def test_nonprivate_database_rejected(self):
        self.create()
        self.path.chmod(0o660)

        with self.assertRaises(SnapshotError):
            self.finalize()

    def test_symlink_rejected(self):
        self.create()
        alias = self.root / "alias.sqlite3"
        alias.symlink_to(self.path)

        with self.assertRaises(SnapshotError):
            finalize_derived_database(alias, self.root)

    def test_hardlink_rejected(self):
        self.create()
        alias = self.root / "alias.sqlite3"
        alias.hardlink_to(self.path)

        with self.assertRaises(SnapshotError):
            self.finalize()

    def test_outside_workspace_rejected(self):
        self.create()
        nested = self.root / "nested"
        nested.mkdir(mode=0o700)

        with self.assertRaises(SnapshotError):
            finalize_derived_database(self.path, nested)

    def test_active_writer_rejected(self):
        self.create()

        with closing(sqlite3.connect(self.path)) as writer:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute(
                "INSERT INTO measurements VALUES (2,1001,20.0)"
            )

            with self.assertRaises(
                (SnapshotError, sqlite3.OperationalError)
            ):
                self.finalize()

            self.assertTrue(writer.in_transaction)
            writer.rollback()

        self.finalize()
        self.assert_finalized()


if __name__ == "__main__":
    unittest.main()
