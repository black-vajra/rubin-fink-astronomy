"""Offline acknowledgement ordering and failure regression."""

import io
import json
import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastavro import schemaless_writer, reader

from durable_fink import (
    AcknowledgementError,
    DurableAlertConsumer,
    durable_configuration,
)

SCHEMA = {
    "type": "record",
    "name": "SyntheticKafkaRubinAlert",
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

CONFIG = {
    "bootstrap.servers": "unused.invalid:9092",
    "group.id": "offline-test",
}


class Message:

    def topic(self):
        return "synthetic-rubin"

    def partition(self):
        return 2

    def offset(self):
        return 41

    def error(self):
        return None

    def key(self):
        return json.dumps(SCHEMA).encode()

    def value(self):

        stream = io.BytesIO()

        schemaless_writer(stream, SCHEMA, ALERT)

        return stream.getvalue()


class FakeKafka:

    def __init__(self, config, root):

        self.config = config
        self.root = root
        self.messages = [Message()]
        self.commits = []
        self.closed = False
        self.commit_failure = None
        self.partition_error = None
        self.offset_delta = 0
        self.empty_response = False

    def subscribe(self, topics):
        self.topics = topics

    def poll(self, timeout):

        return (
            self.messages.pop(0)
            if self.messages else None
        )

    def commit(self, *, message, asynchronous):

        assert asynchronous is False

        # The real persisted artifact must already exist
        # and be independently readable at commit time.
        files = list(self.root.glob("*.avro"))

        assert len(files) == 1

        with files[0].open("rb") as stream:
            assert list(reader(stream)) == [ALERT]

        self.commits.append(message)

        if self.commit_failure is not None:
            raise self.commit_failure

        if self.empty_response:
            return []

        return [
            SimpleNamespace(
                topic=message.topic(),
                partition=message.partition(),
                offset=(
                    message.offset() + 1
                    + self.offset_delta
                ),
                error=self.partition_error,
            )
        ]

    def close(self):
        self.closed = True


class DurableFinkTests(unittest.TestCase):

    def setUp(self):

        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)

        self.root = Path(self.workspace.name)

        self.consumer = DurableAlertConsumer(
            ["synthetic-rubin"],
            CONFIG,
            consumer_factory=lambda config:
                FakeKafka(config, self.root),
        )

        self.kafka = self.consumer._consumer

        self.addCleanup(self.consumer.close)

    def poll(self):

        return self.consumer.poll_and_persist(
            self.root,
            timeout=1,
        )

    def test_automatic_offsets_disabled(self):

        self.assertIs(
            self.kafka.config["enable.auto.commit"],
            False,
        )

        self.assertIs(
            self.kafka.config["enable.auto.offset.store"],
            False,
        )

    def test_upstream_connection_config_preserved(self):

        config = durable_configuration(CONFIG)

        self.assertEqual(
            config["bootstrap.servers"],
            CONFIG["bootstrap.servers"],
        )

        self.assertEqual(
            config["group.id"],
            CONFIG["group.id"],
        )

    def test_durable_storage_precedes_commit(self):

        result = self.poll()

        self.assertEqual(
            result["status"], "published"
        )

        self.assertEqual(
            result["acknowledged_offset"], 42
        )

        self.assertEqual(
            len(self.kafka.commits), 1
        )

    def test_timeout_does_not_commit(self):

        self.kafka.messages.clear()

        self.assertIsNone(self.poll())

        self.assertEqual(self.kafka.commits, [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_decode_failure_does_not_commit(self):

        with patch.object(
            self.consumer,
            "process_message",
            side_effect=ValueError("Invalid alert"),
        ):

            with self.assertRaises(ValueError):
                self.poll()

        self.assertEqual(self.kafka.commits, [])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_storage_failure_does_not_commit(self):

        with patch(
            "durable_fink.persist_alert",
            side_effect=OSError("Storage failure"),
        ):

            with self.assertRaises(OSError):
                self.poll()

        self.assertEqual(self.kafka.commits, [])

    def test_uncertain_directory_sync_does_not_commit(self):

        import os

        original = os.fsync
        calls = []

        def injected(fd):

            calls.append(fd)

            if len(calls) == 2:
                raise OSError("Directory sync failure")

            return original(fd)

        with patch(
            "atomic_alert.os.fsync",
            side_effect=injected,
        ):

            with self.assertRaises(OSError):
                self.poll()

        self.assertEqual(self.kafka.commits, [])

        self.assertEqual(
            len(list(self.root.glob("*.avro"))), 1
        )

        self.kafka.messages.append(Message())

        result = self.poll()

        self.assertEqual(result["status"], "duplicate")
        self.assertEqual(len(self.kafka.commits), 1)

    def test_commit_failure_preserves_alert(self):

        self.kafka.commit_failure = OSError(
            "Injected commit failure"
        )

        with self.assertRaises(OSError):
            self.poll()

        files = list(self.root.glob("*.avro"))

        self.assertEqual(len(files), 1)

        original = files[0].read_bytes()

        self.kafka.commit_failure = None
        self.kafka.messages.append(Message())

        result = self.poll()

        self.assertEqual(result["status"], "duplicate")
        self.assertEqual(files[0].read_bytes(), original)
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_partition_commit_error_rejected(self):

        self.kafka.partition_error = "Injected error"

        with self.assertRaises(AcknowledgementError):
            self.poll()

    def test_wrong_acknowledged_offset_rejected(self):

        self.kafka.offset_delta = 1

        with self.assertRaises(AcknowledgementError):
            self.poll()

    def test_empty_commit_response_rejected(self):

        self.kafka.empty_response = True

        with self.assertRaises(AcknowledgementError):
            self.poll()

    def test_identical_replay_preserves_file(self):

        first = self.poll()

        path = Path(first["path"])
        original = path.read_bytes()

        self.kafka.messages.append(Message())

        replay = self.poll()

        self.assertEqual(replay["status"], "duplicate")
        self.assertEqual(first["path"], replay["path"])
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(len(self.kafka.commits), 2)

    def test_close_prevents_additional_processing(self):

        self.consumer.close()

        self.assertTrue(self.kafka.closed)

        with self.assertRaises(RuntimeError):
            self.poll()

        self.assertEqual(self.kafka.commits, [])


if __name__ == "__main__":
    unittest.main()
