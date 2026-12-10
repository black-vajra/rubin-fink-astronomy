"""Verify that review exports consume only authoritative generations."""

import hashlib
import json
import shutil
import subprocess
import sys
import tarfile

from pathlib import Path

from cumulative_validation import REQUIRED_FILES
from generation_selection import read_latest
from storage_policy import StorageRoot

work = Path(sys.argv[1])
application = Path(sys.argv[2])
source = Path(sys.argv[3]).resolve()

home = work / "synthetic-home"
runs = home / "rubin-live/cumulative/runs"

runs.parent.mkdir(
    parents=True,
    mode=0o700,
)

shutil.copytree(source, runs)

storage = StorageRoot(runs)

pointer = read_latest(
    storage,
    required_files=REQUIRED_FILES,
)

assert pointer is not None

generation = runs / pointer["generation"]

command = [
    sys.executable,
    "-B",
    str(application),
    "--home", str(home),
    "--export-review",
]


def invoke():

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )

    print(result.stdout, end="")
    print(result.stderr, end="")

    return result.returncode


print("=== AUTHORITATIVE SELECTION VERSUS NEWEST DIRECTORY ===")

decoy = runs / "zzzz-unselected"
decoy.mkdir(mode=0o700)

(decoy / "index.html").write_text(
    "UNSELECTED DECOY REPORT"
)

(decoy / "report.json").write_text(
    '{"status":"LOCAL REPORTS COMPLETE"}'
)

assert invoke() == 0

archives = list(
    (home / "Downloads").glob("*.tar.gz")
)

assert len(archives) == 1

archive = archives[0]

assert archive.name == (
    "rubin-cumulative-review-" +
    pointer["generation"] +
    ".tar.gz"
)

with tarfile.open(archive, "r:gz") as bundle:

    receipt = json.load(
        bundle.extractfile("REVIEW-EXPORT.json")
    )

    assert receipt["selected_generation"] == pointer
    assert receipt["complete_generation"] is False

    original_manifest = bundle.extractfile(
        "SOURCE-MANIFEST.json"
    ).read()

    assert hashlib.sha256(
        original_manifest
    ).hexdigest() == pointer["manifest_sha256"]

    for name in ("report.json", "index.html"):

        assert bundle.extractfile(name).read() == (
            generation / name
        ).read_bytes()

assert archive.stat().st_mode & 0o777 == 0o600

print("PASS: Unselected newer directory ignored")
print("PASS: Exported report matches authoritative generation")
print("PASS: Source manifest fingerprint reconciled")
print("PASS: Review subset explicitly identified")
print("PASS: Export permissions are private")

archive_digest = hashlib.sha256(
    archive.read_bytes()
).hexdigest()


print()
print("=== MISSING AUTHORITATIVE POINTER ===")

latest = runs / "LATEST.json"

pointer_bytes = latest.read_bytes()

latest.unlink()

assert invoke() != 0

assert hashlib.sha256(
    archive.read_bytes()
).hexdigest() == archive_digest

latest.write_bytes(pointer_bytes)

print("PASS: No fallback to historical or unselected reports")
print("PASS: Existing export preserved")


print()
print("=== CORRUPTED SELECTED GENERATION ===")

report = generation / "report.json"
original_report = report.read_bytes()

report.write_bytes(
    original_report + b"\n"
)

assert invoke() != 0

assert hashlib.sha256(
    archive.read_bytes()
).hexdigest() == archive_digest

report.write_bytes(original_report)

assert read_latest(
    storage,
    required_files=REQUIRED_FILES,
) == pointer

assert not list(
    (home / "Downloads").glob(".rubin-review-*")
)

print("PASS: Modified scientific artifact rejected")
print("PASS: Prior export preserved")
print("PASS: No incomplete export archives")
print("PASS: Verified review-export regression")
