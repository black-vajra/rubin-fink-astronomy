import hashlib
import sqlite3
import tempfile
import unittest

from pathlib import Path

from analytical_workspace import (
    analytical_workspace,
    open_analytical_database,
)

from sqlite_snapshot import SnapshotError


class WorkspaceTests(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.scratch = self.root / "scratch"
        self.scratch.mkdir(mode=0o700)

        self.source = sqlite3.connect(
            self.root / "operational.sqlite3"
        )

        self.addCleanup(self.source.close)

        self.source.execute("PRAGMA journal_mode=WAL")
        self.source.execute("PRAGMA wal_autocheckpoint=0")

        self.source.execute("""
            CREATE TABLE measurements (
                id INTEGER PRIMARY KEY,
                magnitude REAL
            )
        """)

        self.source.execute(
            "INSERT INTO measurements VALUES (1, 19.25)"
        )

        self.source.commit()

    def workspace(self):
        return analytical_workspace(
            self.source,
            self.scratch,
        )

    def test_snapshot_consistency(self):

        with self.workspace() as workspace:

            self.source.execute(
                "INSERT INTO measurements VALUES (2, 19.50)"
            )

            self.source.commit()

            with open_analytical_database(workspace) as db:

                self.assertEqual(
                    db.execute(
                        "SELECT COUNT(*) FROM measurements"
                    ).fetchone()[0],
                    1,
                )

                self.assertEqual(
                    db.execute(
                        "SELECT magnitude FROM measurements"
                    ).fetchone()["magnitude"],
                    19.25,
                )

        self.assertEqual(
            self.source.execute(
                "SELECT COUNT(*) FROM measurements"
            ).fetchone()[0],
            2,
        )

    def test_snapshot_is_read_only(self):

        with self.workspace() as workspace:
            with open_analytical_database(workspace) as db:

                self.assertEqual(
                    db.execute(
                        "PRAGMA query_only"
                    ).fetchone()[0],
                    1,
                )

                with self.assertRaises(sqlite3.OperationalError):
                    db.execute(
                        "DELETE FROM measurements"
                    )

    def test_workspace_cleanup(self):

        with self.workspace() as workspace:
            path = workspace.directory
            self.assertTrue(path.is_dir())

        self.assertFalse(path.exists())
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_cleanup_after_analysis_failure(self):

        with self.assertRaisesRegex(
            RuntimeError, "Injected analysis failure"
        ):
            with self.workspace():
                raise RuntimeError("Injected analysis failure")

        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_cleanup_after_snapshot_failure(self):

        self.source.execute(
            "INSERT INTO measurements VALUES (2, 20.0)"
        )

        with self.assertRaises(SnapshotError):
            with self.workspace():
                self.fail("Invalid workspace accepted")

        self.assertTrue(self.source.in_transaction)
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_provenance(self):

        with self.workspace() as workspace:

            provenance = workspace.provenance

            with workspace.snapshot.open("rb") as stream:
                digest = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()

            self.assertEqual(
                provenance["snapshot_sha256"],
                digest,
            )

            self.assertEqual(
                provenance["snapshot_bytes"],
                workspace.snapshot.stat().st_size,
            )

            self.assertFalse(
                provenance["snapshot_retained"]
            )

    def test_private_permissions(self):

        with self.workspace() as workspace:

            self.assertEqual(
                workspace.directory.stat().st_mode & 0o777,
                0o700,
            )

            self.assertEqual(
                workspace.snapshot.stat().st_mode & 0o777,
                0o600,
            )

    def test_insecure_scratch_rejected(self):

        self.scratch.chmod(0o770)

        with self.assertRaises(PermissionError):
            with self.workspace():
                self.fail("Insecure workspace accepted")

    def test_symlink_scratch_rejected(self):

        alias = self.root / "alias"
        alias.symlink_to(self.scratch, target_is_directory=True)

        with self.assertRaises(ValueError):
            with analytical_workspace(self.source, alias):
                self.fail("Aliased scratch root accepted")

    def test_source_connection_remains_open(self):

        with self.workspace():
            pass

        self.assertEqual(
            self.source.execute(
                "SELECT COUNT(*) FROM measurements"
            ).fetchone()[0],
            1,
        )


if __name__ == "__main__":
    unittest.main()
