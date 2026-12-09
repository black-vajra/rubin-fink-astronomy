import hashlib
import json
import tempfile
import unittest

from pathlib import Path

from generation_manifest import (
    MANIFEST,
    ManifestError,
    publish_verified_generation,
    verify_generation,
)
from storage_policy import StorageRoot


class ManifestTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.storage = StorageRoot(self.root)

    @staticmethod
    def build(stage):
        (stage / "report.json").write_text("{}")
        (stage / "plots").mkdir()
        (stage / "plots/plot.bin").write_bytes(b"plot")
        (stage / "empty").mkdir()

    @staticmethod
    def validate(stage):
        json.loads((stage / "report.json").read_text())

    def publish(self, builder=None, validator=None, required=None):
        return publish_verified_generation(
            self.storage,
            "run",
            builder or self.build,
            required_files=required or ["report.json"],
            provenance={
                "source_revision": "test-fixture",
                "application": "manifest-regression",
            },
            validator=validator or self.validate,
        )

    def verify(self, output):
        return verify_generation(
            output, required_files=["report.json"]
        )

    def assert_unpublished(self):
        self.assertFalse((self.root / "run").exists())
        self.assertEqual(
            list(self.root.glob(".generation-*")), []
        )

    def test_complete_manifest(self):
        output = self.publish()
        manifest = self.verify(output)

        self.assertEqual(manifest["generation"], "run")
        self.assertEqual(manifest["schema_version"], 1)

        inventory = manifest["inventory"]

        self.assertEqual(
            inventory["directories"], ["empty", "plots"]
        )

        self.assertEqual(
            inventory["files"]["report.json"],
            {
                "bytes": 2,
                "sha256": hashlib.sha256(b"{}").hexdigest(),
            },
        )

        self.assertEqual(
            set(inventory["files"]),
            {"report.json", "plots/plot.bin"},
        )

    def test_missing_required_artifact(self):
        with self.assertRaises(ManifestError):
            self.publish(required=["report.json", "missing.csv"])

        self.assert_unpublished()

    def test_scientific_validation_failure(self):
        def reject(stage):
            raise ValueError("Invalid scientific result")

        with self.assertRaises(ValueError):
            self.publish(validator=reject)

        self.assert_unpublished()

    def test_same_size_content_change(self):
        output = self.publish()
        (output / "report.json").write_text("[]")

        with self.assertRaises(ManifestError):
            self.verify(output)

    def test_extra_file_detected(self):
        output = self.publish()
        (output / "unexpected.txt").write_text("unexpected")

        with self.assertRaises(ManifestError):
            self.verify(output)

    def test_missing_optional_file_detected(self):
        output = self.publish()
        (output / "plots/plot.bin").unlink()

        with self.assertRaises(ManifestError):
            self.verify(output)

    def test_extra_empty_directory_detected(self):
        output = self.publish()
        (output / "unexpected").mkdir()

        with self.assertRaises(ManifestError):
            self.verify(output)

    def test_sqlite_sidecar_rejected(self):
        def builder(stage):
            self.build(stage)
            (stage / "measurements.sqlite3-wal").touch()

        with self.assertRaises(ManifestError):
            self.publish(builder=builder)

        self.assert_unpublished()

    def test_reserved_manifest_rejected(self):
        def builder(stage):
            self.build(stage)
            (stage / MANIFEST).write_text("{}")

        with self.assertRaises(ManifestError):
            self.publish(builder=builder)

        self.assert_unpublished()

    def test_required_policy_mismatch(self):
        output = self.publish()

        with self.assertRaises(ManifestError):
            verify_generation(
                output,
                required_files=["plots/plot.bin"],
            )

    def test_generation_identifier_mismatch(self):
        output = self.publish()

        with self.assertRaises(ManifestError):
            verify_generation(
                output,
                required_files=["report.json"],
                expected_generation="different-run",
            )

    def test_symlink_artifact_rejected(self):
        outside = self.root / "outside"
        outside.write_text("unchanged")

        def builder(stage):
            self.build(stage)
            (stage / "alias").symlink_to(outside)

        with self.assertRaises((ManifestError, OSError)):
            self.publish(builder=builder)

        self.assertEqual(outside.read_text(), "unchanged")
        self.assert_unpublished()


if __name__ == "__main__":
    unittest.main()
