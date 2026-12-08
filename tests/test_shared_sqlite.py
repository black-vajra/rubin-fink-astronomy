"""Regression tests for shared SQLite initialization."""

import os
import sys
import stat
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src/shared")
)

from shared_sqlite import (
    prepare_shared_database,
    connect_shared
)


class SharedSQLiteTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix=".sqlite-regression-",
            dir="/srv/research/staging"
        )

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.root.chmod(0o2770)
        self.path = self.root / "test.sqlite3"

    def check_mode(self, path):
        info = path.stat()
        self.assertEqual(info.st_gid, 3000)
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o660)

    def test_initialize(self):
        prepare_shared_database(self.path)
        self.check_mode(self.path)
        self.assertEqual(self.path.stat().st_size, 0)

    def test_wal_and_sidecars(self):
        db = connect_shared(self.path)
        self.addCleanup(db.close)

        self.assertEqual(
            db.execute("PRAGMA journal_mode=WAL").fetchone()[0],
            "wal"
        )

        db.execute("CREATE TABLE sample(value INTEGER)")
        db.execute("INSERT INTO sample VALUES (42)")
        db.commit()

        for suffix in ("", "-wal", "-shm"):
            self.check_mode(Path(str(self.path) + suffix))

        self.assertEqual(
            db.execute("PRAGMA quick_check").fetchone()[0],
            "ok"
        )

    def test_rollback_journal(self):
        db = connect_shared(self.path)
        self.addCleanup(db.close)

        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("CREATE TABLE sample(value INTEGER)")
        db.commit()

        db.execute("INSERT INTO sample VALUES (42)")

        self.check_mode(Path(str(self.path) + "-journal"))

        db.rollback()

    def test_existing_database_preserved(self):
        db = connect_shared(self.path)

        db.execute("CREATE TABLE sample(value INTEGER)")
        db.execute("INSERT INTO sample VALUES (42)")
        db.commit()
        db.close()

        original = self.path.read_bytes()

        prepare_shared_database(self.path)

        self.assertEqual(self.path.read_bytes(), original)
        self.check_mode(self.path)

        db = connect_shared(self.path)
        self.addCleanup(db.close)

        self.assertEqual(
            db.execute("SELECT value FROM sample").fetchall(),
            [(42,)]
        )

    def test_incompatible_permissions(self):
        self.path.write_bytes(b"preserve")
        self.path.chmod(0o640)

        with self.assertRaises(PermissionError):
            prepare_shared_database(self.path)

        self.assertEqual(self.path.read_bytes(), b"preserve")
        self.assertEqual(
            stat.S_IMODE(self.path.stat().st_mode),
            0o640
        )

    def test_missing_setgid(self):
        self.root.chmod(0o770)

        with self.assertRaises(PermissionError):
            prepare_shared_database(self.path)

        self.assertFalse(self.path.exists())

    def test_symbolic_destination(self):
        original = self.root / "original"
        original.write_bytes(b"preserve")

        self.path.symlink_to(original)

        with self.assertRaises(PermissionError):
            prepare_shared_database(self.path)

        self.assertTrue(self.path.is_symlink())
        self.assertEqual(original.read_bytes(), b"preserve")

    def test_orphaned_sidecar(self):
        sidecar = Path(str(self.path) + "-wal")
        sidecar.write_bytes(b"preserve")

        with self.assertRaises(PermissionError):
            prepare_shared_database(self.path)

        self.assertFalse(self.path.exists())
        self.assertEqual(sidecar.read_bytes(), b"preserve")

    def test_incompatible_sidecar(self):
        prepare_shared_database(self.path)

        sidecar = Path(str(self.path) + "-wal")
        sidecar.write_bytes(b"preserve")
        sidecar.chmod(0o600)

        with self.assertRaises(PermissionError):
            prepare_shared_database(self.path)

        self.assertEqual(sidecar.read_bytes(), b"preserve")

    def test_directory_destination(self):
        self.path.mkdir()

        with self.assertRaises(PermissionError):
            prepare_shared_database(self.path)


if __name__ == "__main__":
    unittest.main(verbosity=2)
