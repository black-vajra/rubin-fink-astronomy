"""Durable Rubin LSST acquisition using upstream Fink decoding.

Kafka offsets are committed synchronously only after durable
scientific persistence. Processing failures terminate the loop.
"""

import importlib.metadata
from pathlib import Path

from fink_client.consumer import (
    AlertConsumer,
    _get_kafka_config,
)
from fink_client.configuration import load_credentials

from confluent_kafka import Consumer

from atomic_alert import persist_alert


class AcknowledgementError(RuntimeError):
    """Kafka acknowledgement was not confirmed."""


def durable_configuration(config):

    result = _get_kafka_config(config)

    # Apply these AFTER upstream configuration filtering.
    result["enable.auto.commit"] = False
    result["enable.auto.offset.store"] = False

    return result


class DurableAlertConsumer(AlertConsumer):
    """Retain Fink decoding while controlling the Kafka boundary."""

    def __init__(
        self,
        topics,
        config,
        *,
        schema_path=None,
        consumer_factory=None,
    ):

        if importlib.metadata.version("fink-client") != "12.3.0":
            raise RuntimeError("Unvalidated Fink client version")

        if not topics:
            raise ValueError("No Fink topics configured")

        self.survey = "lsst"
        self._topics = list(topics)
        self.schema_path = schema_path
        self.dump_schema = False

        self._kafka_config = durable_configuration(config)

        factory = (
            Consumer if consumer_factory is None
            else consumer_factory
        )

        self._consumer = factory(self._kafka_config)

        try:
            self._consumer.subscribe(self._topics)
        except BaseException:
            self._consumer.close()
            raise

        self._closed = False

    def close(self):

        if not self._closed:
            self._closed = True
            self._consumer.close()

    def poll_and_persist(
        self,
        directory,
        *,
        timeout,
        shared_gid=None,
    ):

        if self._closed:
            raise RuntimeError("Consumer is closed")

        # Keep the original Kafka message envelope.
        message = self._consumer.poll(timeout)

        if message is None:
            return None

        # Upstream Fink schema handling and scientific decoding.
        topic, alert, _ = self.process_message(message)

        if topic != message.topic():
            raise RuntimeError("Decoded topic mismatch")

        if alert is None:
            raise RuntimeError("Message contained no alert")

        # This must complete successfully before any commit.
        result = persist_alert(
            directory,
            alert,
            self._parsed_schema,
            shared_gid=shared_gid,
        )

        committed = self._consumer.commit(
            message=message,
            asynchronous=False,
        )

        if not committed or len(committed) != 1:
            raise AcknowledgementError(
                "Missing or unexpected Kafka commit response"
            )

        partition = committed[0]

        if partition.error is not None:
            raise AcknowledgementError(
                "Kafka partition commit failed"
            )

        if (
            partition.topic != message.topic()
            or partition.partition != message.partition()
            or partition.offset != message.offset() + 1
        ):
            raise AcknowledgementError(
                "Kafka commit response does not match message"
            )

        return {
            **result,
            "topic": topic,
            "partition": message.partition(),
            "offset": message.offset(),
            "acknowledged_offset": partition.offset,
        }


def collect(directory, *, shared_gid=None, limit=None):

    """Run the durable acquisition loop.

    The caller supplies the verified output directory and
    appropriate HOME for the general or quasar credentials.
    """

    directory = Path(directory)

    if not directory.is_absolute():
        raise ValueError("Absolute alert directory required")

    if directory.resolve() != directory:
        raise ValueError("Canonical alert directory required")

    if not directory.is_dir():
        raise ValueError("Alert directory does not exist")

    credentials = load_credentials(survey="lsst")

    # Preserve the upstream stream credential mapping.
    config = {
        "bootstrap.servers": credentials["servers"],
        "group.id": credentials["groupid"],
    }

    if credentials.get("password") is not None:
        config["password"] = credentials["password"]

    if credentials.get("survey") != "lsst":
        raise RuntimeError("Unexpected Fink survey")

    timeout = float(credentials["maxtimeout"])

    if not 0 < timeout < float("inf"):
        raise ValueError("Invalid Fink polling timeout")

    if limit is not None and (
        type(limit) is not int or limit < 1
    ):
        raise ValueError("Invalid acquisition limit")

    consumer = DurableAlertConsumer(
        list(credentials["topics"]),
        config,
    )

    count = 0

    try:

        while limit is None or count < limit:

            result = consumer.poll_and_persist(
                directory,
                timeout=timeout,
                shared_gid=shared_gid,
            )

            if result is None:
                continue

            count += 1

    except KeyboardInterrupt:

        print(
            "Durable Fink acquisition interrupted.",
            flush=True,
        )

    finally:

        consumer.close()

    return count
