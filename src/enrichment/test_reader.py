"""Tests for read-time enrichment safeguards."""

import json
import unittest

from enriched_reader import (
    resolve_enrichment,
    fingerprint,
    POLICY_VERSION,
)


class ReaderTests(unittest.TestCase):

    def setUp(self):
        self.processed = 61352.175
        self.original_hash = fingerprint("original")

    def row(
        self,
        value=None,
        processed=None,
        canonical_hash=None,
        payload_hash=None,
        policy=POLICY_VERSION,
    ):

        if value is None:
            value = {"designation": "TEST"}

        payload = json.dumps(value, sort_keys=True)

        return (
            "ssSource",
            payload,
            payload_hash or fingerprint(payload),
            self.processed if processed is None else processed,
            canonical_hash or self.original_hash,
            policy,
        )

    def resolve(self, rows):
        return resolve_enrichment(
            self.processed,
            self.original_hash,
            rows,
        )

    def test_valid_enrichment(self):
        accepted, rejected = self.resolve([self.row()])
        self.assertIn("ssSource", accepted)
        self.assertFalse(rejected)

    def test_stale_timestamp(self):
        accepted, rejected = self.resolve([
            self.row(processed=61351.0)
        ])
        self.assertFalse(accepted)
        self.assertEqual(
            rejected[0]["reason"],
            "stale_canonical_version",
        )

    def test_stale_fingerprint(self):
        accepted, rejected = self.resolve([
            self.row(canonical_hash="changed")
        ])
        self.assertFalse(accepted)

    def test_payload_corruption(self):
        accepted, rejected = self.resolve([
            self.row(payload_hash="invalid")
        ])
        self.assertFalse(accepted)
        self.assertEqual(
            rejected[0]["reason"],
            "payload_integrity_failure",
        )

    def test_conflicting_enrichment(self):
        accepted, rejected = self.resolve([
            self.row({"designation": "A"}),
            self.row({"designation": "B"}),
        ])
        self.assertFalse(accepted)
        self.assertEqual(
            rejected[0]["reason"],
            "conflicting_enrichment",
        )

    def test_identical_duplicate_evidence(self):
        row = self.row()
        accepted, rejected = self.resolve([row, row])
        self.assertIn("ssSource", accepted)
        self.assertFalse(rejected)

    def test_valid_and_stale(self):
        accepted, rejected = self.resolve([
            self.row(),
            self.row(processed=61351.0),
        ])
        self.assertIn("ssSource", accepted)
        self.assertEqual(len(rejected), 1)

    def test_unsupported_policy(self):
        accepted, rejected = self.resolve([
            self.row(policy="unverified-policy")
        ])
        self.assertFalse(accepted)

    def test_corruption_blocks_field(self):
        accepted, rejected = self.resolve([
            self.row(),
            self.row(payload_hash="invalid"),
        ])
        self.assertFalse(accepted)

    def test_no_enrichment(self):
        accepted, rejected = self.resolve([])
        self.assertFalse(accepted)
        self.assertFalse(rejected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
