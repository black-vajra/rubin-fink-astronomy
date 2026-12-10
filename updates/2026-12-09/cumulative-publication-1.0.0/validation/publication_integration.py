"""Synthetic scientific backend and shared publication integration."""

import importlib.util
import json
import sys

from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from analytical_workspace import analytical_workspace

from cumulative_publication import (
    publish_cumulative_products,
    selected_cumulative_report,
)

from cumulative_validation import (
    REQUIRED_FILES,
    ScientificValidationError,
)

from generation_manifest import verify_generation
from generation_selection import read_latest

from scientific_products import build_scientific_products
from storage_policy import StorageRoot


work = Path(sys.argv[1])
fixture = Path(sys.argv[2])
coord = Path(sys.argv[3])

sys.path.insert(0, str(coord))

spec = importlib.util.spec_from_file_location(
    "fixtures", coord / "test-cumulative.py"
)

t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)

storage = StorageRoot(
    fixture / "runs",
    shared_gid=3000,
)

home = work / "synthetic-home"
base = home / "rubin-live/cumulative"
base.mkdir(parents=True)

scratch = home / ".rubin-analysis"
scratch.mkdir(mode=0o700)

fields = home / "fields.json"
fields.write_text(json.dumps(t.FIELDS))

raw = home / "synthetic.avro"

t.avro(
    raw,
    [
        t.packet(
            sid=t.SID + i,
            epoch=f"2026-11-{day:02d}T03:00:00",
            flux=10000. + i * 1000.,
        )
        for i, day in enumerate(
            [20, 21, 22, 23, 24, 25, 28]
        )
    ],
)

args = SimpleNamespace(
    home=home,
    fields=fields,
    days=90,
    extra_input=[],
    force=False,
    offline=True,
)

ingest = {
    "files_seen": 1,
    "files_imported": 1,
    "files_unchanged": 0,
    "changed_records": 7,
    "errors": [],
    "pending": [],
}


with closing(t.c.connect(base / "measurements.sqlite3")) as source:

    t.c.ingest_file(source, raw, "archive-selection")

    def publish(name, expected, corrupt=False):

        with analytical_workspace(
            source, scratch
        ) as workspace:

            def builder(db, output):

                return t.c.report_run(
                    db,
                    home,
                    base,
                    output,
                    ingest,
                    args,
                    analytical_provenance=workspace.provenance,
                )

            products, report = build_scientific_products(
                workspace,
                builder,
            )

            if corrupt:
                path = products / "report.json"

                invalid = json.loads(path.read_text())
                invalid["distant_field_input_points"] = 999

                path.write_text(json.dumps(invalid))

            return publish_cumulative_products(
                storage,
                name,
                products,
                provenance={
                    "application": "cumulative-publication",
                    "validation": "AN23E3J",
                    "analytical_input": workspace.provenance,
                },
                expected_current=expected,
            )

    assert selected_cumulative_report(storage) is None

    first, manifest1, pointer1 = publish(
        "generation-001", None
    )

    assert selected_cumulative_report(storage) == (
        first / "report.json"
    )

    report1 = json.loads(
        (first / "report.json").read_text()
    )

    coverage1 = next(
        item for item in report1["distant_coverage"]
        if item["band"] == "i"
    )

    assert report1["total_unique_sources"] == 7
    assert coverage1["independent_visits"] == 7
    assert coverage1["span_days"] == 8.0
    assert coverage1["tested_pairs"] > 0

    assert (
        report1["extragalactic_counts"]
        ["scored_object_filter_groups"] == 1
    )

    print("PASS: First scientific generation selected")

    withdrawal = home / "withdrawal.avro"

    t.avro(
        withdrawal,
        [
            t.packet(
                sid=t.SID + 6,
                epoch="2026-11-28T03:00:00",
                processed=2.0,
                withdrawn=61376.0,
            )
        ],
    )

    t.c.ingest_file(
        source,
        withdrawal,
        "archive-selection",
    )

    second, manifest2, pointer2 = publish(
        "generation-002",
        "generation-001",
    )

    report2 = json.loads(
        (second / "report.json").read_text()
    )

    coverage2 = next(
        item for item in report2["distant_coverage"]
        if item["band"] == "i"
    )

    assert coverage2["input_points"] == 6
    assert coverage2["span_days"] == 5.0

    assert coverage2["status"] == (
        "insufficient_temporal_coverage"
    )

    assert (
        report1["analytical_input"]["snapshot_sha256"]
        != report2["analytical_input"]["snapshot_sha256"]
    )

    assert selected_cumulative_report(storage) == (
        second / "report.json"
    )

    print("PASS: Withdrawal-aware scientific generation selected")

    try:

        publish(
            "generation-invalid",
            "generation-002",
            corrupt=True,
        )

    except ScientificValidationError as exc:

        assert "Distant export count mismatch" in str(exc)

        print("PASS: Invalid scientific generation rejected")

    else:
        raise AssertionError("Invalid generation was accepted")

    assert not (
        storage.root / "generation-invalid"
    ).exists()

    assert read_latest(
        storage,
        required_files=REQUIRED_FILES,
    ) == pointer2

    assert verify_generation(
        first,
        required_files=REQUIRED_FILES,
    ) == manifest1

    assert verify_generation(
        second,
        required_files=REQUIRED_FILES,
    ) == manifest2

    assert not list(storage.root.glob(".generation-*"))
    assert not list(scratch.iterdir())

    assert not (base / "latest.html").exists()
    assert not (base / "latest.json").exists()

    assert source.execute(
        "PRAGMA journal_mode"
    ).fetchone()[0] == "wal"

    print("PASS: Both valid scientific generations preserved")
    print("PASS: Failed publication preserved authoritative selection")
    print("PASS: Temporary analytical workspaces cleaned")
    print("PASS: No legacy publication pointers created")

print("Selected generation:", json.dumps(pointer2, sort_keys=True))
