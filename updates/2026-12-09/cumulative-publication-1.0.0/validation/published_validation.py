"""Validate scientific products across the publication lifecycle."""

import json
import shutil
import sys

from pathlib import Path

from cumulative_validation import (
    REQUIRED_FILES,
    ScientificValidationError,
    validate_cumulative_generation,
    validate_selected_cumulative_generation,
)

from generation_selection import read_latest
from storage_policy import StorageRoot


work = Path(sys.argv[1]).resolve()
source = Path(sys.argv[2]).resolve()

runs = work / "runs"

shutil.copytree(source, runs)

storage = StorageRoot(runs)

pointer = read_latest(
    storage,
    required_files=REQUIRED_FILES,
)

assert pointer is not None

generation = runs / pointer["generation"]

print("=== VALID PUBLISHED GENERATION ===")

result = validate_selected_cumulative_generation(storage)

assert result["selected_generation"] == pointer

print(json.dumps(result, indent=2))

print("PASS: Verified published scientific generation")


print()
print("=== CONSTRUCTION CONTEXT REJECTS MANIFEST ===")

try:
    validate_cumulative_generation(generation)

except ScientificValidationError as exc:

    assert "Unexpected manifest" in str(exc)

    print("Expected rejection:", exc)

else:

    raise AssertionError(
        "Published generation accepted in construction context"
    )


print()
print("=== VALID PRE-MANIFEST CONSTRUCTION ===")

construction = work / "construction"

shutil.copytree(generation, construction)

(construction / "MANIFEST.json").unlink()

validated = validate_cumulative_generation(construction)

assert validated == result["scientific_validation"]

print("PASS: Construction validation remains compatible")


print()
print("=== UNTRACKED SCIENTIFIC ARTIFACT REJECTION ===")

extra = construction / "unexpected.json"
extra.write_text("{}")

try:
    validate_cumulative_generation(construction)

except ScientificValidationError as exc:

    assert "Relocation inventory mismatch" in str(exc)

    print("Expected rejection:", exc)

else:

    raise AssertionError(
        "Unexpected scientific artifact accepted"
    )

extra.unlink()


print()
print("=== PUBLISHED MANIFEST REQUIRED ===")

manifest = generation / "MANIFEST.json"
original = manifest.read_bytes()

manifest.unlink()

try:
    validate_cumulative_generation(
        generation,
        published=True,
    )

except ScientificValidationError as exc:

    assert "manifest absent" in str(exc)

    print("Expected rejection:", exc)

else:

    raise AssertionError(
        "Missing published manifest accepted"
    )

finally:

    manifest.write_bytes(original)


print()
print("=== CORRUPTED MANIFEST REJECTION ===")

manifest.write_bytes(original + bytes((10,)))

try:
    validate_selected_cumulative_generation(storage)

except Exception as exc:

    print(
        "Expected rejection:",
        type(exc).__name__,
        str(exc),
    )

else:

    raise AssertionError(
        "Corrupted manifest accepted"
    )

finally:

    manifest.write_bytes(original)


print()
print("=== CORRUPTED SCIENTIFIC PRODUCT REJECTION ===")

report = generation / "report.json"
original = report.read_bytes()

report.write_bytes(original + bytes((10,)))

try:
    validate_selected_cumulative_generation(storage)

except Exception as exc:

    print(
        "Expected rejection:",
        type(exc).__name__,
        str(exc),
    )

else:

    raise AssertionError(
        "Corrupted scientific product accepted"
    )

finally:

    report.write_bytes(original)

assert validate_selected_cumulative_generation(
    storage
) == result

print("PASS: Valid generation restored")
print("PASS: Publication lifecycle regression")
