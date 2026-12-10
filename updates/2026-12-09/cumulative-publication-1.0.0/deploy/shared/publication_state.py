"""Durable cumulative publication obligations.

The coordinator must hold its exclusive writer lock throughout
state transitions, ingestion, analysis, and generation selection.
"""

import json
import re
import uuid

from datetime import datetime, timezone


KEY = "cumulative_publication_v1"

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
DIGEST = re.compile(r"[0-9a-f]{64}")
TOKEN = re.compile(r"[0-9a-f]{32}")


class PublicationStateError(RuntimeError):
    """Invalid or inconsistent publication recovery state."""


def utc():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise PublicationStateError(message)


def validate_pointer(pointer):

    require(
        isinstance(pointer, dict)
        and set(pointer) == {
            "schema_version",
            "generation",
            "manifest_sha256",
        },
        "Invalid selected generation pointer",
    )

    require(
        type(pointer["schema_version"]) is int
        and pointer["schema_version"] == 1,
        "Unsupported generation pointer schema",
    )

    require(
        isinstance(pointer["generation"], str)
        and NAME.fullmatch(pointer["generation"]) is not None
        and pointer["generation"] != "LATEST.json",
        "Invalid selected generation name",
    )

    require(
        isinstance(pointer["manifest_sha256"], str)
        and DIGEST.fullmatch(
            pointer["manifest_sha256"]
        ) is not None,
        "Invalid selected manifest fingerprint",
    )

    return dict(pointer)


def unique_object(pairs):

    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate state JSON key")
        result[key] = value

    return result


def read_publication_state(con):

    row = con.execute(
        "SELECT value FROM state WHERE key=?",
        (KEY,),
    ).fetchone()

    if row is None:
        return None

    try:
        state = json.loads(
            row[0],
            object_pairs_hook=unique_object,
        )
    except (ValueError, TypeError) as exc:
        raise PublicationStateError(
            "Invalid publication state JSON"
        ) from exc

    require(
        isinstance(state, dict)
        and set(state) == {
            "schema_version",
            "status",
            "attempt_id",
            "updated_utc",
            "selected",
        },
        "Invalid publication state structure",
    )

    require(
        type(state["schema_version"]) is int
        and state["schema_version"] == 1,
        "Unsupported publication state schema",
    )

    require(
        state["status"] in ("pending", "complete"),
        "Unknown publication state",
    )

    require(
        isinstance(state["attempt_id"], str)
        and TOKEN.fullmatch(state["attempt_id"]) is not None,
        "Invalid publication attempt identifier",
    )

    try:
        timestamp = datetime.fromisoformat(
            state["updated_utc"]
        )
        require(
            timestamp.utcoffset() == timezone.utc.utcoffset(None),
            "Publication state timestamp must be UTC",
        )
    except (ValueError, TypeError) as exc:
        raise PublicationStateError(
            "Invalid publication state timestamp"
        ) from exc

    if state["selected"] is not None:
        validate_pointer(state["selected"])

    if state["status"] == "complete":
        require(
            state["selected"] is not None,
            "Completed state has no selected generation",
        )

    return state


def _require_durable_connection(con):

    require(
        not con.in_transaction,
        "State transition requires committed ingestion",
    )

    synchronous = con.execute(
        "PRAGMA synchronous"
    ).fetchone()[0]

    require(
        synchronous >= 2,
        "Publication state requires FULL synchronous mode",
    )


def _write(con, state):

    _require_durable_connection(con)

    with con:

        con.execute(
            """
            INSERT INTO state(key,value)
            VALUES (?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
            """,
            (
                KEY,
                json.dumps(
                    state,
                    sort_keys=True,
                    allow_nan=False,
                ),
            ),
        )

    require(
        read_publication_state(con) == state,
        "Publication state verification failed",
    )

    return state


def reconciliation_required(con, selected):

    if selected is not None:
        selected = validate_pointer(selected)

    state = read_publication_state(con)

    if state is None:
        return True

    if state["status"] == "pending":
        return True

    return state["selected"] != selected


def begin_publication(con):

    _require_durable_connection(con)

    previous = read_publication_state(con)

    state = {
        "schema_version": 1,
        "status": "pending",
        "attempt_id": uuid.uuid4().hex,
        "updated_utc": utc(),
        "selected": (
            previous["selected"]
            if previous is not None
            else None
        ),
    }

    return _write(con, state)


def complete_publication(con, attempt_id, selected):

    _require_durable_connection(con)

    state = read_publication_state(con)

    require(
        state is not None
        and state["status"] == "pending"
        and state["attempt_id"] == attempt_id,
        "No matching pending publication attempt",
    )

    selected = validate_pointer(selected)

    completed = {
        **state,
        "status": "complete",
        "updated_utc": utc(),
        "selected": selected,
    }

    return _write(con, completed)
