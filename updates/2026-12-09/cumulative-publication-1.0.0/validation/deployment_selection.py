"""Offline deployment selection and authorization acceptance."""

import importlib.util
import sys

from pathlib import Path


root = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location(
    "selection",
    root / "select-candidate.py",
)

s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

repo = Path(sys.argv[1])
parent = Path(sys.argv[2])
revision = sys.argv[3]


def operation(action, **kwargs):

    return s.operate(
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

        print("PASS:", label, "-", str(exc))

    else:

        raise AssertionError(
            "Unexpected successful operation: " + label
        )


print("=== UNSELECTED DEPLOYMENT ===")

reject(
    lambda: operation("check"),
    "No deployment selected",
    "Unselected runtime rejected",
)

print()
print("=== SELECT VERIFIED DEPLOYMENT ===")

first = operation(
    "select",
    revision=revision,
    expected=None,
)

assert first["authorized"] is False
assert operation("check") == first

print("PASS: Verified deployment selected")
print("PASS: Selection grants no authorization")

reject(
    lambda: operation("check-authorized"),
    "Activation is not authorized",
    "Unauthorized execution rejected",
)

print()
print("=== REJECT STALE SELECTION ===")

reject(
    lambda: operation(
        "select",
        revision=revision,
        expected="0" * 32,
    ),
    "Selection changed",
    "Stale selection rejected",
)

assert operation("check") == first

print()
print("=== EXPLICIT REVISION AUTHORIZATION ===")

reject(
    lambda: operation(
        "authorize",
        revision="0" * 40,
        expected=first["selection_id"],
    ),
    "Authorization revision mismatch",
    "Wrong revision authorization rejected",
)

authorized = operation(
    "authorize",
    revision=revision,
    expected=first["selection_id"],
)

assert authorized["authorized"] is True

assert operation("check-authorized") == authorized

print("PASS: Exact revision authorized")

print()
print("=== RESELECTION INVALIDATES AUTHORIZATION ===")

second = operation(
    "select",
    revision=revision,
    expected=first["selection_id"],
)

assert second["authorized"] is False

assert (
    second["selection_id"]
    != first["selection_id"]
)

reject(
    lambda: operation(
        "authorize",
        revision=revision,
        expected=first["selection_id"],
    ),
    "Selection changed",
    "Previous authorization identity rejected",
)

reject(
    lambda: operation("check-authorized"),
    "Activation is not authorized",
    "Reselected runtime requires new authorization",
)

print()
print("=== EXPLICIT REVOCATION ===")

operation(
    "authorize",
    revision=revision,
    expected=second["selection_id"],
)

revoked = operation(
    "revoke",
    expected=second["selection_id"],
)

assert revoked["authorized"] is False

reject(
    lambda: operation("check-authorized"),
    "Activation is not authorized",
    "Revoked authorization rejected",
)

print()
print("=== REJECT MODIFIED RUNTIME ===")

artifact = (
    parent
    / ("rubin-" + revision)
    / "deploy/collectors/acquire.py"
)

original = artifact.read_bytes()

try:

    artifact.write_bytes(
        original + b"\n# Synthetic corruption\n"
    )

    reject(
        lambda: operation("check"),
        "Runtime fingerprint mismatch",
        "Modified runtime rejected",
    )

    reject(
        lambda: operation(
            "authorize",
            revision=revision,
            expected=second["selection_id"],
        ),
        "Runtime fingerprint mismatch",
        "Modified runtime cannot be authorized",
    )

finally:

    artifact.write_bytes(original)

assert operation("check") == revoked

assert not list(parent.glob(".selection-*.tmp"))

print("PASS: Original runtime restored")
print("PASS: No incomplete selection files")
print("PASS: Final authorization remains revoked")

print()
print("PASS: Deployment selection acceptance")
