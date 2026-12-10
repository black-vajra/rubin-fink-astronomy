"""Verified, independently selected watchlist retrieval generations."""

import hashlib
import json
import os
import re

from datetime import datetime, timezone
from pathlib import Path

from rubin_identity import normalize_identifier

from generation_manifest import publish_verified_generation
from generation_selection import read_latest, select_generation


REQUIRED_FILES = (
    "metadata.json",
    "response.json",
)

MAX_RESPONSE_BYTES = 16 * 1024 * 1024


class WatchlistStorageError(RuntimeError):
    """Invalid watchlist retrieval or cache state."""


def require(condition, message):
    if not condition:
        raise WatchlistStorageError(message)


def unique_object(pairs):

    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value

    return result


def reject_constant(value):
    raise WatchlistStorageError(
        f"Unsupported JSON constant: {value}"
    )


def decode_json(raw):

    return json.loads(
        raw,
        object_pairs_hook=unique_object,
        parse_constant=reject_constant,
    )


def exact_identifier(value):
    """Apply the canonical positive signed-64-bit identity policy."""

    try:
        return normalize_identifier(
            value,
            required=True,
            allow_zero=False,
        )

    except ValueError as exc:
        raise WatchlistStorageError(
            f"Invalid astronomical identifier: {value!r}"
        ) from exc


def source_fingerprints(rows):

    hashes = {}

    for row in rows:

        require(
            isinstance(row, dict),
            "Invalid source row",
        )

        sid = exact_identifier(
            row.get("r:diaSourceId")
        )

        require(
            sid not in hashes,
            f"Duplicate astronomical source identifier: {sid}",
        )

        hashes[sid] = hashlib.sha256(
            json.dumps(
                row,
                sort_keys=True,
                allow_nan=False,
            ).encode()
        ).hexdigest()

    return hashes


def validate_source_accounting(metadata, rows):

    hashes = source_fingerprints(rows)

    require(
        type(metadata.get("unique_source_ids")) is int
        and metadata["unique_source_ids"] == len(hashes),
        "Unique source count mismatch",
    )

    require(
        metadata.get("source_hashes") == hashes,
        "Source fingerprint collection mismatch",
    )

    baseline = metadata.get("comparison_baseline_present")

    require(
        type(baseline) is bool,
        "Invalid comparison baseline indicator",
    )

    changes = {}

    for name in (
        "added_ids",
        "removed_ids",
        "revised_ids",
    ):

        values = metadata.get(name)

        require(
            isinstance(values, list),
            f"Missing or invalid comparison list: {name}",
        )

        for value in values:

            require(
                isinstance(value, str)
                and exact_identifier(value) == value,
                f"Noncanonical comparison identifier: {name}",
            )

        require(
            len(values) == len(set(values)),
            f"Duplicate comparison identifier: {name}",
        )

        changes[name] = set(values)

    added = changes["added_ids"]
    removed = changes["removed_ids"]
    revised = changes["revised_ids"]

    require(
        not (
            added & removed
            or added & revised
            or removed & revised
        ),
        "Overlapping source comparison categories",
    )

    current = set(hashes)

    require(
        added <= current and revised <= current,
        "Added or revised source absent from retrieval",
    )

    require(
        not removed & current,
        "Removed source remains present in retrieval",
    )

    if not baseline:

        require(
            added == current
            and not removed
            and not revised,
            "Invalid initial retrieval comparison accounting",
        )

    return hashes


def validate_retrieval(oid, metadata, raw):

    require(
        isinstance(oid, str)
        and exact_identifier(oid) == oid,
        "Invalid watchlist object identifier",
    )

    require(
        isinstance(metadata, dict),
        "Invalid retrieval metadata",
    )

    require(
        metadata.get("object_id") == oid,
        "Metadata object identity mismatch",
    )

    require(
        metadata.get("status") == "success",
        "Only successful retrievals may be selected",
    )

    require(
        isinstance(raw, bytes)
        and len(raw) <= MAX_RESPONSE_BYTES,
        "Invalid response size or type",
    )

    require(
        hashlib.sha256(raw).hexdigest()
        == metadata.get("response_sha256"),
        "Response SHA256 mismatch",
    )

    rows = decode_json(raw)

    require(
        isinstance(rows, list),
        "Expected response row list",
    )

    require(
        type(metadata.get("rows")) is int
        and metadata["rows"] == len(rows),
        "Response row count mismatch",
    )

    require(
        all(
            isinstance(row, dict)
            and str(row.get("r:diaObjectId")) == oid
            for row in rows
        ),
        "Response object identity mismatch",
    )

    try:
        retrieved = datetime.fromisoformat(
            metadata["retrieved_utc"]
        )
    except (KeyError, ValueError, TypeError) as exc:
        raise WatchlistStorageError(
            "Invalid retrieval timestamp"
        ) from exc

    require(
        retrieved.utcoffset()
        == timezone.utc.utcoffset(None),
        "Retrieval timestamp must be UTC",
    )

    require(
        retrieved <= datetime.now(timezone.utc),
        "Future retrieval timestamp",
    )

    validate_source_accounting(metadata, rows)

    return rows


def write_private_file(path, content):

    fd = os.open(
        path,
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "wb") as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(content)


def publish_retrieval(
    storage,
    oid,
    generation,
    metadata,
    raw,
    *,
    expected_current,
    provenance,
):
    """Publish one successful retrieval without modifying its epoch."""

    require(
        storage.root.name == oid,
        "Storage root does not match object identity",
    )

    validate_retrieval(oid, metadata, raw)

    metadata_bytes = (
        json.dumps(
            metadata,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        ) + "\n"
    ).encode("utf-8")

    def builder(stage):

        write_private_file(
            stage / "metadata.json",
            metadata_bytes,
        )

        write_private_file(
            stage / "response.json",
            raw,
        )

    def validator(stage):

        validate_retrieval(
            oid,
            decode_json(
                (stage / "metadata.json").read_bytes()
            ),
            (stage / "response.json").read_bytes(),
        )

    output = publish_verified_generation(
        storage,
        generation,
        builder,
        required_files=REQUIRED_FILES,
        provenance=provenance,
        validator=validator,
    )

    pointer = select_generation(
        storage,
        generation,
        required_files=REQUIRED_FILES,
        expected_current=expected_current,
    )

    return output, pointer


def read_retrieval(storage, oid):
    """Read metadata and response from one verified selection."""

    require(
        storage.root.name == oid,
        "Storage root does not match object identity",
    )

    pointer = read_latest(
        storage,
        required_files=REQUIRED_FILES,
    )

    if pointer is None:
        return None

    selected = storage.root / pointer["generation"]

    metadata = decode_json(
        (selected / "metadata.json").read_bytes()
    )

    raw = (selected / "response.json").read_bytes()

    rows = validate_retrieval(
        oid, metadata, raw
    )

    return {
        "pointer": pointer,
        "metadata": metadata,
        "raw": raw,
        "rows": rows,
    }
