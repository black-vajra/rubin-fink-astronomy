import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atomic_generation import (
    GenerationDurabilityError,
    publish_generation,
)
from storage_policy import StorageRoot


class GenerationTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.policy = StorageRoot(self.root)

    def assert_no_staging(self):
        self.assertEqual(
            list(self.root.glob(".generation-*")), []
        )

    def assert_unpublished(self):
        self.assertFalse((self.root / "run").exists())
        self.assert_no_staging()

    @staticmethod
    def build(stage):
        (stage / "report.json").write_text("{}")
        (stage / "plots").mkdir()
        (stage / "plots" / "plot.bin").write_bytes(b"plot")

    def test_complete_generation(self):
        def builder(stage):
            self.assertFalse((self.root / "run").exists())
            self.build(stage)
            self.assertFalse((self.root / "run").exists())

        output = publish_generation(self.policy, "run", builder)

        self.assertEqual(output, self.root / "run")
        self.assertEqual((output / "report.json").read_text(), "{}")
        self.assertEqual(
            (output / "plots/plot.bin").read_bytes(), b"plot"
        )

        for directory in (output, output / "plots"):
            self.assertEqual(
                stat.S_IMODE(directory.stat().st_mode), 0o700
            )

        self.assertEqual(
            stat.S_IMODE((output / "report.json").stat().st_mode),
            0o600,
        )

        self.assert_no_staging()

    def test_shared_generation(self):
        gid = os.getegid()
        self.root.chmod(0o2770)

        policy = StorageRoot(self.root, shared_gid=gid)
        output = publish_generation(policy, "run", self.build)

        for item in (output, *output.rglob("*")):
            info = item.stat()
            self.assertEqual(info.st_gid, gid)

            expected = 0o2770 if item.is_dir() else 0o660
            self.assertEqual(stat.S_IMODE(info.st_mode), expected)

        self.assert_no_staging()

    def test_builder_failure(self):
        def builder(stage):
            self.build(stage)
            raise RuntimeError("Interrupted builder")

        with self.assertRaises(RuntimeError):
            publish_generation(self.policy, "run", builder)

        self.assert_unpublished()

    def test_symlink_rejected(self):
        outside = self.root / "outside"
        outside.write_text("unchanged")

        def builder(stage):
            (stage / "alias").symlink_to(outside)

        with self.assertRaises(PermissionError):
            publish_generation(self.policy, "run", builder)

        self.assertEqual(outside.read_text(), "unchanged")
        self.assert_unpublished()

    def test_hardlink_rejected(self):
        outside = self.root / "outside"
        outside.write_text("unchanged")

        original_mode = outside.stat().st_mode

        def builder(stage):
            os.link(outside, stage / "alias")

        with self.assertRaises(PermissionError):
            publish_generation(self.policy, "run", builder)

        self.assertEqual(outside.read_text(), "unchanged")
        self.assertEqual(outside.stat().st_mode, original_mode)
        self.assert_unpublished()

    def test_fifo_rejected(self):
        def builder(stage):
            os.mkfifo(stage / "pipe")

        with self.assertRaises(PermissionError):
            publish_generation(self.policy, "run", builder)

        self.assert_unpublished()

    def test_empty_generation_rejected(self):
        with self.assertRaises(ValueError):
            publish_generation(
                self.policy, "run", lambda stage: None
            )

        self.assert_unpublished()

    def test_existing_generation_preserved(self):
        original = self.root / "run"
        original.mkdir()
        (original / "report.json").write_text("original")

        inode = original.stat().st_ino

        with self.assertRaises(FileExistsError):
            publish_generation(self.policy, "run", self.build)

        self.assertEqual(original.stat().st_ino, inode)
        self.assertEqual(
            (original / "report.json").read_text(), "original"
        )
        self.assert_no_staging()

    def test_sync_failure_before_commit(self):
        with patch(
            "atomic_generation.os.fsync",
            side_effect=OSError("Injected sync failure"),
        ):
            with self.assertRaises(OSError):
                publish_generation(
                    self.policy, "run", self.build
                )

        self.assert_unpublished()

    def test_sync_failure_after_commit(self):
        real_sync = os.fsync
        parent = self.root.stat()

        def sync(fd):
            info = os.fstat(fd)

            if (
                info.st_dev == parent.st_dev
                and info.st_ino == parent.st_ino
            ):
                raise OSError("Injected parent sync failure")

            real_sync(fd)

        with patch("atomic_generation.os.fsync", side_effect=sync):
            with self.assertRaises(GenerationDurabilityError) as error:
                publish_generation(
                    self.policy, "run", self.build
                )

        self.assertTrue(error.exception.committed)
        self.assertEqual(
            (self.root / "run/report.json").read_text(), "{}"
        )
        self.assert_no_staging()


if __name__ == "__main__":
    unittest.main()
