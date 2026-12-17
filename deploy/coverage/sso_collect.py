"""Durable compact solar-system acquisition."""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sso_compact import compact

TOPIC = "fink_is_solar_system_lsst"

DATABASE = Path(
    "/srv/research/data/rubin/coverage/sso/measurements.sqlite3"
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def connect(path):

    con = sqlite3.connect(path, timeout=60)

    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=FULL")
    con.execute("PRAGMA foreign_keys=ON")

    con.executescript("""
    CREATE TABLE IF NOT EXISTS schemas (
        sha256 TEXT PRIMARY KEY,
        schema_json TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS measurements (
        topic TEXT NOT NULL,
        partition_id INTEGER NOT NULL,
        broker_offset INTEGER NOT NULL,
        source_id TEXT NOT NULL,
        ss_object_id TEXT NOT NULL,
        visit TEXT NOT NULL,
        midpoint_mjd_tai REAL NOT NULL,
        observation_utc TEXT NOT NULL,
        observing_night TEXT,
        helio_range REAL,
        designation TEXT,
        broker_sha256 TEXT NOT NULL,
        schema_sha256 TEXT NOT NULL
            REFERENCES schemas(sha256),
        measurement_sha256 TEXT NOT NULL,
        payload BLOB NOT NULL,
        acquired_utc TEXT NOT NULL
            DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(topic, partition_id, broker_offset)
    );

    CREATE INDEX IF NOT EXISTS sso_object
        ON measurements(ss_object_id);

    CREATE INDEX IF NOT EXISTS sso_source
        ON measurements(source_id);

    CREATE INDEX IF NOT EXISTS sso_night
        ON measurements(observing_night);

    CREATE INDEX IF NOT EXISTS sso_distance
        ON measurements(helio_range);
    """)

    return con


def persist(con, topic, partition, offset,
            packet, schema, original):

    data, measurement_sha, payload = compact(packet)

    broker_sha = digest(original)

    schema_json = json.dumps(
        schema, sort_keys=True,
        separators=(",", ":"), allow_nan=False
    )

    schema_sha = digest(schema_json.encode())

    with con:

        previous = con.execute("""
            SELECT broker_sha256, measurement_sha256,
                   schema_sha256
            FROM measurements
            WHERE topic=? AND partition_id=?
            AND broker_offset=?
        """, (topic, partition, offset)).fetchone()

        if previous is not None:

            if previous != (
                broker_sha, measurement_sha, schema_sha
            ):
                raise RuntimeError("Conflicting broker replay")

            return False

        con.execute("""
            INSERT OR IGNORE INTO schemas
                VALUES (?, ?)
        """, (schema_sha, schema_json))

        con.execute("""
            INSERT INTO measurements (
                topic, partition_id, broker_offset,
                source_id, ss_object_id, visit,
                midpoint_mjd_tai, observation_utc,
                observing_night, helio_range,
                designation, broker_sha256,
                schema_sha256, measurement_sha256,
                payload
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            topic, partition, offset,
            data["source_id"],
            data["ss_object_id"],
            data["visit"],
            data["diaSource"]["midpointMjdTai"],
            data["observation_utc"],
            data["observing_night"],
            packet["ssSource"].get("helioRange"),
            packet["ssSource"].get("designation"),
            broker_sha, schema_sha,
            measurement_sha, payload
        ))

    return True


def run(deployment, limit, idle_seconds):

    sys.path.insert(0, str(deployment / "shared"))
    sys.path.insert(0, str(deployment / "collectors"))

    from acquire import verify_upstream
    verify_upstream()

    from durable_fink import DurableAlertConsumer
    from fink_client.configuration import load_credentials

    if not os.path.ismount("/srv/research"):
        raise RuntimeError("Research storage unavailable")

    credentials = load_credentials(survey="lsst")

    if TOPIC in credentials["topics"]:
        raise RuntimeError(
            "SSO topic already assigned to general collector"
        )

    config = {
        "bootstrap.servers": credentials["servers"],
        "group.id": credentials["groupid"]
    }

    if credentials.get("password") is not None:
        config["password"] = credentials["password"]

    con = connect(DATABASE)
    consumer = None

    try:

        consumer = DurableAlertConsumer([TOPIC], config)

        count = 0
        new = 0
        last = time.monotonic()

        while limit is None or count < limit:

            message = consumer._consumer.poll(5)

            if message is None:
                if idle_seconds and (
                    time.monotonic() - last >= idle_seconds
                ):
                    break
                continue

            if message.error():
                raise RuntimeError(str(message.error()))

            topic, packet, _ = consumer.process_message(message)

            if topic != TOPIC or topic != message.topic():
                raise RuntimeError("Topic identity mismatch")

            if packet is None:
                raise RuntimeError("Missing alert payload")

            inserted = persist(
                con, topic, message.partition(),
                message.offset(), packet,
                consumer._parsed_schema,
                message.value()
            )

            committed = consumer._consumer.commit(
                message=message,
                asynchronous=False
            )

            if not committed or len(committed) != 1:
                raise RuntimeError("Invalid acknowledgement")

            result = committed[0]

            if (
                result.error is not None
                or result.topic != topic
                or result.partition != message.partition()
                or result.offset != message.offset() + 1
            ):
                raise RuntimeError("Acknowledgement mismatch")

            count += 1
            new += int(inserted)
            last = time.monotonic()

            if count % 100 == 0:
                print(
                    f"Acknowledged {count}; new {new}",
                    flush=True
                )

        print("Acknowledged:", count)
        print("New measurements:", new)

    finally:
        if consumer is not None:
            consumer.close()
        con.close()


if __name__ == "__main__":

    os.umask(0o007)

    parser = argparse.ArgumentParser()
    parser.add_argument("--deployment", required=True, type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--idle-seconds", type=int, default=0)

    args = parser.parse_args()

    run(
        args.deployment,
        args.limit,
        args.idle_seconds
    )
