"""Non-destructive enrichment database tests."""

import hashlib
import json
import sqlite3
import unittest

from pathlib import Path


DB = (
    Path.home()
    / "rubin-live/enrichment/enrichment.sqlite3"
)


class DatabaseTests(unittest.TestCase):

    def setUp(self):

        source = sqlite3.connect(
            DB.resolve().as_uri() + "?mode=ro",
            uri=True,
        )

        self.db = sqlite3.connect(":memory:")

        try:
            source.backup(self.db)
        finally:
            source.close()

        self.db.execute("PRAGMA foreign_keys=ON")

    def tearDown(self):
        self.db.close()

    def scalar(self, sql, args=()):
        return self.db.execute(sql, args).fetchone()[0]

    def count(self):
        return self.scalar(
            "SELECT COUNT(*) FROM enrichment"
        )

    def inject_conflict(self):

        row = self.db.execute(
            """SELECT
                dia_source_id,
                processed_mjd_tai,
                canonical_payload_sha256,
                field_name,
                payload,
                file_sha256,
                record_index,
                compatibility_policy,
                validated_utc
            FROM enrichment
            WHERE field_name='ssSource'
            LIMIT 1"""
        ).fetchone()

        payload = json.loads(row[4])
        payload["designation"] = "SYNTHETIC_TEST_CONFLICT"

        text = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        )

        digest = hashlib.sha256(
            text.encode()
        ).hexdigest()

        self.db.execute(
            """INSERT INTO enrichment (
                dia_source_id,
                processed_mjd_tai,
                canonical_payload_sha256,
                field_name,
                payload,
                payload_sha256,
                file_sha256,
                record_index,
                compatibility_policy,
                validated_utc
            ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (*row[:4], text, digest, *row[5:]),
        )

    def test_baseline(self):
        self.assertEqual(self.count(), 265)

    def test_integrity(self):
        self.assertEqual(
            self.scalar("PRAGMA integrity_check"),
            "ok",
        )

    def test_conflict_detection(self):

        self.inject_conflict()

        self.assertEqual(
            self.scalar(
                "SELECT COUNT(*) FROM enrichment_conflicts"
            ),
            1,
        )

    def test_conflict_isolation(self):

        self.inject_conflict()

        self.assertEqual(
            self.scalar(
                "SELECT COUNT(*) FROM unambiguous_enrichment"
            ),
            264,
        )

    def test_rollback(self):

        self.db.execute("BEGIN")
        self.inject_conflict()

        self.assertEqual(self.count(), 266)

        self.db.rollback()

        self.assertEqual(self.count(), 265)

        self.assertEqual(
            self.scalar(
                "SELECT COUNT(*) FROM enrichment_conflicts"
            ),
            0,
        )

    def test_foreign_key_enforcement(self):

        with self.assertRaises(sqlite3.IntegrityError):

            self.db.execute(
                """UPDATE enrichment
                   SET file_sha256='invalid-file-hash'
                   WHERE id=(
                       SELECT MIN(id) FROM enrichment
                   )"""
            )

    def test_invalid_json_rejected(self):

        with self.assertRaises(sqlite3.IntegrityError):

            self.db.execute(
                """UPDATE enrichment
                   SET payload='invalid JSON'
                   WHERE id=(
                       SELECT MIN(id) FROM enrichment
                   )"""
            )

    def test_unsupported_field_rejected(self):

        with self.assertRaises(sqlite3.IntegrityError):

            self.db.execute(
                """UPDATE enrichment
                   SET field_name='unsupported'
                   WHERE id=(
                       SELECT MIN(id) FROM enrichment
                   )"""
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
