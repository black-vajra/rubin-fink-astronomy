"""Transactional selection of verified Rubin deployments.

Selection never starts services or authorizes execution.
Authorization is a separate explicit operation.
"""

import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
import secrets
import stat

from contextlib import contextmanager
from pathlib import Path


spec = importlib.util.spec_from_file_location(
    "candidate_deployment",
    Path(__file__).resolve().with_name(
        "deploy-candidate.py"
    ),
)

deployment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deployment)

require = deployment.require

STATE = "SELECTION.json"


def private_read(path):

    fd = os.open(
        path,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as stream:

        info = os.fstat(stream.fileno())

        require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.geteuid()
            and info.st_nlink == 1
            and stat.S_IMODE(info.st_mode) == 0o600,
            f"Invalid private state file: {path}",
        )

        content = stream.read(1024 * 1024 + 1)

        require(
            len(content) <= 1024 * 1024,
            "Selection state exceeds size limit",
        )

    return content


@contextmanager
def locked(parent):

    deployment.private_directory(parent)

    fd = os.open(
        parent / ".selection.lock",
        os.O_CREAT
        | os.O_RDWR
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
        0o600,
    )

    try:

        info = os.fstat(fd)

        require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.geteuid()
            and info.st_nlink == 1
            and stat.S_IMODE(info.st_mode) == 0o600,
            "Invalid selection lock",
        )

        fcntl.flock(fd, fcntl.LOCK_EX)

        yield

    finally:

        os.close(fd)


def read_state(parent):

    try:

        raw = private_read(parent / STATE)

    except FileNotFoundError:

        return None

    state = json.loads(raw)

    require(
        set(state) == {
            "schema_version",
            "selection_id",
            "selected",
            "authorized",
        },
        "Invalid selection state fields",
    )

    require(
        state["schema_version"] == 1
        and type(state["authorized"]) is bool,
        "Invalid selection state",
    )

    require(
        isinstance(state["selection_id"], str)
        and len(state["selection_id"]) == 32
        and all(
            c in "0123456789abcdef"
            for c in state["selection_id"]
        ),
        "Invalid selection identity",
    )

    return state


def write_state(parent, state):

    temporary = parent / (
        ".selection-" + secrets.token_hex(16) + ".tmp"
    )

    try:

        with temporary.open("xb") as stream:

            os.fchmod(stream.fileno(), 0o600)

            stream.write(
                (
                    json.dumps(
                        state,
                        indent=2,
                        sort_keys=True,
                    ) + "\n"
                ).encode()
            )

            stream.flush()
            os.fsync(stream.fileno())

        os.replace(
            temporary,
            parent / STATE,
        )

        fd = os.open(
            parent,
            os.O_RDONLY | os.O_DIRECTORY,
        )

        try:

            os.fsync(fd)

        finally:

            os.close(fd)

    finally:

        if temporary.exists():
            temporary.unlink()


def verify_revision(repo, parent, revision):

    runtime, checkpoint = (
        deployment.revision_inventory(repo, revision)
    )

    root = parent / ("rubin-" + revision)

    deployment.verify_deployment(
        root,
        revision,
        runtime,
        checkpoint,
    )

    receipt = private_read(
        root / "DEPLOYMENT.json"
    )

    return {
        "revision": revision,
        "checkpoint_sha256": checkpoint,
        "deployment_sha256":
            hashlib.sha256(receipt).hexdigest(),
    }


def verify_selected(repo, parent, state):

    require(
        state is not None,
        "No deployment selected",
    )

    actual = verify_revision(
        repo,
        parent,
        state["selected"]["revision"],
    )

    require(
        actual == state["selected"],
        "Selected deployment fingerprint mismatch",
    )

    return state


def operate(
    repo,
    parent,
    action,
    *,
    revision=None,
    expected=None,
):

    repo = deployment.canonical_directory(repo)
    parent = deployment.canonical_directory(parent)

    with locked(parent):

        state = read_state(parent)

        current = (
            None if state is None
            else state["selection_id"]
        )

        if action in {
            "select", "authorize", "revoke"
        }:

            require(
                expected == current,
                "Selection changed; operation refused",
            )

        if action == "select":

            selected = verify_revision(
                repo, parent, revision
            )

            state = {
                "schema_version": 1,
                "selection_id": secrets.token_hex(16),
                "selected": selected,
                "authorized": False,
            }

            write_state(parent, state)

        elif action == "authorize":

            verify_selected(repo, parent, state)

            require(
                revision == state["selected"]["revision"],
                "Authorization revision mismatch",
            )

            state["authorized"] = True

            write_state(parent, state)

        elif action == "revoke":

            require(
                state is not None,
                "No deployment selected",
            )

            state["authorized"] = False

            write_state(parent, state)

        elif action == "check":

            verify_selected(repo, parent, state)

        elif action == "check-authorized":

            verify_selected(repo, parent, state)

            require(
                state["authorized"] is True,
                "Activation is not authorized",
            )

        else:

            raise ValueError("Unknown selection action")

        return state


def main():

    os.umask(0o077)

    parser = argparse.ArgumentParser(
        description=__doc__,
    )

    parser.add_argument(
        "action",
        choices=(
            "select",
            "authorize",
            "revoke",
            "check",
            "check-authorized",
        ),
    )

    parser.add_argument(
        "--repository",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--destination-parent",
        required=True,
        type=Path,
    )

    parser.add_argument("--revision")
    parser.add_argument("--expected-selection")

    args = parser.parse_args()

    print(
        json.dumps(
            operate(
                args.repository,
                args.destination_parent,
                args.action,
                revision=args.revision,
                expected=args.expected_selection,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
