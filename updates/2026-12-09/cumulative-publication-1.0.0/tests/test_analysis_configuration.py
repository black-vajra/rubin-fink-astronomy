import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace

from analysis_configuration import (
    analysis_configuration,
    capture_fields,
    write_fields_snapshot,
)


class ConfigurationTests(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)

        self.deployment = self.root / "deployment"
        self.deployment.mkdir()

        self.code = self.deployment / "science.py"
        self.code.write_text("VERSION = 1\n")

        self.fields = self.root / "fields.json"
        self.fields.write_text("{}")

        self.args = SimpleNamespace(
            fields=self.fields,
            days=90,
            offline=True,
            extra_input=[],
            force=False,
        )

    def fingerprint(self):

        return analysis_configuration(
            self.args,
            self.deployment,
        )

    def test_identical_configuration_is_stable(self):

        self.assertEqual(
            self.fingerprint(),
            self.fingerprint(),
        )

    def test_changed_fields_invalidates_configuration(self):

        old = self.fingerprint()

        self.fields.write_text('{"changed": true}')

        self.assertNotEqual(old, self.fingerprint())

    def test_changed_days_invalidates_configuration(self):

        old = self.fingerprint()

        self.args.days = 30

        self.assertNotEqual(old, self.fingerprint())

    def test_changed_offline_mode_invalidates_configuration(self):

        old = self.fingerprint()

        self.args.offline = False

        self.assertNotEqual(old, self.fingerprint())

    def test_changed_input_root_invalidates_configuration(self):

        old = self.fingerprint()

        self.args.extra_input = [self.root / "archive"]

        self.assertNotEqual(old, self.fingerprint())

    def test_input_order_is_irrelevant(self):

        a = self.root / "archive-a"
        b = self.root / "archive-b"

        self.args.extra_input = [a, b]
        old = self.fingerprint()

        self.args.extra_input = [b, a, a]

        self.assertEqual(old, self.fingerprint())

    def test_changed_code_invalidates_configuration(self):

        old = self.fingerprint()

        self.code.write_text("VERSION = 2\n")

        self.assertNotEqual(old, self.fingerprint())

    def test_force_is_not_scientific_configuration(self):

        old = self.fingerprint()

        self.args.force = True

        self.assertEqual(old, self.fingerprint())

    def test_missing_fields_rejected(self):

        self.fields.unlink()

        with self.assertRaises(ValueError):
            self.fingerprint()

    def test_empty_implementation_rejected(self):

        self.code.unlink()

        with self.assertRaises(ValueError):
            self.fingerprint()


    def test_captured_bytes_are_independent_of_source_changes(self):

        original = capture_fields(self.fields)

        fingerprint = analysis_configuration(
            self.args,
            self.deployment,
            fields_bytes=original,
        )

        self.fields.write_text('{"replacement": true}')

        self.assertEqual(
            fingerprint,
            analysis_configuration(
                self.args,
                self.deployment,
                fields_bytes=original,
            ),
        )

        self.assertNotEqual(fingerprint, self.fingerprint())

    def test_private_snapshot_preserves_exact_bytes(self):

        original = capture_fields(self.fields)

        workspace = self.root / "workspace"
        workspace.mkdir(mode=0o700)

        captured = write_fields_snapshot(
            workspace, original
        )

        self.assertEqual(captured.read_bytes(), original)
        self.assertEqual(captured.stat().st_mode & 0o777, 0o400)

        self.fields.write_text('{"modified": true}')

        self.assertEqual(captured.read_bytes(), original)

        with self.assertRaises(FileExistsError):
            write_fields_snapshot(workspace, b"replacement")

    def test_snapshot_rejects_nonprivate_workspace(self):

        workspace = self.root / "workspace"
        workspace.mkdir()
        workspace.chmod(0o755)

        with self.assertRaises(PermissionError):
            write_fields_snapshot(workspace, b"{}")

    def test_snapshot_rejects_existing_symbolic_link(self):

        workspace = self.root / "workspace"
        workspace.mkdir(mode=0o700)

        original = capture_fields(self.fields)

        (workspace / "fields.json").symlink_to(self.fields)

        with self.assertRaises(FileExistsError):
            write_fields_snapshot(workspace, b"replacement")

        self.assertEqual(self.fields.read_bytes(), original)

    def test_missing_source_rejected_during_capture(self):

        self.fields.unlink()

        with self.assertRaises(ValueError):
            capture_fields(self.fields)


if __name__ == "__main__":
    unittest.main()
