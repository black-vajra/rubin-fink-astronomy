"""Durable failure evidence independent of scientific selection."""

import json
import os
import uuid

from datetime import datetime, timezone
from pathlib import Path

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)
from output_policy import (
    is_shared,
    prepare_output_directory,
)
from publication_state import validate_pointer
from storage_policy import StorageRoot
from watchlist_storage import exact_identifier


REQUIRED_FILES = ("receipt.json",)

STAGES = {
    "watchlist": {
        "transport",
        "response_validation",
        "local_retrieval_publication",
        "local_report_writing",
    },
    "cumulative": {
        "initialization",
        "configuration",
        "ingestion",
        "analysis",
        "publication",
        "selection_verification",
        "completion",
    },
}


def utc():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):

    if not condition:
        raise ValueError(message)


def validate_receipt(receipt):

    require(
        isinstance(receipt, dict)
        and set(receipt) == {
            "schema_version",
            "receipt_id",
            "component",
            "stage",
            "failed_utc",
            "attempt_id",
            "object_id",
            "error_type",
            "previous_selection",
            "last_success_utc",
        },
        "Invalid failure receipt structure",
    )

    require(
        type(receipt["schema_version"]) is int
        and receipt["schema_version"] == 1,
        "Unsupported failure receipt schema",
    )

    token = receipt["receipt_id"]

    require(
        isinstance(token, str)
        and uuid.UUID(hex=token).hex == token,
        "Invalid receipt identity",
    )

    component = receipt["component"]

    require(
        component in STAGES
        and receipt["stage"] in STAGES[component],
        "Invalid failure classification",
    )

    for key in ("failed_utc", "last_success_utc"):

        value = receipt[key]

        if key == "last_success_utc" and value is None:
            continue

        timestamp = datetime.fromisoformat(value)

        require(
            timestamp.utcoffset()
            == timezone.utc.utcoffset(None),
            "Failure receipt timestamp must be UTC",
        )

    attempt = receipt["attempt_id"]

    if attempt is not None:

        require(
            isinstance(attempt, str)
            and uuid.UUID(hex=attempt).hex == attempt,
            "Invalid publication attempt identity",
        )

    oid = receipt["object_id"]

    if component == "watchlist":

        require(
            isinstance(oid, str)
            and exact_identifier(oid) == oid,
            "Invalid watchlist failure identity",
        )

    else:

        require(
            oid is None,
            "Unexpected cumulative object identity",
        )

    error_type = receipt["error_type"]

    require(
        isinstance(error_type, str)
        and error_type.isidentifier()
        and len(error_type) <= 128,
        "Invalid exception classification",
    )

    if receipt["previous_selection"] is not None:

        validate_pointer(
            receipt["previous_selection"]
        )

    return receipt


def write_failure_receipt(
    base,
    *,
    component,
    stage,
    error,
    attempt_id=None,
    object_id=None,
    previous_selection=None,
    last_success_utc=None,
):

    """Publish a unique receipt without changing any selection."""

    receipt = validate_receipt({
        "schema_version": 1,
        "receipt_id": uuid.uuid4().hex,
        "component": component,
        "stage": stage,
        "failed_utc": utc(),
        "attempt_id": attempt_id,
        "object_id": object_id,
        "error_type": type(error).__name__,
        "previous_selection": previous_selection,
        "last_success_utc": last_success_utc,
    })

    directory = Path(base) / "failure-receipts"

    previous_umask = os.umask(0o077)

    try:
        prepare_output_directory(directory)
    finally:
        os.umask(previous_umask)

    storage = StorageRoot(
        directory.resolve(),
        shared_gid=3000 if is_shared(directory) else None,
    )

    generation = "failure-" + receipt["receipt_id"]

    content = (
        json.dumps(
            receipt,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        ) + "\n"
    ).encode("utf-8")

    def builder(stage_directory):

        with (
            stage_directory / "receipt.json"
        ).open("xb") as stream:

            stream.write(content)

    def validator(stage_directory):

        actual = json.loads(
            (stage_directory / "receipt.json").read_bytes()
        )

        require(
            validate_receipt(actual) == receipt,
            "Failure receipt verification mismatch",
        )

    output = publish_verified_generation(
        storage,
        generation,
        builder,
        required_files=REQUIRED_FILES,
        provenance={
            "application": "cumulative-publication",
            "artifact": "failure-receipt",
        },
        validator=validator,
    )

    verify_generation(
        output,
        required_files=REQUIRED_FILES,
    )

    validator(output)

    return output
