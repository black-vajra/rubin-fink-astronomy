import hashlib
import json
import os
import tempfile
import unittest

from pathlib import Path

from generation_manifest import (
    ManifestError,
    publish_verified_generation,
    verify_generation,
    verify_generation_at,
)
from generation_selection import select_generation
from storage_policy import StorageRoot


class VerificationContractTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.storage = StorageRoot(self.root)
        self.required = ["report.json"]

    @staticmethod
    def build(stage):
        (stage / "report.json").write_text("{}")

    @staticmethod
    def validate(stage):
        json.loads((stage / "report.json").read_text())

    def publish(self, builder=None, validator=None):
        return publish_verified_generation(
            self.storage,
            "run",
            builder or self.build,
            required_files=self.required,
            provenance={"application": "contract-test"},
            validator=validator or self.validate,
        )

    def assert_rejected_by_both(self, output):
        with self.assertRaises(ManifestError):
            verify_generation(
                output, required_files=self.required
            )

        with self.assertRaises(ManifestError):
            select_generation(
                self.storage,
                "run",
                required_files=self.required,
                expected_current=None,
            )

        self.assertFalse(
            (self.root / "LATEST.json").exists()
        )

    def assert_unpublished(self):
        self.assertFalse((self.root / "run").exists())
        self.assertEqual(
            list(self.root.glob(".generation-*")), []
        )

    def test_descriptor_verifier_parity(self):
        output = self.publish()

        fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)

        try:
            manifest, digest = verify_generation_at(
                fd,
                required_files=self.required,
                expected_generation="run",
            )
        finally:
            os.close(fd)

        self.assertEqual(
            manifest,
            verify_generation(
                output, required_files=self.required
            ),
        )

        self.assertEqual(
            digest,
            hashlib.sha256(
                (output / "MANIFEST.json").read_bytes()
            ).hexdigest(),
        )

        pointer = select_generation(
            self.storage,
            "run",
            required_files=self.required,
            expected_current=None,
        )

        self.assertEqual(pointer["manifest_sha256"], digest)

    def test_malformed_manifest_rejected_consistently(self):
        output = self.publish()
        (output / "MANIFEST.json").write_text("{invalid")

        self.assert_rejected_by_both(output)

    def test_duplicate_manifest_key_rejected(self):
        output = self.publish()
        path = output / "MANIFEST.json"

        original = path.read_text()
        path.write_text(
            '{"schema_version": 1,' + original.lstrip()[1:]
        )

        self.assert_rejected_by_both(output)

    def test_boolean_schema_version_rejected(self):
        output = self.publish()
        path = output / "MANIFEST.json"

        manifest = json.loads(path.read_text())
        manifest["schema_version"] = True
        path.write_text(json.dumps(manifest))

        self.assert_rejected_by_both(output)

    def test_invalid_timestamp_rejected(self):
        output = self.publish()
        path = output / "MANIFEST.json"

        manifest = json.loads(path.read_text())
        manifest["created_utc"] = "not-a-timestamp"
        path.write_text(json.dumps(manifest))

        self.assert_rejected_by_both(output)

    def test_missing_artifact_rejected_before_validator(self):
        def validator(stage):
            self.fail("Validator must not be invoked")

        with self.assertRaises(ManifestError):
            self.publish(
                builder=lambda stage: None,
                validator=validator,
            )

        self.assert_unpublished()

    def test_symlink_rejected_before_validator(self):
        outside = self.root / "outside"
        outside.write_text("unchanged")

        def builder(stage):
            (stage / "report.json").symlink_to(outside)

        def validator(stage):
            self.fail("Validator must not be invoked")

        with self.assertRaises(ManifestError):
            self.publish(
                builder=builder,
                validator=validator,
            )

        self.assertEqual(outside.read_text(), "unchanged")
        self.assert_unpublished()

    def test_validator_content_mutation_rejected(self):
        def validator(stage):
            (stage / "report.json").write_text("[]")

        with self.assertRaises(ManifestError):
            self.publish(validator=validator)

        self.assert_unpublished()


if __name__ == "__main__":
    unittest.main()
