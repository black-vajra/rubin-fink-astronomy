"""Scientific boundary and failed-backend publication regression."""

import importlib.util
import json
import os
import sqlite3
import sys
import time

from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cumulative_validation import REQUIRED_FILES
from generation_selection import read_latest
from publication_state import read_publication_state
from storage_policy import StorageRoot


work = Path(sys.argv[1])
coord = Path(sys.argv[2])

sys.path.insert(0, str(coord))

spec = importlib.util.spec_from_file_location(
    "fixtures", coord / "test-cumulative.py"
)

t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)


def fixture(name):

    home = work / name
    home.mkdir(mode=0o700)

    raw = home / "raw"
    raw.mkdir(mode=0o700)

    fields = home / "fields.json"
    fields.write_text(json.dumps(t.FIELDS))

    args = SimpleNamespace(
        home=home,
        fields=fields,
        days=90,
        extra_input=[raw],
        force=False,
        offline=True,
    )

    return args, raw


def write_input(path, packets):

    t.avro(path, packets)

    old = time.time() - 120
    os.utime(path, (old, old))


def base(args):

    return args.home / "rubin-live/cumulative"


def selected(args):

    return read_latest(
        StorageRoot((base(args) / "runs").resolve()),
        required_files=REQUIRED_FILES,
    )


def state(args):

    with closing(
        sqlite3.connect(base(args) / "measurements.sqlite3")
    ) as db:

        return read_publication_state(db)


def report(args, pointer):

    return json.loads(
        (
            base(args) / "runs" /
            pointer["generation"] /
            "report.json"
        ).read_text()
    )


def clean_workspace(args):

    assert not list(
        (args.home / ".rubin-analysis").iterdir()
    )

    assert not (base(args) / "latest.json").exists()
    assert not (base(args) / "latest.html").exists()

    assert not list(
        (base(args) / "runs").glob(".generation-*")
    )


def successful_run(args):

    assert t.c.run(args) == 0

    pointer = selected(args)

    assert pointer is not None

    assert state(args)["status"] == "complete"
    assert state(args)["selected"] == pointer

    clean_workspace(args)

    return pointer, report(args, pointer)


def empty_distant(result):

    assert result["distant_field_input_points"] == 0

    assert result["distant_status"] == (
        "No active observations in configured fields"
    )

    assert "distant_returncode" not in result

    assert result["extragalactic_returncode"] == 0


with patch.object(
    t.c,
    "urlopen",
    side_effect=AssertionError("Unexpected network request"),
) as network:

    print("=== EMPTY DATABASE ===")

    args, raw = fixture("empty-database")

    pointer, result = successful_run(args)

    assert result["status"] == "AWAITING LOCAL DATA"
    assert result["total_unique_sources"] == 0

    empty_distant(result)

    assert result["extragalactic_counts"][
        "all_source_rows_read"
    ] == 0

    assert t.c.run(args) == 0
    assert selected(args) == pointer

    print("PASS: Empty database published valid awaiting-data report")


    print()
    print("=== WITHDRAWN OBSERVATION ONLY ===")

    args, raw = fixture("withdrawn-only")

    write_input(
        raw / "withdrawn.avro",
        [
            t.packet(
                sid=t.SID,
                epoch="2026-11-20T03:00:00",
                processed=2.0,
                withdrawn=61376.0,
            )
        ],
    )

    pointer, result = successful_run(args)

    assert result["status"] == "LOCAL REPORTS COMPLETE"
    assert result["total_unique_sources"] == 1

    empty_distant(result)

    assert result["extragalactic_counts"][
        "all_source_rows_read"
    ] == 0

    print("PASS: Withdrawn source retained but excluded from analysis")


    print()
    print("=== ACTIVE OBSERVATION OUTSIDE DISTANT FIELD ===")

    args, raw = fixture("outside-field")

    packet = t.packet(
        sid=t.SID,
        epoch="2026-11-20T03:00:00",
        flux=10000.0,
    )

    packet["diaSource"]["ra"] = 120.0

    assert not t.c.field_contains(
        packet["diaSource"], t.FIELDS
    )

    write_input(
        raw / "outside.avro",
        [packet],
    )

    pointer, result = successful_run(args)

    assert result["total_unique_sources"] == 1
    assert result["status"] == "LOCAL REPORTS COMPLETE"

    empty_distant(result)

    assert result["extragalactic_counts"][
        "all_source_rows_read"
    ] == 1

    print("PASS: Outside-field observation excluded from distant search")
    print("PASS: Same observation retained in archive-wide analysis")


    print()
    print("=== ESTABLISH SUCCESSFUL DISTANT BASELINE ===")

    args, raw = fixture("backend-failure")

    packets = [
        t.packet(
            sid=t.SID+i,
            epoch=f"2026-11-{day:02d}T03:00:00",
            flux=10000.+i*1000.,
        )
        for i, day in enumerate(
            [20, 21, 22, 23, 24, 25, 28]
        )
    ]

    write_input(
        raw / "baseline.avro",
        packets,
    )

    previous, result = successful_run(args)

    assert result["distant_field_input_points"] == 7
    assert result["distant_returncode"] == 0

    args.force = True

    real_run = t.c.subprocess.run


    def reject_failed_backend(returncode):

        intercepted = []

        def injected_run(command, *args, **kwargs):

            if any(
                Path(str(value)).name == "rubin-distant-watch.py"
                for value in command
            ):

                intercepted.append(returncode)

                # Return without producing scientific artifacts.
                return SimpleNamespace(
                    returncode=returncode
                )

            return real_run(command, *args, **kwargs)

        try:

            with patch.object(
                t.c.subprocess,
                "run",
                side_effect=injected_run,
            ):

                t.c.run(args)

        except Exception as exc:

            message = str(exc).lower()

            assert any(
                word in message
                for word in (
                    "distant",
                    "link",
                    "unsuccessful cumulative status",
                )
            ), repr(exc)

            print(
                "Expected rejection:",
                type(exc).__name__,
                str(exc),
            )

        else:

            raise AssertionError(
                "Incomplete analysis was not rejected"
            )

        assert intercepted == [returncode]

        assert selected(args) == previous
        assert state(args)["status"] == "pending"
        assert state(args)["selected"] == previous

        clean_workspace(args)

        generations = [
            path
            for path in (base(args) / "runs").iterdir()
            if path.is_dir()
        ]

        assert len(generations) == 1


    print()
    print("=== NONZERO BACKEND EXIT STATUS ===")

    reject_failed_backend(17)

    print("PASS: Failed backend cannot replace previous selection")


    print()
    print("=== FALSE SUCCESS WITHOUT SCIENTIFIC PRODUCTS ===")

    reject_failed_backend(0)

    print("PASS: Exit status zero alone cannot authorize publication")


    print()
    print("=== RECOVER AFTER BACKEND FAILURES ===")

    args.force = False

    recovered, result = successful_run(args)

    assert recovered != previous

    assert result["distant_field_input_points"] == 7
    assert result["distant_returncode"] == 0

    assert result["ingestion"]["files_imported"] == 0

    assert t.c.run(args) == 0
    assert selected(args) == recovered

    assert network.call_count == 0

    print("PASS: Pending obligation recovered without new observations")
    print("PASS: Normal idempotency restored")
    print("PASS: Zero external API requests")


print()
print("PASS: Scientific boundary-condition regression")
