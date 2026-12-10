"""Validate the Euclid shortlist consumer without acquisition side effects."""

import ast
import csv
import json
import shutil
import sys

from pathlib import Path

from generation_selection import read_latest
from storage_policy import StorageRoot

work = Path(sys.argv[1])
application = Path(sys.argv[2])
source = Path(sys.argv[3]).resolve()

runs = work / "runs"

shutil.copytree(source, runs)

# Exercise the exact candidate function without importing
# or executing unrelated Euclid operational initialization.
tree = ast.parse(application.read_text())

function = next(
    node for node in tree.body
    if isinstance(node, ast.FunctionDef)
    and node.name == "select_shortlist"
)

module = ast.Module(
    body=[function],
    type_ignores=[],
)

namespace = {
    "__file__": str(application),
    "Path": Path,
    "sys": sys,
    "json": json,
    "csv": csv,
    "RUNS": runs,
}

exec(
    compile(module, str(application), "exec"),
    namespace,
)

select = namespace["select_shortlist"]

storage = StorageRoot(runs)

raw_pointer = (runs / "LATEST.json").read_bytes()
pointer = json.loads(raw_pointer)

expected = (
    runs / pointer["generation"] /
    "extragalactic/shortlist.csv"
)


print("=== AUTHORITATIVE SHORTLIST SELECTION ===")

decoy = runs / "zzzz-unselected"

shutil.copytree(
    runs / pointer["generation"],
    decoy,
)

assert select() == expected

print("PASS: Verified authoritative shortlist selected")
print("PASS: Newer unselected report ignored")


print()
print("=== MISSING SELECTION ===")

latest = runs / "LATEST.json"

latest.unlink()

try:
    select()

except RuntimeError as exc:

    assert "authoritative" in str(exc)

    print("Expected rejection:", exc)

else:

    raise AssertionError(
        "Missing selection accepted"
    )

finally:

    latest.write_bytes(raw_pointer)

print("PASS: No fallback to historical reports")


print()
print("=== CORRUPTED SHORTLIST ===")

original = expected.read_bytes()

expected.write_bytes(
    original + bytes((10,))
)

try:
    select()

except Exception as exc:

    assert "inventory mismatch" in str(exc).lower()

    print(
        "Expected rejection:",
        type(exc).__name__,
        str(exc),
    )

else:

    raise AssertionError(
        "Corrupted shortlist accepted"
    )

finally:

    expected.write_bytes(original)

assert select() == expected

print("PASS: Corrupted shortlist rejected")
print("PASS: Valid selection restored")


print()
print("=== CORRUPTED SELECTION POINTER ===")

corrupt = dict(pointer)
corrupt["manifest_sha256"] = "0" * 64

latest.write_text(json.dumps(corrupt))

try:
    select()

except Exception as exc:

    print(
        "Expected rejection:",
        type(exc).__name__,
        str(exc),
    )

else:

    raise AssertionError(
        "Corrupted pointer accepted"
    )

finally:

    latest.write_bytes(raw_pointer)

assert select() == expected

print("PASS: Incorrect manifest fingerprint rejected")
print("PASS: Verified Euclid shortlist regression")
