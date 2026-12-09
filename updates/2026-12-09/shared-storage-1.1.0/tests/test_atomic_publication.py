import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from atomic_publication import (
    publish_file,
    publish_bytes,
    publish_text,
    PublicationDurabilityError,
)


class PublicationTests(unittest.TestCase):

    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)
        self.output = self.root / "output.dat"

    def assert_no_temporary_files(self):
        self.assertEqual(
            list(self.root.glob(".publish-*.tmp")), []
        )

    def test_text_publication(self):
        publish_text(self.output, "Scientific report")
        self.assertEqual(
            self.output.read_text(), "Scientific report"
        )
        self.assertEqual(
            stat.S_IMODE(self.output.stat().st_mode), 0o600
        )
        self.assert_no_temporary_files()

    def test_binary_publication(self):
        publish_bytes(self.output, b"\x00\x01\xff")
        self.assertEqual(
            self.output.read_bytes(), b"\x00\x01\xff"
        )

    def test_atomic_replacement(self):
        publish_text(self.output, "old")

        with self.output.open("rb") as reader:
            publish_text(self.output, "new")
            self.assertEqual(reader.read(), b"old")

        self.assertEqual(self.output.read_text(), "new")

    def test_writer_failure_preserves_previous(self):
        publish_text(self.output, "valid")

        def failing_writer(stream):
            stream.write(b"incomplete")
            raise RuntimeError("Simulated interruption")

        with self.assertRaises(RuntimeError):
            publish_file(self.output, failing_writer)

        self.assertEqual(self.output.read_text(), "valid")
        self.assert_no_temporary_files()

    def test_initial_publication_failure(self):
        def failing_writer(stream):
            stream.write(b"incomplete")
            raise RuntimeError("Simulated failure")

        with self.assertRaises(RuntimeError):
            publish_file(self.output, failing_writer)

        self.assertFalse(self.output.exists())
        self.assert_no_temporary_files()

    def test_symlink_rejected(self):
        target = self.root / "target"
        target.write_text("protected")
        self.output.symlink_to(target)

        with self.assertRaises(ValueError):
            publish_text(self.output, "invalid")

        self.assertEqual(target.read_text(), "protected")
        self.assertTrue(self.output.is_symlink())

    def test_directory_destination_rejected(self):
        self.output.mkdir()

        with self.assertRaises(ValueError):
            publish_text(self.output, "invalid")

    def test_rename_failure_preserves_previous(self):
        publish_text(self.output, "valid")

        with patch(
            "atomic_publication.os.replace",
            side_effect=OSError("Rename failure"),
        ):
            with self.assertRaises(OSError):
                publish_text(self.output, "replacement")

        self.assertEqual(self.output.read_text(), "valid")
        self.assert_no_temporary_files()

    def test_file_sync_failure_preserves_previous(self):
        publish_text(self.output, "valid")

        with patch(
            "atomic_publication.os.fsync",
            side_effect=OSError("File sync failure"),
        ):
            with self.assertRaises(OSError):
                publish_text(self.output, "replacement")

        self.assertEqual(self.output.read_text(), "valid")
        self.assert_no_temporary_files()

    def test_directory_sync_failure_after_commit(self):
        publish_text(self.output, "old")

        real_fsync = os.fsync

        def failing_directory_sync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError("Directory sync failure")
            real_fsync(fd)

        with patch(
            "atomic_publication.os.fsync",
            side_effect=failing_directory_sync,
        ):
            with self.assertRaises(PublicationDurabilityError):
                publish_text(self.output, "new")

        self.assertEqual(self.output.read_text(), "new")
        self.assert_no_temporary_files()

    def test_shared_permissions(self):
        gid = os.getegid()
        self.root.chmod(0o2770)

        publish_text(self.output, "shared", shared_gid=gid)

        info = self.output.stat()
        self.assertEqual(info.st_gid, gid)
        self.assertEqual(stat.S_IMODE(info.st_mode), 0o660)

    def test_invalid_shared_directory(self):
        with self.assertRaises(PermissionError):
            publish_text(
                self.output, "invalid",
                shared_gid=os.getegid(),
            )

        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
