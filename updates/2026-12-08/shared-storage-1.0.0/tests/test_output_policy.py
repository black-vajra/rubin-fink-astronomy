import fcntl
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "deploy/shared")
)

import output_policy as policy


class OutputPolicyTests(unittest.TestCase):

    def setUp(self):
        previous_umask = os.umask(0o007)
        self.addCleanup(os.umask, previous_umask)

        shared = tempfile.TemporaryDirectory(
            prefix=".output-policy-",
            dir="/srv/research/staging"
        )

        local = tempfile.TemporaryDirectory()

        self.addCleanup(shared.cleanup)
        self.addCleanup(local.cleanup)

        self.shared = Path(shared.name)
        self.shared.chmod(0o2770)

        self.local = Path(local.name)

    def check_shared_file(self, path):
        info = path.stat()
        self.assertEqual(info.st_gid, 3000)
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o660)

    def test_local_output(self):
        target = self.local / "report.json"
        policy.write_output_text(target, "local")
        self.assertEqual(target.read_text(), "local")
        self.assertFalse(policy.is_shared(target))

    def test_shared_output(self):
        target = self.shared / "report.json"

        policy.write_output_text(target, "first")
        policy.write_output_text(target, "second")

        self.assertEqual(target.read_text(), "second")
        self.check_shared_file(target)

    def test_shared_directory_alias(self):
        alias = self.local / "shared"
        alias.symlink_to(self.shared, target_is_directory=True)

        target = alias / "report.json"

        self.assertTrue(policy.is_shared(target))
        policy.write_output_text(target, "shared")
        self.check_shared_file(self.shared / "report.json")

    def test_shared_directory_creation(self):
        target = self.shared / "runs" / "report"

        policy.prepare_output_directory(target)

        self.assertEqual(
            stat.S_IMODE(target.stat().st_mode),
            0o2770
        )
        self.assertEqual(target.stat().st_gid, 3000)

    def test_direct_escape_rejected(self):
        target = self.shared / "escape.json"
        original = self.local / "original.json"
        original.write_text("preserve")
        target.symlink_to(original)

        with self.assertRaises(PermissionError):
            policy.write_output_text(target, "invalid")

        self.assertEqual(original.read_text(), "preserve")

    def test_aliased_escape_rejected(self):
        alias = self.local / "shared"
        alias.symlink_to(self.shared, target_is_directory=True)

        original = self.local / "original.sqlite3"
        original.write_bytes(b"preserve")

        target = alias / "escape.sqlite3"
        target.symlink_to(original)

        with self.assertRaises(PermissionError):
            policy.connect_output_database(target)

        self.assertEqual(original.read_bytes(), b"preserve")

    def test_storage_guard_failure(self):
        target = self.shared / "blocked.sqlite3"

        with patch.object(
            policy,
            "verify_shared_directory",
            side_effect=PermissionError("Injected guard failure")
        ):
            with self.assertRaises(PermissionError):
                policy.connect_output_database(target)

        self.assertFalse(target.exists())

    def test_shared_database(self):
        target = self.shared / "test.sqlite3"

        db = policy.connect_output_database(target)
        self.addCleanup(db.close)

        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE sample(value INTEGER)")
        db.execute("INSERT INTO sample VALUES (42)")
        db.commit()

        for suffix in ("", "-wal", "-shm"):
            self.check_shared_file(Path(str(target) + suffix))

        self.assertEqual(
            db.execute("PRAGMA quick_check").fetchone()[0],
            "ok"
        )

    def test_writer_lock_contention(self):
        target = self.shared / "writer.lock"

        with policy.open_writer_lock(target) as first:
            fcntl.flock(first, fcntl.LOCK_EX | fcntl.LOCK_NB)

            with policy.open_writer_lock(target) as second:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(
                        second,
                        fcntl.LOCK_EX | fcntl.LOCK_NB
                    )

        self.check_shared_file(target)

    def test_incompatible_lock_rejected(self):
        target = self.shared / "writer.lock"
        target.touch()
        target.chmod(0o600)

        with self.assertRaises(PermissionError):
            policy.open_writer_lock(target)

        self.assertEqual(
            stat.S_IMODE(target.stat().st_mode),
            0o600
        )

    def test_incompatible_directory_rejected(self):
        self.shared.chmod(0o770)

        with self.assertRaises(PermissionError):
            policy.write_output_text(
                self.shared / "report.json",
                "invalid"
            )

        self.assertFalse(
            (self.shared / "report.json").exists()
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
