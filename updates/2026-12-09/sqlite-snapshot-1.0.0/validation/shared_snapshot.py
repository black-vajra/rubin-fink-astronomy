import json
import os
import sqlite3
import sys

from contextlib import closing
from pathlib import Path

from sqlite_snapshot import (
    SnapshotError,
    create_sqlite_snapshot,
    validate_sqlite_snapshot,
)

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)

from generation_selection import (
    read_latest,
    select_generation,
)

from storage_policy import StorageRoot


root = Path(sys.argv[1])
storage = StorageRoot(root / "reports", shared_gid=3000)
required = ["measurements.sqlite3", "report.json"]
source_path = root / "private" / "operational.sqlite3"


def rows(path):
    uri = path.as_uri() + "?mode=ro&immutable=1"

    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(
            "SELECT * FROM measurements ORDER BY id"
        ).fetchall()


with closing(sqlite3.connect(source_path)) as source:

    assert source.execute(
        "PRAGMA journal_mode=WAL"
    ).fetchone()[0] == "wal"

    source.execute("PRAGMA wal_autocheckpoint=0")

    source.executescript("""
        CREATE TABLE objects (
            id INTEGER PRIMARY KEY
        );

        CREATE TABLE measurements (
            id INTEGER PRIMARY KEY,
            object_id INTEGER REFERENCES objects(id),
            magnitude REAL
        );

        INSERT INTO objects VALUES (1001);
        INSERT INTO measurements VALUES (1, 1001, 19.25);
    """)

    source.commit()

    wal = Path(str(source_path) + "-wal")
    assert wal.stat().st_size > 32

    print("PASS: Committed source WAL:", wal.stat().st_size, "bytes")

    def publish(name, expected):

        def builder(stage):
            assert stage.stat().st_mode & 0o077 == 0

            snapshot = create_sqlite_snapshot(
                source, stage / "measurements.sqlite3"
            )

            assert snapshot.stat().st_mode & 0o777 == 0o600

            (stage / "report.json").write_text(
                json.dumps({"measurements": len(expected)})
            )

        def validator(stage):
            snapshot = stage / "measurements.sqlite3"

            validate_sqlite_snapshot(snapshot)

            assert rows(snapshot) == expected

            assert json.loads(
                (stage / "report.json").read_text()
            ) == {"measurements": len(expected)}

        output = publish_verified_generation(
            storage,
            name,
            builder,
            required_files=required,
            provenance={
                "application": "AN23D2-shared-snapshot",
                "sqlite_version": sqlite3.sqlite_version,
            },
            validator=validator,
        )

        assert output.stat().st_gid == 3000
        assert output.stat().st_mode & 0o7777 == 0o2770

        for artifact in output.iterdir():
            assert artifact.stat().st_gid == 3000
            assert artifact.stat().st_mode & 0o777 == 0o660

        validator(output)

        return output

    first_rows = [(1, 1001, 19.25)]

    first = publish("generation-001", first_rows)

    first_manifest = verify_generation(
        first, required_files=required
    )

    pointer1 = select_generation(
        storage,
        "generation-001",
        required_files=required,
        expected_current=None,
    )

    print("PASS: First shared generation published and selected")

    source.execute(
        "INSERT INTO measurements VALUES (2, 1001, 19.50)"
    )
    source.commit()

    second_rows = first_rows + [(2, 1001, 19.50)]

    second = publish("generation-002", second_rows)

    pointer2 = select_generation(
        storage,
        "generation-002",
        required_files=required,
        expected_current="generation-001",
    )

    assert pointer1 != pointer2
    assert rows(first / "measurements.sqlite3") == first_rows
    assert rows(second / "measurements.sqlite3") == second_rows

    print("PASS: Second generation selected; first preserved")

    source.execute(
        "INSERT INTO measurements VALUES (3, 9999, 20.0)"
    )
    source.commit()

    try:
        publish(
            "generation-invalid",
            second_rows + [(3, 9999, 20.0)],
        )
    except SnapshotError as exc:
        print("PASS: Invalid snapshot rejected:", exc)
    else:
        raise AssertionError("Invalid generation accepted")

    assert not (root / "reports" / "generation-invalid").exists()

    assert read_latest(
        storage, required_files=required
    ) == pointer2

    assert verify_generation(
        first, required_files=required
    ) == first_manifest

    assert rows(second / "measurements.sqlite3") == second_rows

    assert not list((root / "reports").glob(".generation-*"))

    assert source.execute(
        "PRAGMA journal_mode"
    ).fetchone()[0] == "wal"

    assert source.execute(
        "SELECT COUNT(*) FROM measurements"
    ).fetchone()[0] == 3

    print("PASS: Failed publication preserved selected generation")
    print("PASS: Source database remains independent and writable")
    print("PASS: Shared group and publication modes verified")

print("Selected generation:", json.dumps(pointer2, sort_keys=True))
print("Fixture:", root)
