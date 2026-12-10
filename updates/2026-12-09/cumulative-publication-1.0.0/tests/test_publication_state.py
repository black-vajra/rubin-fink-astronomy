import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path
from contextlib import closing

from publication_state import (
    KEY,
    PublicationStateError,
    begin_publication,
    complete_publication,
    read_publication_state,
    reconciliation_required,
)


def pointer(name="generation-001", digest="a" * 64):

    return {
        "schema_version": 1,
        "generation": name,
        "manifest_sha256": digest,
    }


class PublicationStateTests(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.path = (
            Path(temporary.name) / "operational.sqlite3"
        )

        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)

        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")

        self.db.executescript("""
            CREATE TABLE state (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE TABLE observations (
                id INTEGER PRIMARY KEY
            );
        """)

    def completed(self, selected=None):

        if selected is None:
            selected = pointer()

        pending = begin_publication(self.db)

        return complete_publication(
            self.db,
            pending["attempt_id"],
            selected,
        )

    def test_uninitialized_requires_publication(self):

        self.assertIsNone(
            read_publication_state(self.db)
        )

        self.assertTrue(
            reconciliation_required(self.db, None)
        )

    def test_pending_requires_reconciliation(self):

        begin_publication(self.db)

        self.assertTrue(
            reconciliation_required(self.db, None)
        )

    def test_completed_matches_selection(self):

        self.completed()

        self.assertFalse(
            reconciliation_required(
                self.db, pointer()
            )
        )

    def test_missing_pointer_requires_reconciliation(self):

        self.completed()

        self.assertTrue(
            reconciliation_required(self.db, None)
        )

    def test_changed_generation_requires_reconciliation(self):

        self.completed()

        self.assertTrue(
            reconciliation_required(
                self.db, pointer("generation-002")
            )
        )

    def test_changed_manifest_requires_reconciliation(self):

        self.completed()

        self.assertTrue(
            reconciliation_required(
                self.db, pointer(digest="b" * 64)
            )
        )

    def test_pending_preserves_last_success(self):

        self.completed()

        pending = begin_publication(self.db)

        self.assertEqual(
            pending["selected"],
            pointer(),
        )

        self.assertTrue(
            reconciliation_required(
                self.db, pointer()
            )
        )

    def test_stale_attempt_rejected(self):

        old = begin_publication(self.db)
        new = begin_publication(self.db)

        self.assertNotEqual(
            old["attempt_id"],
            new["attempt_id"],
        )

        with self.assertRaises(PublicationStateError):

            complete_publication(
                self.db,
                old["attempt_id"],
                pointer(),
            )

        self.assertEqual(
            read_publication_state(self.db),
            new,
        )

    def test_invalid_pointer_rejected(self):

        pending = begin_publication(self.db)

        with self.assertRaises(PublicationStateError):

            complete_publication(
                self.db,
                pending["attempt_id"],
                pointer(digest="invalid"),
            )

        self.assertEqual(
            read_publication_state(self.db)["status"],
            "pending",
        )

    def test_active_transaction_not_committed(self):

        self.db.execute(
            "INSERT INTO observations VALUES (1)"
        )

        with self.assertRaises(PublicationStateError):
            begin_publication(self.db)

        self.assertTrue(self.db.in_transaction)

        self.db.rollback()

        self.assertEqual(
            self.db.execute(
                "SELECT COUNT(*) FROM observations"
            ).fetchone()[0],
            0,
        )

    def test_unsafe_synchronous_mode_rejected(self):

        self.db.execute("PRAGMA synchronous=NORMAL")

        with self.assertRaises(PublicationStateError):
            begin_publication(self.db)

        self.assertIsNone(
            read_publication_state(self.db)
        )

    def test_corrupt_state_rejected(self):

        with self.db:

            self.db.execute(
                "INSERT INTO state VALUES (?,?)",
                (KEY, "{invalid"),
            )

        with self.assertRaises(PublicationStateError):
            read_publication_state(self.db)

    def test_unrelated_state_preserved(self):

        with self.db:

            self.db.execute(
                "INSERT INTO state VALUES (?,?)",
                ("other_application", "preserve-me"),
            )

        self.completed()

        self.assertEqual(
            self.db.execute(
                "SELECT value FROM state WHERE key=?",
                ("other_application",),
            ).fetchone()[0],
            "preserve-me",
        )

    def test_abrupt_process_exit_after_ingestion(self):

        self.completed()
        self.db.close()

        child = """
import os
import sqlite3
import sys

from publication_state import begin_publication

db = sqlite3.connect(sys.argv[1])
db.execute("PRAGMA synchronous=FULL")

begin_publication(db)

with db:
    db.execute("INSERT INTO observations VALUES (1001)")

os._exit(73)
"""

        process = subprocess.run(
            [sys.executable, "-B", "-c", child, str(self.path)],
            env=os.environ.copy(),
            check=False,
        )

        self.assertEqual(process.returncode, 73)

        with closing(sqlite3.connect(self.path)) as recovered:

            self.assertEqual(
                recovered.execute(
                    "SELECT id FROM observations"
                ).fetchall(),
                [(1001,)],
            )

            self.assertEqual(
                read_publication_state(recovered)["status"],
                "pending",
            )

            self.assertTrue(
                reconciliation_required(
                    recovered, pointer()
                )
            )



if __name__ == "__main__":
    unittest.main()
