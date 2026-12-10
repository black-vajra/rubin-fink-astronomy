import copy
import hashlib
import json
import unittest

from datetime import datetime, timezone

from watchlist_storage import WatchlistStorageError
from watchlist_comparison import verify_comparison


OID = "313862200773574662"

POINTER = {
    "schema_version": 1,
    "generation": "retrieval-baseline",
    "manifest_sha256": "a" * 64,
}


def retrieval(values, previous=None):

    rows = [
        {
            "r:diaObjectId": OID,
            "r:diaSourceId": sid,
            "r:psfFlux": flux,
        }
        for sid, flux in values.items()
    ]

    raw = json.dumps(rows).encode()

    hashes = {
        row["r:diaSourceId"]: hashlib.sha256(
            json.dumps(row, sort_keys=True).encode()
        ).hexdigest()
        for row in rows
    }

    old = (
        previous["metadata"]["source_hashes"]
        if previous is not None else {}
    )

    metadata = {
        "object_id": OID,
        "status": "success",
        "retrieved_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "rows": len(rows),
        "unique_source_ids": len(hashes),
        "source_hashes": hashes,
        "response_sha256": hashlib.sha256(raw).hexdigest(),
        "comparison_baseline_present": previous is not None,
        "added_ids": sorted(hashes.keys() - old.keys()),
        "removed_ids": sorted(old.keys() - hashes.keys()),
        "revised_ids": sorted(
            sid for sid in hashes.keys() & old.keys()
            if hashes[sid] != old[sid]
        ),
    }

    return {
        "metadata": metadata,
        "raw": raw,
        "pointer": dict(POINTER),
    }


class ComparisonTests(unittest.TestCase):

    def setUp(self):

        self.previous = retrieval({
            "1001": 10.0,
            "1002": 20.0,
            "1003": 30.0,
        })

        self.current = retrieval({
            "1001": 11.0,
            "1003": 30.0,
            "1004": 40.0,
        }, self.previous)

    def verify(self, current=None, previous=None):

        if current is None:
            current = self.current

        return verify_comparison(
            OID,
            current["metadata"],
            current["raw"],
            previous,
        )

    def test_initial_retrieval(self):

        result = self.verify(
            self.previous,
            None,
        )

        self.assertIsNone(result["baseline"])
        self.assertEqual(result["added_sources"], 3)
        self.assertEqual(result["previous_unique_sources"], 0)

    def test_all_change_categories(self):

        result = self.verify(
            previous=self.previous
        )

        self.assertEqual(result["baseline"], POINTER)
        self.assertEqual(result["added_sources"], 1)
        self.assertEqual(result["removed_sources"], 1)
        self.assertEqual(result["revised_sources"], 1)
        self.assertEqual(result["unchanged_sources"], 1)

    def test_unchanged_retrieval(self):

        current = retrieval({
            "1001": 10.0,
            "1002": 20.0,
            "1003": 30.0,
        }, self.previous)

        result = self.verify(
            current, self.previous
        )

        self.assertEqual(result["unchanged_sources"], 3)
        self.assertEqual(result["added_sources"], 0)
        self.assertEqual(result["removed_sources"], 0)
        self.assertEqual(result["revised_sources"], 0)

    def test_missing_addition_rejected(self):

        self.current["metadata"]["added_ids"] = []

        with self.assertRaises(WatchlistStorageError):
            self.verify(previous=self.previous)

    def test_missing_removal_rejected(self):

        self.current["metadata"]["removed_ids"] = []

        with self.assertRaises(WatchlistStorageError):
            self.verify(previous=self.previous)

    def test_missing_revision_rejected(self):

        self.current["metadata"]["revised_ids"] = []

        with self.assertRaises(WatchlistStorageError):
            self.verify(previous=self.previous)

    def test_false_revision_rejected(self):

        self.current["metadata"]["revised_ids"].append(
            "1003"
        )

        with self.assertRaises(WatchlistStorageError):
            self.verify(previous=self.previous)

    def test_missing_baseline_rejected(self):

        with self.assertRaises(WatchlistStorageError):
            self.verify()

    def test_corrupted_baseline_rejected(self):

        previous = copy.deepcopy(self.previous)

        previous["metadata"]["source_hashes"]["1001"] = (
            "0" * 64
        )

        with self.assertRaises(WatchlistStorageError):
            self.verify(previous=previous)

    def test_successful_empty_response(self):

        current = retrieval({}, self.previous)

        result = self.verify(
            current, self.previous
        )

        self.assertEqual(result["removed_sources"], 3)
        self.assertEqual(result["current_unique_sources"], 0)

    def test_large_exact_identifier(self):

        current = retrieval({
            "9223372036854775807": 1.0,
        })

        result = self.verify(current, None)

        self.assertEqual(result["added_sources"], 1)


if __name__ == "__main__":
    unittest.main()
