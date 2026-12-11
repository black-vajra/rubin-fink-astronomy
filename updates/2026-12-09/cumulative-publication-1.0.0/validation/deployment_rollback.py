"""Offline two-version deployment selection and rollback."""

import importlib.util
import json
import sys

from pathlib import Path
from unittest.mock import patch


root = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location(
    "candidate_launcher",
    root / "launch-candidate.py",
)

launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)

selection = launcher.selection

repo = Path(sys.argv[1])
parent = Path(sys.argv[2])
work = Path(sys.argv[3])

old_revision = sys.argv[4]
new_revision = sys.argv[5]


def operation(action, **kwargs):

    return selection.operate(
        repo,
        parent,
        action,
        **kwargs,
    )


def reject(action, expected, label):

    try:

        action()

    except RuntimeError as exc:

        assert expected in str(exc), str(exc)

        print("PASS:", label)

    else:

        raise AssertionError(
            "Unexpected successful operation: " + label
        )


def select(revision, previous):

    result = operation(
        "select",
        revision=revision,
        expected=previous["selection_id"],
    )

    assert result["selected"]["revision"] == revision
    assert result["authorized"] is False

    assert (
        result["selection_id"]
        != previous["selection_id"]
    )

    return result


def authorize(state):

    result = operation(
        "authorize",
        revision=state["selected"]["revision"],
        expected=state["selection_id"],
    )

    assert result["authorized"] is True

    return result


def verify_contracts(revision):

    # Both versions contain these application profiles.
    for profile in (
        "cumulative",
        "euclid",
        "euclid-report",
    ):

        contract = launcher.launch_contract(
            repo,
            parent,
            profile,
        )

        assert contract["revision"] == revision

        assert Path(
            contract["entry_point"]
        ).is_relative_to(
            parent / ("rubin-" + revision)
        )

        print("PASS:", profile, revision[:12])


initial = operation("check")

assert initial["selected"]["revision"] == new_revision
assert initial["authorized"] is False

history = [initial]

try:

    print("=== AUTHORIZE CURRENT PRIVATE DEPLOYMENT ===")

    current = authorize(initial)
    history.append(current)

    assert operation("check-authorized") == current

    print("PASS: Version B authorization")

    print()
    print("=== ROLLBACK TO VERSION A ===")

    rollback = select(old_revision, current)
    history.append(rollback)

    assert rollback["authorized"] is False

    reject(
        lambda: operation("check-authorized"),
        "Activation is not authorized",
        "Rollback invalidated previous authorization",
    )

    reject(
        lambda: operation(
            "authorize",
            revision=new_revision,
            expected=current["selection_id"],
        ),
        "Selection changed",
        "Stale Version B authorization rejected",
    )

    verify_contracts(old_revision)

    print()
    print("=== VERIFY UNSUPPORTED OLD PROFILES ===")

    for profile in ("general", "quasar"):

        reject(
            lambda: launcher.launch_contract(
                repo, parent, profile
            ),
            "Selected entry point unavailable",
            profile + " absent from Version A",
        )

    print()
    print("=== AUTHORIZE VERSION A ===")

    old_authorized = authorize(rollback)
    history.append(old_authorized)

    assert (
        operation("check-authorized")
        == old_authorized
    )

    print("PASS: Version A separately authorized")

    print()
    print("=== FORWARD SELECTION TO VERSION B ===")

    forward = select(new_revision, old_authorized)
    history.append(forward)

    assert forward["authorized"] is False

    reject(
        lambda: operation("check-authorized"),
        "Activation is not authorized",
        "Forward selection invalidated old authorization",
    )

    verify_contracts(new_revision)

    for profile in ("general", "quasar"):

        contract = launcher.launch_contract(
            repo, parent, profile
        )

        assert contract["revision"] == new_revision

        print("PASS:", profile, "available in Version B")

    print()
    print("=== REJECT CORRUPTED ROLLBACK TARGET ===")

    artifact = (
        parent
        / ("rubin-" + old_revision)
        / "deploy/euclid/euclid_daily.py"
    )

    original = artifact.read_bytes()

    try:

        artifact.write_bytes(
            original + b"\n# Synthetic corruption\n"
        )

        reject(
            lambda: operation(
                "select",
                revision=old_revision,
                expected=forward["selection_id"],
            ),
            "Runtime fingerprint mismatch",
            "Corrupted rollback target rejected",
        )

        assert operation("check") == forward

    finally:

        artifact.write_bytes(original)

    print("PASS: Failed rollback preserved selection")

    print()
    print("=== VERIFY EXECUTION REMAINS BLOCKED ===")

    for profile in launcher.PROFILES:

        with patch.object(
            launcher.os, "execve"
        ) as execute:

            reject(
                lambda: launcher.execute_selected(
                    repo, parent, profile
                ),
                "Activation is not authorized",
                profile + " unauthorized execution",
            )

            execute.assert_not_called()

    print("PASS: No execution performed")

finally:

    # Fail closed even if an acceptance assertion fails.
    state = operation("check")

    if state["authorized"]:

        state = operation(
            "revoke",
            expected=state["selection_id"],
        )

    if state["selected"]["revision"] != new_revision:

        state = select(new_revision, state)


final = operation("check")

assert final["selected"]["revision"] == new_revision
assert final["authorized"] is False

assert not list(
    parent.glob(".selection-*.tmp")
)

receipt = {
    "schema_version": 1,
    "status": "PASS",
    "previous_revision": old_revision,
    "current_revision": new_revision,
    "history": history,
    "final_selection": final,
    "operational_execution": False,
    "scientific_database_rollback": False,
}

(work / "ROLLBACK-ACCEPTANCE.json").write_text(
    json.dumps(
        receipt,
        indent=2,
        sort_keys=True,
    ) + "\n"
)

print()
print("PASS: Two-version rollback acceptance")
print("PASS: Forward selection acceptance")
print("PASS: Current version selected")
print("PASS: Final authorization remains revoked")
