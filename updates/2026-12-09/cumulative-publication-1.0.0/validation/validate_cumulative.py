"""Positive and negative validation using retained scientific products."""

import hashlib
import json
import shutil
import sys
import tempfile

from pathlib import Path

from cumulative_validation import (
    ScientificValidationError,
    validate_cumulative_generation,
)


original = Path(sys.argv[1])


def inventory(root):
    return {
        path.relative_to(root).as_posix():
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file()
    }


def change_json(root, name, modify):
    path = root / name
    value = json.loads(path.read_text())
    modify(value)
    path.write_text(json.dumps(value))


before = inventory(original)

result = validate_cumulative_generation(original)

assert inventory(original) == before

print("PASS: Complete scientific generation validated")
print(json.dumps(result, indent=2))
print("PASS: Validator did not modify original artifacts")


def reject(label, mutate, expected):

    with tempfile.TemporaryDirectory(
        prefix="cumulative-negative-"
    ) as temporary:

        fixture = Path(temporary) / "products"

        shutil.copytree(original, fixture)

        mutate(fixture)

        try:
            validate_cumulative_generation(fixture)

        except ScientificValidationError as exc:
            assert expected in str(exc), str(exc)
            print("PASS:", label, "-", exc)

        else:
            raise AssertionError(
                f"Invalid generation accepted: {label}"
            )


reject(
    "Missing report",
    lambda root: (root / "report.json").unlink(),
    "Missing required artifact",
)

reject(
    "Failed report status",
    lambda root: change_json(
        root, "report.json",
        lambda value: value.update(status="ATTENTION"),
    ),
    "Unsuccessful cumulative status",
)

reject(
    "Hidden ingestion failure",
    lambda root: change_json(
        root, "report.json",
        lambda value: value["ingestion"]["errors"].append(
            {"error": "Injected failure"}
        ),
    ),
    "Ingestion errors present",
)

reject(
    "Incorrect Avro accounting",
    lambda root: change_json(
        root, "report.json",
        lambda value: value.update(
            distant_field_input_points=999
        ),
    ),
    "Distant export count mismatch",
)

reject(
    "Failed distant backend",
    lambda root: change_json(
        root, "report.json",
        lambda value: value.update(distant_returncode=1),
    ),
    "Distant backend failed",
)

reject(
    "Incorrect distant proposal count",
    lambda root: change_json(
        root, "report.json",
        lambda value: value.update(distant_proposals=999),
    ),
    "Distant proposal count mismatch",
)

reject(
    "Incorrect extragalactic index count",
    lambda root: change_json(
        root, "report.json",
        lambda value: value[
            "extragalactic_quality_accounting"
        ].update(index_rows=999),
    ),
    "Extragalactic index count mismatch",
)

reject(
    "Incorrect extragalactic summary",
    lambda root: change_json(
        root, "report.json",
        lambda value: value[
            "extragalactic_counts"
        ].update(scored_object_filter_groups=999),
    ),
    "Extragalactic summary mismatch",
)

reject(
    "Unexpected artifact",
    lambda root: (root / "unexpected.txt").touch(),
    "Relocation inventory mismatch",
)

reject(
    "Modified scientific CSV",
    lambda root: (
        root / "extragalactic/all-scored.csv"
    ).write_text("injected corruption\n"),
    "artifact hash mismatch",
)

assert inventory(original) == before

print("PASS: Original scientific fixture remains unchanged")
print("PASS: Positive validation and 10 negative cases")
