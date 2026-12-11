"""Application-specific validation of cumulative scientific generations."""

import hashlib
import json
import os
import sqlite3

from contextlib import closing
from pathlib import Path

from fastavro import reader

from product_relocation import validate_product_links
from sqlite_snapshot import validate_sqlite_snapshot
from watchlist_artifacts import validate_watchlist_artifacts


REQUIRED_FILES = (
    "report.json",
    "index.html",
    "RELOCATION.json",
    "distant-input/measurements.avro",
    "extragalactic-input.sqlite3",
    "extragalactic/results.json",
    "extragalactic/report.html",
    "extragalactic/report.md",
    "extragalactic/all-scored.csv",
    "extragalactic/shortlist.csv",
    "extragalactic.log",
    "watchlist/report.json",
    "watchlist/report.html",
)


class ScientificValidationError(RuntimeError):
    """Incomplete or internally inconsistent scientific generation."""


def require(condition, message):
    if not condition:
        raise ScientificValidationError(message)


def load_json(path):
    require(path.is_file(), f"Missing JSON artifact: {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def count_rows(path, query):
    uri = path.as_uri() + "?mode=ro&immutable=1"

    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute(query).fetchone()[0]


def validate_cumulative_generation(
    products,
    *,
    published=False,
):
    """Validate without modifying any scientific artifacts."""

    root = Path(products)

    require(
        root.is_absolute() and root.resolve() == root,
        "Canonical generation directory required",
    )

    for name in REQUIRED_FILES:
        require(
            (root / name).is_file(),
            f"Missing required artifact: {name}",
        )

    report = load_json(root / "report.json")

    require(
        report["status"] in (
            "LOCAL REPORTS COMPLETE",
            "AWAITING LOCAL DATA",
        ),
        "Unsuccessful cumulative status",
    )

    require(
        not report["ingestion"]["errors"],
        "Ingestion errors present",
    )

    require(
        report["extragalactic_returncode"] == 0,
        "Extragalactic backend failed",
    )

    provenance = report["analytical_input"]

    fingerprint = provenance["snapshot_sha256"]

    require(
        isinstance(fingerprint, str)
        and len(fingerprint) == 64
        and all(c in "0123456789abcdef" for c in fingerprint),
        "Invalid analytical fingerprint",
    )

    require(
        type(provenance["snapshot_bytes"]) is int
        and provenance["snapshot_bytes"] > 0,
        "Invalid analytical snapshot size",
    )

    require(
        provenance["snapshot_retained"] is False,
        "Unexpected analytical retention policy",
    )

    databases = sorted(root.rglob("*.sqlite3"))

    for database in databases:
        validate_sqlite_snapshot(database)

    for path in root.rglob("*"):
        require(
            not path.name.endswith(
                ("-wal", "-shm", "-journal", ".lock")
            ),
            f"Unexpected operational artifact: {path.name}",
        )

    # Reconcile the distant-field export with the report.
    avro = root / "distant-input/measurements.avro"

    with avro.open("rb") as stream:
        exported = sum(1 for _ in reader(stream))

    require(
        exported == report["distant_field_input_points"],
        "Distant export count mismatch",
    )

    if exported:

        require(
            report.get("distant_returncode") == 0,
            "Distant backend failed",
        )

        distant_root = root / "distant"

        for name in (
            "rubin-distant.sqlite3",
            "reports/latest.html",
        ):
            require(
                (distant_root / name).is_file(),
                f"Missing distant artifact: {name}",
            )

        require(
            (root / "distant.log").is_file(),
            "Missing distant execution log",
        )

        reports = sorted(
            (distant_root / "reports").glob("*/report.json")
        )

        require(
            len(reports) == 1,
            "Expected exactly one distant scientific report",
        )

        distant = load_json(reports[0])

        require(
            distant["analysis_budgets"] == report["distant_coverage"],
            "Distant coverage summary mismatch",
        )

        require(
            len(distant["proposals"]) == report["distant_proposals"],
            "Distant proposal count mismatch",
        )

    else:

        require(
            report.get("distant_status")
            == "No active observations in configured fields",
            "Missing empty-field status",
        )

        require(
            not (root / "distant").exists(),
            "Unexpected distant backend products",
        )

    # Reconcile the extragalactic input and backend results.
    index = root / "extragalactic-input.sqlite3"

    indexed = count_rows(
        index, "SELECT COUNT(*) FROM sources"
    )

    require(
        indexed == report["extragalactic_quality_accounting"]
        .get("index_rows", 0),
        "Extragalactic index count mismatch",
    )

    extra = load_json(root / "extragalactic/results.json")

    require(
        extra["counts"] == report["extragalactic_counts"],
        "Extragalactic summary mismatch",
    )

    require(
        extra["counts"]["all_source_rows_read"] == indexed,
        "Extragalactic backend input count mismatch",
    )

    watchlist = load_json(root / "watchlist/report.json")

    require(
        watchlist == report["watchlist"],
        "Watchlist summary mismatch",
    )

    require(
        not any(
            row.get("status") == "failed"
            for row in watchlist
        ),
        "Watchlist API failure present",
    )

    watchlist_validation = validate_watchlist_artifacts(
        root / "watchlist",
        watchlist,
    )

    # Independently verify the relocation receipt.
    receipt = load_json(root / "RELOCATION.json")

    require(
        receipt["schema_version"] == 1,
        "Unsupported relocation receipt",
    )

    changed = receipt["changed_text_artifacts"]
    unchanged = receipt["unchanged_artifacts"]

    require(
        not (set(changed) & set(unchanged)),
        "Overlapping relocation inventory",
    )

    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    }

    actual.discard("RELOCATION.json")

    if published:

        require(
            "MANIFEST.json" in actual,
            "Published generation manifest absent",
        )

        actual.discard("MANIFEST.json")

    else:

        require(
            "MANIFEST.json" not in actual,
            "Unexpected manifest during construction validation",
        )

    require(
        actual == set(changed) | set(unchanged),
        "Relocation inventory mismatch",
    )

    for name, hashes in changed.items():
        require(
            digest(root / name) == hashes["relocated_sha256"],
            f"Relocated artifact hash mismatch: {name}",
        )

    for name, expected in unchanged.items():
        require(
            digest(root / name) == expected,
            f"Unchanged artifact hash mismatch: {name}",
        )

    links = validate_product_links(root)

    require(
        links == receipt["validated_local_links"],
        "Report link accounting mismatch",
    )

    return {
        "watchlist_validation": watchlist_validation,
        "validated_databases": len(databases),
        "validated_artifacts": len(actual),
        "validated_local_links": links,
        "distant_export_rows": exported,
        "extragalactic_index_rows": indexed,
        "analytical_snapshot_sha256": fingerprint,
    }



def validate_selected_cumulative_generation(storage):
    """Verify authoritative selection and published scientific content.

    Construction validation remains the default elsewhere.
    Published validation requires a verified manifest and selection.
    """

    from generation_selection import read_latest

    pointer = read_latest(
        storage,
        required_files=REQUIRED_FILES,
    )

    require(
        pointer is not None,
        "No authoritative cumulative generation available",
    )

    directory = storage.root / pointer["generation"]

    result = validate_cumulative_generation(
        directory,
        published=True,
    )

    require(
        read_latest(
            storage,
            required_files=REQUIRED_FILES,
        ) == pointer,
        "Authoritative selection changed during validation",
    )

    return {
        "selected_generation": pointer,
        "scientific_validation": result,
    }
