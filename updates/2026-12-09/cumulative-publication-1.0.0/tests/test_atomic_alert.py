"""Atomic Rubin alert publication regression."""

import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from fastavro import writer, reader

from atomic_alert import (
    AlertPersistenceError,
    persist_alert,
)


SCHEMA = {
    "type": "record",
    "name": "SyntheticRubinAlert",
    "fields": [
        {
            "name": "diaSourceId",
            "type": "long",
        },
        {
            "name": "flux",
            "type": "double",
        },
    ],
}

ALERT = {
    "diaSourceId": 313862200773574662,
    "flux": 12000.0,
}


class AtomicAlertTests(unittest.TestCase):

    def setUp(self):

        self.workspace = tempfile.TemporaryDirectory()

        self.addCleanup(self.workspace.cleanup)

        self.root = Path(self.workspace.name)

        self.root.chmod(0o700)

    def publish(self, alert=None):

        return persist_alert(
            self.root,
            ALERT if alert is None else alert,
            SCHEMA,
        )

    def test_new_alert(self):

        result = self.publish()

        self.assertEqual(
            result["status"], "published"
        )

        path = Path(result["path"])

        with path.open("rb") as stream:

            self.assertEqual(
                list(reader(stream)), [ALERT]
            )

        self.assertEqual(
            path.stat().st_mode & 0o777,
            0o600,
        )

        self.assertEqual(
            len(list(self.root.iterdir())), 1
        )

    def test_duplicate_preserves_original(self):

        first = self.publish()

        path = Path(first["path"])

        original = path.read_bytes()
        previous = path.stat()

        replay = self.publish()

        self.assertEqual(
            replay["status"], "duplicate"
        )

        self.assertEqual(
            path.read_bytes(), original
        )

        self.assertEqual(
            path.stat().st_mtime_ns,
            previous.st_mtime_ns,
        )

        self.assertEqual(
            len(list(self.root.iterdir())), 1
        )

    def test_upstream_random_container_replay(self):

        path = self.root / (
            str(ALERT["diaSourceId"]) + ".avro"
        )

        with path.open("wb") as stream:

            writer(stream, SCHEMA, [ALERT])

        original = path.read_bytes()

        result = self.publish()

        self.assertEqual(
            result["status"], "duplicate"
        )

        self.assertEqual(
            path.read_bytes(), original
        )

    def test_revision_preserves_both_versions(self):

        original = self.publish()

        first = Path(original["path"])
        content = first.read_bytes()

        revised = dict(ALERT, flux=15000.0)

        second = self.publish(revised)

        self.assertEqual(
            second["status"], "revision"
        )

        self.assertNotEqual(
            first, Path(second["path"])
        )

        self.assertEqual(
            first.read_bytes(), content
        )

        self.assertEqual(
            self.publish(revised)["status"],
            "duplicate",
        )

        self.assertEqual(
            len(list(self.root.glob("*.avro"))), 2
        )

    def test_invalid_identifier(self):

        with self.assertRaises(ValueError):

            self.publish(
                dict(ALERT, diaSourceId=1.5)
            )

        self.assertEqual(
            list(self.root.iterdir()), []
        )

    def test_serialization_failure(self):

        with patch(
            "atomic_alert.writer",
            side_effect=OSError(
                "Injected serialization failure"
            ),
        ):

            with self.assertRaises(OSError):

                self.publish()

        self.assertEqual(
            list(self.root.iterdir()), []
        )

    def test_file_sync_failure(self):

        with patch(
            "atomic_alert.os.fsync",
            side_effect=OSError(
                "Injected file synchronization failure"
            ),
        ):

            with self.assertRaises(OSError):

                self.publish()

        self.assertEqual(
            list(self.root.iterdir()), []
        )

    def test_publication_failure(self):

        with patch(
            "atomic_alert._rename_noreplace",
            side_effect=OSError(
                "Injected publication failure"
            ),
        ):

            with self.assertRaises(OSError):

                self.publish()

        self.assertEqual(
            list(self.root.iterdir()), []
        )

    def test_uncertain_directory_sync(self):

        original = os.fsync

        calls = []

        def injected(fd):

            calls.append(fd)

            if len(calls) == 2:

                raise OSError(
                    "Injected directory sync failure"
                )

            return original(fd)

        with patch(
            "atomic_alert.os.fsync",
            side_effect=injected,
        ):

            with self.assertRaises(OSError):

                self.publish()

        self.assertEqual(
            len(list(self.root.glob("*.avro"))), 1
        )

        self.assertEqual(
            self.publish()["status"], "duplicate"
        )

    def test_corrupted_existing_alert(self):

        path = self.root / (
            str(ALERT["diaSourceId"]) + ".avro"
        )

        path.write_bytes(b"invalid-avro")

        with self.assertRaises(Exception):

            self.publish()

        self.assertEqual(
            path.read_bytes(), b"invalid-avro"
        )

    def test_symlink_destination(self):

        path = self.root / (
            str(ALERT["diaSourceId"]) + ".avro"
        )

        target = self.root / "sentinel"

        target.write_bytes(b"preserve")

        path.symlink_to(target)

        with self.assertRaises(OSError):

            self.publish()

        self.assertEqual(
            target.read_bytes(), b"preserve"
        )

    def test_incorrect_directory_permissions(self):

        self.root.chmod(0o755)

        with self.assertRaises(AlertPersistenceError):

            self.publish()


if __name__ == "__main__":
    unittest.main()
