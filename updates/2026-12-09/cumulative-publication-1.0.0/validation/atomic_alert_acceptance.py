"""Atomic alert normalization and storage acceptance."""

import hashlib
import multiprocessing
import os
import stat
import sys

from pathlib import Path

from fastavro import reader, writer

from atomic_alert import (
    AlertPersistenceError,
    persist_alert,
)

SCHEMA = {
    "type": "record",
    "name": "RubinAcceptanceAlert",
    "fields": [
        {
            "name": "diaSourceId",
            "type": "long",
        },
        {
            "name": "measurements",
            "type": {
                "type": "map",
                "values": "double",
            },
        },
    ],
}

ALERT = {
    "diaSourceId": 313862200773574662,
    "measurements": {
        "g": 12.0,
        "r": 15.0,
        "i": 18.0,
    },
}


def read_alert(path):

    with path.open("rb") as stream:

        rows = list(reader(stream))

    assert len(rows) == 1

    return rows[0]


def digest(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def concurrent_writer(root, barrier, queue):

    try:

        barrier.wait(timeout=20)

        try:

            result = persist_alert(
                root, ALERT, SCHEMA
            )

        except AlertPersistenceError as exc:

            if "Concurrent alert publication" not in str(exc):
                raise

            result = persist_alert(
                root, ALERT, SCHEMA
            )

        queue.put(("PASS", result["status"]))

    except BaseException as exc:

        queue.put((
            "FAIL",
            type(exc).__name__,
            str(exc),
        ))


def local_acceptance(work):

    print("=== MAP ORDER NORMALIZATION ===")

    root = work / "maps"
    root.mkdir(mode=0o700)

    first = persist_alert(root, ALERT, SCHEMA)

    path = Path(first["path"])
    fingerprint = digest(path)

    reordered = {
        "diaSourceId": ALERT["diaSourceId"],
        "measurements": {
            "i": 18.0,
            "r": 15.0,
            "g": 12.0,
        },
    }

    result = persist_alert(
        root, reordered, SCHEMA
    )

    assert result["status"] == "duplicate"
    assert result["path"] == first["path"]

    assert (
        result["scientific_sha256"]
        == first["scientific_sha256"]
    )

    assert digest(path) == fingerprint

    assert list(root.iterdir()) == [path]

    print("PASS: Equivalent map ordering deduplicated")
    print("PASS: Existing container bytes preserved")

    print()
    print("=== SCIENTIFIC REVISION ===")

    revised = {
        "diaSourceId": ALERT["diaSourceId"],
        "measurements": {
            "g": 13.0,
            "r": 15.0,
            "i": 18.0,
        },
    }

    revision = persist_alert(
        root, revised, SCHEMA
    )

    assert revision["status"] == "revision"
    assert digest(path) == fingerprint

    assert read_alert(
        Path(revision["path"])
    ) == revised

    assert persist_alert(
        root, revised, SCHEMA
    )["status"] == "duplicate"

    assert len(list(root.glob("*.avro"))) == 2

    assert all(
        item.stat().st_nlink == 1
        for item in root.iterdir()
    )

    print("PASS: Changed map value preserved as revision")
    print("PASS: Revision replay deduplicated")
    print("PASS: Single-link publication verified")

    print()
    print("=== CONCURRENT NO-REPLACEMENT PUBLICATION ===")

    concurrent = work / "concurrent"
    concurrent.mkdir(mode=0o700)

    ctx = multiprocessing.get_context("fork")

    workers = 8

    barrier = ctx.Barrier(workers)
    queue = ctx.Queue()

    processes = [
        ctx.Process(
            target=concurrent_writer,
            args=(concurrent, barrier, queue),
        )
        for _ in range(workers)
    ]

    try:

        for process in processes:
            process.start()

        results = [
            queue.get(timeout=30)
            for _ in processes
        ]

        for process in processes:

            process.join(timeout=10)

            assert process.exitcode == 0

    finally:

        for process in processes:

            if process.is_alive():

                process.terminate()
                process.join()

    assert all(
        result[0] == "PASS"
        for result in results
    ), results

    statuses = [
        result[1] for result in results
    ]

    assert statuses.count("published") == 1
    assert statuses.count("duplicate") == 7

    files = list(concurrent.iterdir())

    assert len(files) == 1
    assert files[0].suffix == ".avro"
    assert files[0].stat().st_nlink == 1
    assert read_alert(files[0]) == ALERT

    print("PASS: Eight concurrent writers reconciled")
    print("PASS: One original publication")
    print("PASS: Seven duplicate outcomes")
    print("PASS: No temporary artifacts remain")

    print()
    print("=== ACTUAL HISTORICAL RUBIN ALERT ===")

    source = Path(
        "/srv/research/data/rubin/live/alerts/unattended"
        "/171167580785999935.avro"
    )

    original_hash = digest(source)

    assert original_hash == (
        "c79971078cc1d625c51886fa780566346"
        "8137e2a5f85d17bcfcf713f0096b017"
    )

    with source.open("rb") as stream:

        data = reader(stream)
        schema = data.writer_schema
        alerts = list(data)

    assert len(alerts) == 1

    historical = work / "historical"
    historical.mkdir(mode=0o700)

    first = persist_alert(
        historical, alerts[0], schema
    )

    second = persist_alert(
        historical, alerts[0], schema
    )

    assert first["status"] == "published"
    assert second["status"] == "duplicate"

    assert first["path"] == second["path"]

    assert digest(source) == original_hash

    print("PASS: Actual Rubin schema round trip")
    print("PASS: Historical source unchanged")


def shared_acceptance(root):

    print("=== SHARED ALERT PUBLICATION ===")

    first = persist_alert(
        root, ALERT, SCHEMA,
        shared_gid=3000,
    )

    path = Path(first["path"])
    original_hash = digest(path)

    replay = persist_alert(
        root, ALERT, SCHEMA,
        shared_gid=3000,
    )

    assert replay["status"] == "duplicate"

    revised = dict(
        ALERT,
        measurements={"g": 99.0},
    )

    second = persist_alert(
        root, revised, SCHEMA,
        shared_gid=3000,
    )

    assert second["status"] == "revision"
    assert digest(path) == original_hash

    files = list(root.iterdir())

    assert len(files) == 2

    for item in files:

        info = item.lstat()

        assert stat.S_ISREG(info.st_mode)
        assert info.st_nlink == 1
        assert info.st_gid == 3000
        assert stat.S_IMODE(info.st_mode) == 0o660

        assert item.suffix == ".avro"

    assert stat.S_IMODE(
        root.stat().st_mode
    ) == 0o2770

    print("PASS: Shared original and revision preserved")
    print("PASS: Shared replay deduplicated")
    print("PASS: All files GID 3000")
    print("PASS: All files mode 0660")
    print("PASS: Directory mode 2770")
    print("PASS: No temporary files remain")


if __name__ == "__main__":

    local_acceptance(
        Path(sys.argv[1]).resolve()
    )

    shared_acceptance(
        Path(sys.argv[2]).resolve()
    )

    print()
    print("PASS: Extended atomic persistence acceptance")
