import hashlib
import json
import tempfile
import unittest

from pathlib import Path

from datetime import datetime, timezone

from storage_policy import StorageRoot
from generation_selection import SelectionConflict

from watchlist_storage import (
    WatchlistStorageError,
    publish_retrieval,
    read_retrieval,
)


OID = "313862200773574662"


class WatchlistStorageTests(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name) / OID
        self.root.mkdir(mode=0o700)

        self.storage = StorageRoot(self.root)

    def retrieval(self, count=2):

        raw = json.dumps([
            {
                "r:diaObjectId": OID,
                "r:diaSourceId": str(i+1000),
            }
            for i in range(count)
        ]).encode()

        metadata = {
            "object_id": OID,
            "status": "success",
            "retrieved_utc": (
                datetime.now(timezone.utc).isoformat()
            ),
            "rows": count,
            "response_sha256": (
                hashlib.sha256(raw).hexdigest()
            ),
        }

        rows = json.loads(raw)

        hashes = {
            row["r:diaSourceId"]: hashlib.sha256(
                json.dumps(row, sort_keys=True).encode()
            ).hexdigest()
            for row in rows
        }

        metadata.update(
            unique_source_ids=len(hashes),
            source_hashes=hashes,
            comparison_baseline_present=False,
            added_ids=sorted(hashes),
            removed_ids=[],
            revised_ids=[],
        )

        return metadata, raw

    def publish(
        self,
        name,
        metadata,
        raw,
        expected=None,
    ):

        return publish_retrieval(
            self.storage,
            OID,
            name,
            metadata,
            raw,
            expected_current=expected,
            provenance={"test": True},
        )

    def test_uninitialized_cache(self):

        self.assertIsNone(
            read_retrieval(self.storage, OID)
        )

    def test_successful_retrieval(self):

        meta, raw = self.retrieval()

        output, pointer = self.publish(
            "retrieval-001", meta, raw
        )

        selected = read_retrieval(
            self.storage, OID
        )

        self.assertEqual(
            selected["pointer"], pointer
        )

        self.assertEqual(
            selected["metadata"], meta
        )

        self.assertEqual(selected["raw"], raw)

    def test_original_epoch_preserved(self):

        meta, raw = self.retrieval()

        meta["retrieved_utc"] = (
            "2026-01-01T12:00:00+00:00"
        )

        self.publish(
            "retrieval-001", meta, raw
        )

        self.assertEqual(
            read_retrieval(self.storage, OID)
            ["metadata"]["retrieved_utc"],
            meta["retrieved_utc"],
        )

    def test_new_retrieval_preserves_history(self):

        old, raw1 = self.retrieval(2)
        new, raw2 = self.retrieval(3)

        first, _ = self.publish(
            "retrieval-001", old, raw1
        )

        self.publish(
            "retrieval-002", new, raw2,
            expected="retrieval-001",
        )

        self.assertEqual(
            (first / "response.json").read_bytes(),
            raw1,
        )

        self.assertEqual(
            read_retrieval(self.storage, OID)["raw"],
            raw2,
        )

    def test_invalid_hash_preserves_selection(self):

        meta, raw = self.retrieval()

        self.publish(
            "retrieval-001", meta, raw
        )

        meta["response_sha256"] = "0" * 64

        with self.assertRaises(WatchlistStorageError):
            self.publish(
                "retrieval-002", meta, raw,
                expected="retrieval-001",
            )

        self.assertEqual(
            read_retrieval(self.storage, OID)
            ["pointer"]["generation"],
            "retrieval-001",
        )

        self.assertFalse(
            (self.root / "retrieval-002").exists()
        )

    def test_wrong_object_rejected(self):

        meta, raw = self.retrieval()
        meta["object_id"] = "9999"

        with self.assertRaises(WatchlistStorageError):
            self.publish(
                "retrieval-001", meta, raw
            )

    def test_wrong_row_count_rejected(self):

        meta, raw = self.retrieval()
        meta["rows"] = 999

        with self.assertRaises(WatchlistStorageError):
            self.publish(
                "retrieval-001", meta, raw
            )

    def test_failed_retrieval_rejected(self):

        meta, raw = self.retrieval()
        meta["status"] = "failed"

        with self.assertRaises(WatchlistStorageError):
            self.publish(
                "retrieval-001", meta, raw
            )

    def test_future_epoch_rejected(self):

        meta, raw = self.retrieval()
        meta["retrieved_utc"] = (
            "2099-01-01T00:00:00+00:00"
        )

        with self.assertRaises(WatchlistStorageError):
            self.publish(
                "retrieval-001", meta, raw
            )

    def test_empty_success_is_valid(self):

        meta, raw = self.retrieval(0)

        self.publish(
            "retrieval-001", meta, raw
        )

        self.assertEqual(
            read_retrieval(self.storage, OID)["rows"],
            [],
        )

    def test_source_fingerprint_mismatch_rejected(self):

        meta, raw = self.retrieval()

        meta["source_hashes"]["1000"] = "0" * 64

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_unique_source_count_mismatch_rejected(self):

        meta, raw = self.retrieval()

        meta["unique_source_ids"] = 999

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_missing_source_fingerprints_rejected(self):

        meta, raw = self.retrieval()

        del meta["source_hashes"]

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_duplicate_sources_rejected(self):

        meta, raw = self.retrieval()

        rows = json.loads(raw)
        rows.append(dict(rows[0]))

        raw = json.dumps(rows).encode()

        meta["rows"] = len(rows)
        meta["response_sha256"] = hashlib.sha256(raw).hexdigest()

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_conflicting_duplicate_sources_rejected(self):

        meta, raw = self.retrieval()

        rows = json.loads(raw)
        duplicate = dict(rows[0])
        duplicate["r:psfFlux"] = 123.0

        rows.append(duplicate)

        raw = json.dumps(rows).encode()

        meta["rows"] = len(rows)
        meta["response_sha256"] = hashlib.sha256(raw).hexdigest()

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_unsafe_source_identifiers_rejected(self):

        for value in (
            True,
            1000.0,
            " 1000",
            "1e3",
            "-1",
            0,
            2**63,
            None,
        ):

            with self.subTest(value=value):

                meta, raw = self.retrieval()

                rows = json.loads(raw)
                rows[0]["r:diaSourceId"] = value

                raw = json.dumps(rows).encode()

                meta["response_sha256"] = (
                    hashlib.sha256(raw).hexdigest()
                )

                with self.assertRaises(WatchlistStorageError):
                    self.publish("invalid", meta, raw)

    def test_overlapping_comparison_categories_rejected(self):

        meta, raw = self.retrieval()

        meta["comparison_baseline_present"] = True
        meta["revised_ids"] = ["1000"]

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_removed_source_still_present_rejected(self):

        meta, raw = self.retrieval()

        meta["comparison_baseline_present"] = True
        meta["added_ids"] = []
        meta["removed_ids"] = ["1000"]

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_unknown_added_source_rejected(self):

        meta, raw = self.retrieval()

        meta["added_ids"].append("9999")

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_invalid_initial_comparison_rejected(self):

        meta, raw = self.retrieval()

        meta["added_ids"] = []

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_duplicate_comparison_entries_rejected(self):

        meta, raw = self.retrieval()

        meta["added_ids"].append("1000")

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_noncanonical_comparison_identifier_rejected(self):

        meta, raw = self.retrieval()

        meta["added_ids"] = ["01000", "1001"]

        with self.assertRaises(WatchlistStorageError):
            self.publish("invalid", meta, raw)

    def test_selection_conflict_preserves_current(self):

        meta, raw = self.retrieval()

        self.publish(
            "retrieval-001", meta, raw
        )

        with self.assertRaises(SelectionConflict):
            self.publish(
                "retrieval-002", meta, raw,
                expected=None,
            )

        self.assertEqual(
            read_retrieval(self.storage, OID)
            ["pointer"]["generation"],
            "retrieval-001",
        )

        # Complete but unselected generations are retained.
        self.assertTrue(
            (self.root / "retrieval-002").is_dir()
        )


if __name__ == "__main__":
    unittest.main()
