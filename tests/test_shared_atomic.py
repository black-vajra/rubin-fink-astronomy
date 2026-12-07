"""Regression tests for shared atomic research output."""

import importlib.util
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SOURCE = (
    Path(__file__).resolve().parents[1]
    / "src/shared/shared_atomic.py"
)

spec = importlib.util.spec_from_file_location(
    "shared_atomic", SOURCE
)

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

TEST_ROOT = Path("/srv/research/staging")


class SharedAtomicTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix=".atomic-regression-",
            dir=TEST_ROOT
        )

        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        os.chown(self.root, -1, 3000)
        self.root.chmod(0o2770)

        self.target = self.root / "state.txt"

    def test_create(self):
        module.atomic_write_text(self.target, "first")

        self.assertEqual(self.target.read_text(), "first")
        self.assertEqual(
            stat.S_IMODE(self.target.stat().st_mode),
            0o660
        )
        self.assertEqual(self.target.stat().st_gid, 3000)

    def test_replace(self):
        module.atomic_write_text(self.target, "first")
        module.atomic_write_text(self.target, "second")

        self.assertEqual(self.target.read_text(), "second")
        self.assertEqual(
            stat.S_IMODE(self.target.stat().st_mode),
            0o660
        )

    def test_missing_setgid(self):
        self.root.chmod(0o770)

        with self.assertRaises(PermissionError):
            module.atomic_write_text(self.target, "invalid")

        self.assertFalse(self.target.exists())

    def test_wrong_group(self):
        os.chown(self.root, -1, os.getgid())

        with self.assertRaises(PermissionError):
            module.atomic_write_text(self.target, "invalid")

        self.assertFalse(self.target.exists())

    def test_symbolic_destination(self):
        original = self.root / "original.txt"

        original.write_text("preserve")
        self.target.symlink_to(original)

        with self.assertRaises(ValueError):
            module.atomic_write_text(self.target, "invalid")

        self.assertTrue(self.target.is_symlink())
        self.assertEqual(original.read_text(), "preserve")

    def test_replace_failure_preserves_original(self):
        module.atomic_write_text(self.target, "preserve")

        before = set(self.root.iterdir())

        with patch.object(
            module.os,
            "replace",
            side_effect=OSError("Injected failure")
        ):
            with self.assertRaises(OSError):
                module.atomic_write_text(
                    self.target, "invalid"
                )

        self.assertEqual(self.target.read_text(), "preserve")
        self.assertEqual(set(self.root.iterdir()), before)

    def test_unicode_content(self):
        content = "Rubin observations — α, δ"

        module.atomic_write_text(self.target, content)

        self.assertEqual(
            self.target.read_text(encoding="utf-8"),
            content
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
