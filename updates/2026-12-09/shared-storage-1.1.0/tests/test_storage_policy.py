import os
import stat
import tempfile
import unittest
from pathlib import Path

from storage_policy import StorageRoot


class StoragePolicyTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.base = Path(workspace.name)
        self.root = self.base / "storage"
        self.root.mkdir(mode=0o700)

        self.outside = self.base / "outside"
        self.outside.mkdir(mode=0o700)

        self.policy = StorageRoot(self.root)

    def test_local_publication(self):
        self.policy.publish_text("report.json", "{}")

        output = self.root / "report.json"
        self.assertEqual(output.read_text(), "{}")
        self.assertEqual(
            stat.S_IMODE(output.stat().st_mode), 0o600
        )

    def test_nested_publication(self):
        (self.root / "reports").mkdir(mode=0o700)

        self.policy.publish_text("reports/latest.html", "valid")

        self.assertEqual(
            (self.root / "reports/latest.html").read_text(),
            "valid",
        )

    def test_absolute_destination_rejected(self):
        with self.assertRaises(ValueError):
            self.policy.publish_text(
                self.outside / "escape", "invalid"
            )

        self.assertFalse((self.outside / "escape").exists())

    def test_parent_traversal_rejected(self):
        with self.assertRaises(ValueError):
            self.policy.publish_text(
                "../outside/escape", "invalid"
            )

        self.assertFalse((self.outside / "escape").exists())

    def test_nested_symlink_escape_rejected(self):
        (self.root / "alias").symlink_to(
            self.outside, target_is_directory=True
        )

        with self.assertRaises(OSError):
            self.policy.publish_text("alias/escape", "invalid")

        self.assertFalse((self.outside / "escape").exists())

    def test_symlink_storage_root_rejected(self):
        alias = self.base / "alias"
        alias.symlink_to(self.root, target_is_directory=True)

        policy = StorageRoot(alias)

        with self.assertRaises(OSError):
            policy.publish_text("escape", "invalid")

        self.assertFalse((self.root / "escape").exists())

    def test_missing_directory_rejected(self):
        with self.assertRaises(FileNotFoundError):
            self.policy.publish_text("missing/report", "invalid")

        self.assertFalse((self.root / "missing").exists())

    def test_writable_local_directory_rejected(self):
        self.root.chmod(0o770)

        with self.assertRaises(PermissionError):
            self.policy.publish_text("report", "invalid")

        self.assertFalse((self.root / "report").exists())

    def test_shared_publication(self):
        gid = os.getegid()
        self.root.chmod(0o2770)

        policy = StorageRoot(self.root, shared_gid=gid)
        policy.publish_text("report", "shared")

        info = (self.root / "report").stat()

        self.assertEqual(info.st_gid, gid)
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o660)

    def test_invalid_shared_subdirectory(self):
        self.root.chmod(0o2770)
        (self.root / "reports").mkdir(mode=0o700)

        policy = StorageRoot(
            self.root, shared_gid=os.getegid()
        )

        with self.assertRaises(PermissionError):
            policy.publish_text("reports/report", "invalid")

        self.assertFalse(
            (self.root / "reports/report").exists()
        )

    def test_relative_root_rejected(self):
        with self.assertRaises(ValueError):
            StorageRoot("relative/storage")


if __name__ == "__main__":
    unittest.main()
