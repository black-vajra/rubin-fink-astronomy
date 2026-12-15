#!/usr/bin/env python3
"""Regression tests for meteorological evidence resolution."""

import hashlib
import json
import sys
import tempfile
import unittest

from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from weather_report import resolve_source, load_satellite


class TestWeatherSourceResolution(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(
            prefix="rub-met-regression-"
        )
        self.addCleanup(self.tmp.cleanup)

        self.root = Path(self.tmp.name)
        self.results = self.root / "results"
        self.raw = self.root / "raw"

        self.results.mkdir()
        self.raw.mkdir()

        self.name = "synthetic-test.nc"
        self.legacy = self.root / self.name
        self.modern = self.raw / self.name

        self.payload = b"synthetic regression evidence"
        self.digest = hashlib.sha256(
            self.payload
        ).hexdigest()

        metadata = {
            "schema_version": 1,
            "satellite": "G19",
            "start_utc": "2026-12-15T02:00:00Z",
            "end_utc": "2026-12-15T02:10:00Z",
            "source_file": self.name,
            "source_sha256": self.digest,
        }

        self.result = self.results / (
            self.name + ".json"
        )

        self.result.write_text(
            json.dumps(metadata)
        )

        self.start = datetime(
            2026, 12, 15, 1, 0,
            tzinfo=timezone.utc
        )

        self.end = datetime(
            2026, 12, 15, 3, 0,
            tzinfo=timezone.utc
        )

    def load(self):
        return load_satellite(
            self.results, self.start, self.end
        )

    def test_legacy_resolution(self):
        self.legacy.write_bytes(self.payload)

        self.assertEqual(
            resolve_source(self.results, self.name),
            self.legacy
        )

    def test_legacy_fingerprint(self):
        self.legacy.write_bytes(self.payload)
        self.assertEqual(len(self.load()), 1)

    def test_nightly_resolution(self):
        self.modern.write_bytes(self.payload)

        self.assertEqual(
            resolve_source(self.results, self.name),
            self.modern
        )

    def test_nightly_fingerprint(self):
        self.modern.write_bytes(self.payload)
        self.assertEqual(len(self.load()), 1)

    def test_ambiguous_sources(self):
        self.legacy.write_bytes(self.payload)
        self.modern.write_bytes(self.payload)

        with self.assertRaisesRegex(
            ValueError, "Ambiguous original evidence"
        ):
            self.load()

    def test_fingerprint_mismatch(self):
        self.modern.write_bytes(b"incorrect content")

        with self.assertRaisesRegex(
            ValueError, "Source fingerprint mismatch"
        ):
            self.load()

    def test_missing_original(self):
        with self.assertRaises(FileNotFoundError):
            self.load()

    def test_path_traversal(self):
        with self.assertRaises(ValueError):
            resolve_source(
                self.results, "../test.nc"
            )

    def test_absolute_path(self):
        with self.assertRaises(ValueError):
            resolve_source(
                self.results, "/tmp/test.nc"
            )

    def test_invalid_extension(self):
        with self.assertRaises(ValueError):
            resolve_source(
                self.results, "test.txt"
            )

    def test_symbolic_link(self):
        target = self.root / "target.nc"
        target.write_bytes(self.payload)
        self.modern.symlink_to(target)

        with self.assertRaisesRegex(
            ValueError, "Invalid original evidence file"
        ):
            self.load()


if __name__ == "__main__":
    unittest.main(verbosity=2)
