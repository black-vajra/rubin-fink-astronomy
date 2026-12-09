import errno
import json
import os
import sqlite3
import tempfile
import unittest

from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from atomic_publication import publish_text
from generation_manifest import (
    ManifestError,
    publish_verified_generation,
    verify_generation,
)
from generation_selection import (
    read_latest,
    recovery_inventory,
    select_generation,
)
from storage_policy import StorageRoot


class AuditTests(unittest.TestCase):

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)

        self.root = Path(workspace.name)
        self.storage = StorageRoot(self.root)
        self.required = ["report.json"]

    def publish(self):
        return publish_verified_generation(
            self.storage,
            "run",
            lambda stage: (
                stage / "report.json"
            ).write_text("{}"),
            required_files=self.required,
            provenance={"application": "audit-test"},
            validator=lambda stage: json.loads(
                (stage / "report.json").read_text()
            ),
        )

    def select(self):
        return select_generation(
            self.storage,
            "run",
            required_files=self.required,
            expected_current=None,
        )

    def assert_fdopen_failure_closed(self, action, mode):
        original = os.fdopen
        captured = []

        def injected(fd, actual_mode, *args, **kwargs):
            if actual_mode == mode:
                captured.append(fd)
                raise OSError("Injected fdopen failure")

            return original(
                fd, actual_mode, *args, **kwargs
            )

        with patch("os.fdopen", side_effect=injected):
            with self.assertRaises((OSError, ManifestError)):
                action()

        self.assertTrue(captured)

        for fd in captured:
            with self.assertRaises(OSError) as caught:
                os.fstat(fd)

            self.assertEqual(
                caught.exception.errno, errno.EBADF
            )

    def test_file_writer_descriptor_closed(self):
        output = self.root / "output.txt"
        output.write_text("previous")

        self.assert_fdopen_failure_closed(
            lambda: publish_text(output, "replacement"),
            "wb",
        )

        self.assertEqual(output.read_text(), "previous")
        self.assertEqual(
            list(self.root.glob(".publish-*")), []
        )

    def test_manifest_reader_descriptor_closed(self):
        output = self.publish()

        self.assert_fdopen_failure_closed(
            lambda: verify_generation(
                output, required_files=self.required
            ),
            "rb",
        )

    def test_manifest_writer_descriptor_closed(self):
        self.assert_fdopen_failure_closed(
            self.publish, "wb"
        )

        self.assertFalse((self.root / "run").exists())
        self.assertEqual(
            list(self.root.glob(".generation-*")), []
        )

    def test_pointer_reader_descriptor_closed(self):
        self.publish()
        self.select()

        self.assert_fdopen_failure_closed(
            lambda: read_latest(
                self.storage,
                required_files=self.required,
            ),
            "rb",
        )

    def test_recovery_exact_names(self):
        names = [
            ".generation-" + "a" * 32,
            ".publish-" + "b" * 32 + ".tmp",
            ".generation-abc",
            ".publish-abc.tmp",
        ]

        for name in names:
            (self.root / name).touch()

        inventory = recovery_inventory(self.storage)

        self.assertEqual(
            {item["name"] for item in inventory},
            set(names[:2]),
        )

        self.assertTrue(
            all((self.root / name).exists() for name in names)
        )

    def test_duplicate_pointer_key_rejected(self):
        self.publish()
        self.select()

        pointer = self.root / "LATEST.json"
        original = pointer.read_text()

        pointer.write_text(
            '{"schema_version": 1,' + original.lstrip()[1:]
        )

        with self.assertRaises(ManifestError):
            read_latest(
                self.storage,
                required_files=self.required,
            )

    def test_sqlite_wal_snapshot_generation(self):
        source_path = self.root / "operational.sqlite3"

        required = [
            "measurements.sqlite3",
            "report.json",
        ]

        expected = [(1, 1001, 19.25)]

        with closing(sqlite3.connect(source_path)) as source:

            self.assertEqual(
                source.execute(
                    "PRAGMA journal_mode=WAL"
                ).fetchone()[0],
                "wal",
            )

            source.execute("PRAGMA wal_autocheckpoint=0")
            source.execute("PRAGMA foreign_keys=ON")

            source.executescript("""
                CREATE TABLE objects (
                    object_id INTEGER PRIMARY KEY
                );

                CREATE TABLE measurements (
                    measurement_id INTEGER PRIMARY KEY,
                    object_id INTEGER NOT NULL
                        REFERENCES objects(object_id),
                    magnitude REAL NOT NULL
                );

                INSERT INTO objects VALUES (1001);
                INSERT INTO measurements
                    VALUES (1, 1001, 19.25);
            """)

            source.commit()

            wal = Path(str(source_path) + "-wal")
            self.assertGreater(wal.stat().st_size, 32)

            def builder(stage):
                snapshot = stage / "measurements.sqlite3"

                with closing(
                    sqlite3.connect(snapshot)
                ) as target:

                    source.backup(target)
                    target.commit()

                    self.assertEqual(
                        target.execute(
                            "PRAGMA journal_mode=DELETE"
                        ).fetchone()[0],
                        "delete",
                    )

                (stage / "report.json").write_text(
                    json.dumps({"measurements": 1})
                )

            def validator(stage):
                snapshot = stage / "measurements.sqlite3"

                with snapshot.open("rb") as stream:
                    header = stream.read(100)

                self.assertTrue(
                    header.startswith(b"SQLite format 3\x00")
                )

                self.assertEqual(
                    header[18:20], b"\x01\x01"
                )

                for suffix in ("-wal", "-shm", "-journal"):
                    self.assertFalse(
                        Path(str(snapshot) + suffix).exists()
                    )

                uri = snapshot.as_uri() + "?mode=ro&immutable=1"

                with closing(
                    sqlite3.connect(uri, uri=True)
                ) as db:

                    self.assertEqual(
                        db.execute(
                            "PRAGMA quick_check"
                        ).fetchall(),
                        [("ok",)],
                    )

                    self.assertEqual(
                        db.execute(
                            "PRAGMA foreign_key_check"
                        ).fetchall(),
                        [],
                    )

                    self.assertEqual(
                        db.execute(
                            "SELECT * FROM measurements "
                            "ORDER BY measurement_id"
                        ).fetchall(),
                        expected,
                    )

                self.assertEqual(
                    json.loads(
                        (stage / "report.json").read_text()
                    ),
                    {"measurements": 1},
                )

            output = publish_verified_generation(
                self.storage,
                "snapshot",
                builder,
                required_files=required,
                provenance={
                    "application": "sqlite-regression",
                    "sqlite_version": sqlite3.sqlite_version,
                },
                validator=validator,
            )

            manifest = verify_generation(
                output, required_files=required
            )

            pointer = select_generation(
                self.storage,
                "snapshot",
                required_files=required,
                expected_current=None,
            )

            source.execute(
                "INSERT INTO measurements "
                "VALUES (2, 1001, 19.50)"
            )
            source.commit()

            self.assertEqual(
                source.execute(
                    "SELECT COUNT(*) FROM measurements"
                ).fetchone()[0],
                2,
            )

            validator(output)

            self.assertEqual(
                verify_generation(
                    output, required_files=required
                ),
                manifest,
            )

            self.assertEqual(
                read_latest(
                    self.storage,
                    required_files=required,
                ),
                pointer,
            )


if __name__ == "__main__":
    unittest.main()
