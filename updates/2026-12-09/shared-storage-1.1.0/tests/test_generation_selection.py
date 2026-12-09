import json
import tempfile
import threading
import unittest

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from generation_manifest import (
    ManifestError,
    publish_verified_generation,
)
from generation_selection import (
    POINTER,
    SelectionConflict,
    read_latest,
    recovery_inventory,
    select_generation,
)
from storage_policy import StorageRoot


class SelectionTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.storage = StorageRoot(self.root)
        self.required = ["report.json"]

    def publish(self, name):
        def builder(stage):
            (stage / "report.json").write_text(
                json.dumps({"generation": name})
            )

        def validator(stage):
            json.loads((stage / "report.json").read_text())

        return publish_verified_generation(
            self.storage,
            name,
            builder,
            required_files=self.required,
            provenance={"application": "selection-test"},
            validator=validator,
        )

    def select(self, name, expected=None):
        return select_generation(
            self.storage,
            name,
            required_files=self.required,
            expected_current=expected,
        )

    def latest(self):
        return read_latest(
            self.storage,
            required_files=self.required,
        )

    def test_initial_pointer_absent(self):
        self.assertIsNone(self.latest())

    def test_select_verified_generation(self):
        self.publish("first")
        pointer = self.select("first")

        self.assertEqual(self.latest(), pointer)
        self.assertEqual(pointer["generation"], "first")
        self.assertEqual(len(pointer["manifest_sha256"]), 64)

    def test_advance_preserves_previous_generation(self):
        first = self.publish("first")
        self.publish("second")

        pinned = self.select("first")
        self.select("second", expected="first")

        self.assertEqual(
            self.latest()["generation"], "second"
        )

        self.assertEqual(pinned["generation"], "first")
        self.assertTrue((first / "report.json").exists())

    def test_stale_selection_rejected(self):
        self.publish("first")
        self.publish("second")
        self.select("first")

        before = (self.root / POINTER).read_bytes()

        with self.assertRaises(SelectionConflict):
            self.select("second")

        self.assertEqual(
            (self.root / POINTER).read_bytes(), before
        )

    def test_missing_generation_rejected(self):
        self.publish("first")
        self.select("first")

        with self.assertRaises(FileNotFoundError):
            self.select("missing", expected="first")

        self.assertEqual(self.latest()["generation"], "first")

    def test_corrupt_generation_rejected(self):
        self.publish("first")
        second = self.publish("second")
        self.select("first")

        (second / "report.json").write_text("{}")

        with self.assertRaises(ManifestError):
            self.select("second", expected="first")

        self.assertEqual(self.latest()["generation"], "first")

    def test_invalid_generation_name_rejected(self):
        for name in ("../escape", "/absolute", ".hidden", POINTER):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.select(name)

        self.assertIsNone(self.latest())

    def test_selected_manifest_change_detected(self):
        output = self.publish("first")
        self.select("first")

        path = output / "MANIFEST.json"
        manifest = json.loads(path.read_text())
        manifest["provenance"]["application"] = "changed"
        path.write_text(json.dumps(manifest))

        with self.assertRaises(ManifestError):
            self.latest()

    def test_invalid_pointer_rejected(self):
        self.publish("first")
        self.storage.publish_text(POINTER, "{}")

        with self.assertRaises(ManifestError):
            self.latest()

        with self.assertRaises(ManifestError):
            self.select("first")

    def test_recovery_inventory_is_non_destructive(self):
        stage = self.root / (".generation-" + "a" * 32)
        stage.mkdir()

        temporary = self.root / (".publish-" + "b" * 32 + ".tmp")
        temporary.write_text("partial")

        self.publish("first")

        inventory = recovery_inventory(self.storage)

        self.assertEqual(
            {item["name"] for item in inventory},
            {stage.name, temporary.name},
        )

        self.assertTrue(stage.exists())
        self.assertEqual(temporary.read_text(), "partial")
        self.assertIsNone(self.latest())

    def test_concurrent_selection_conflict(self):
        for name in ("first", "second", "third"):
            self.publish(name)

        self.select("first")
        barrier = threading.Barrier(2, timeout=10)

        def compete(name):
            barrier.wait()

            try:
                self.select(name, expected="first")
                return name
            except SelectionConflict:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            a = executor.submit(compete, "second")
            b = executor.submit(compete, "third")
            results = [a.result(timeout=15), b.result(timeout=15)]

        self.assertEqual(results.count("conflict"), 1)

        winner = next(
            result for result in results if result != "conflict"
        )

        self.assertEqual(self.latest()["generation"], winner)

    def test_parent_sync_failure_preserves_pointer(self):
        self.publish("first")
        self.publish("second")
        self.select("first")

        before = (self.root / POINTER).read_bytes()

        with patch(
            "generation_selection.os.fsync",
            side_effect=OSError("Injected sync failure"),
        ):
            with self.assertRaises(OSError):
                self.select("second", expected="first")

        self.assertEqual(
            (self.root / POINTER).read_bytes(), before
        )


if __name__ == "__main__":
    unittest.main()
