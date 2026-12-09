import hashlib
import json
import os
import stat
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)
from generation_selection import (
    read_latest,
    select_generation,
)
from storage_policy import StorageRoot


root = Path(sys.argv[1])
phase = int(sys.argv[2])

storage = StorageRoot(root, shared_gid=3000)

required = [
    "report.json",
    "nested/measurements.bin",
]

uid = os.geteuid()
expected_uid = 1001 if phase == 2 else 1000

assert uid == expected_uid
assert 3000 in {os.getegid(), *os.getgroups()}

# Deliberately vary the process umask.
os.umask(0o002 if phase == 2 else 0o077)

print(
    f"Identity: UID={uid}, GID={os.getegid()}, "
    f"groups={os.getgroups()}"
)


def generation_name(number):
    return f"generation-{number:03d}"


def check_permissions(path, owner, mode):
    info = path.stat()

    assert info.st_uid == owner, path
    assert info.st_gid == 3000, path
    assert stat.S_IMODE(info.st_mode) == mode, path


def check_generation(number):
    name = generation_name(number)
    directory = root / name
    owner = 1001 if number == 2 else 1000

    manifest = verify_generation(
        directory,
        required_files=required,
        expected_generation=name,
    )

    check_permissions(directory, owner, 0o2770)
    check_permissions(directory / "nested", owner, 0o2770)

    for relative in (
        "report.json",
        "nested/measurements.bin",
        "MANIFEST.json",
    ):
        check_permissions(
            directory / relative, owner, 0o660
        )

    report = json.loads(
        (directory / "report.json").read_text()
    )

    assert report == {
        "generation": number,
        "writer_uid": owner,
    }

    assert (
        directory / "nested/measurements.bin"
    ).read_bytes() == bytes([number]) * 4096

    assert manifest["provenance"]["writer_uid"] == owner

    print(f"PASS: Verified {name}, owner={owner}, group=3000")

    return hashlib.sha256(
        (directory / "MANIFEST.json").read_bytes()
    ).hexdigest()


previous = None if phase == 1 else generation_name(phase - 1)

pointer = read_latest(
    storage,
    required_files=required,
)

if phase == 1:
    assert pointer is None
else:
    assert pointer["generation"] == previous

    previous_owner = 1001 if phase == 3 else 1000

    check_permissions(
        root / "LATEST.json", previous_owner, 0o660
    )

    check_permissions(
        root / "shared-status.json", previous_owner, 0o660
    )

    assert json.loads(
        (root / "shared-status.json").read_text()
    ) == {
        "phase": phase - 1,
        "writer_uid": previous_owner,
    }

preserved = {
    number: check_generation(number)
    for number in range(1, phase)
}


def builder(stage):
    assert stat.S_IMODE(stage.stat().st_mode) == 0o2700
    assert stage.stat().st_gid == 3000

    (stage / "nested").mkdir()

    (stage / "report.json").write_text(
        json.dumps({
            "generation": phase,
            "writer_uid": uid,
        })
    )

    (stage / "nested/measurements.bin").write_bytes(
        bytes([phase]) * 4096
    )


def validator(stage):
    report = json.loads(
        (stage / "report.json").read_text()
    )

    assert report["generation"] == phase
    assert report["writer_uid"] == uid

    assert (
        stage / "nested/measurements.bin"
    ).read_bytes() == bytes([phase]) * 4096


name = generation_name(phase)

publish_verified_generation(
    storage,
    name,
    builder,
    required_files=required,
    provenance={
        "application": "cross-uid-publication-probe",
        "writer_uid": uid,
    },
    validator=validator,
)

digest = check_generation(phase)

selected = select_generation(
    storage,
    name,
    required_files=required,
    expected_current=previous,
)

assert selected["manifest_sha256"] == digest

assert read_latest(
    storage,
    required_files=required,
) == selected

check_permissions(
    root / "LATEST.json", uid, 0o660
)

print("PASS: Authoritative generation selected")

storage.publish_text(
    "shared-status.json",
    json.dumps({
        "phase": phase,
        "writer_uid": uid,
    }) + "\n",
)

check_permissions(
    root / "shared-status.json", uid, 0o660
)

print("PASS: Atomic shared-file publication")

for number, old_digest in preserved.items():
    assert check_generation(number) == old_digest

assert not list(root.glob(".generation-*"))
assert not list(root.glob(".publish-*"))

print("PASS: Previous generations preserved")
print("PASS: No residual staging objects")
print(f"PASS: Cross-UID phase {phase}")
