import hashlib
import json
import os
import select
import signal
import sys
import traceback

from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import atomic_generation

from generation_manifest import (
    publish_verified_generation,
    verify_generation,
)
from generation_selection import (
    read_latest,
    recovery_inventory,
    select_generation,
)
from storage_policy import StorageRoot


root = Path(sys.argv[1])
phase = int(sys.argv[2])
storage = StorageRoot(root, shared_gid=3000)
required = ["report.json", "measurements.bin"]

assert os.geteuid() == (1001 if phase == 2 else 1000)

os.umask(0o077)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(stage, number):
    assert json.loads(
        (stage / "report.json").read_text()
    ) == {"generation": number}

    assert (
        stage / "measurements.bin"
    ).read_bytes() == bytes([number]) * 4096


def publish(name, number, pause=None):
    def builder(stage):
        (stage / "report.json").write_text(
            json.dumps({"generation": number})
        )

        if pause is not None:
            pause()

        (stage / "measurements.bin").write_bytes(
            bytes([number]) * 4096
        )

    return publish_verified_generation(
        storage,
        name,
        builder,
        required_files=required,
        provenance={
            "application": "interruption-probe",
            "writer_uid": os.geteuid(),
        },
        validator=lambda stage: validate(stage, number),
    )


def verify(name, number):
    directory = root / name

    verify_generation(
        directory,
        required_files=required,
        expected_generation=name,
    )

    validate(directory, number)

    return digest(directory / "MANIFEST.json")


def latest():
    return read_latest(
        storage,
        required_files=required,
    )


def choose(name, previous):
    return select_generation(
        storage,
        name,
        required_files=required,
        expected_current=previous,
    )


def interrupt(action):
    """Kill only the test child at an explicit readiness barrier."""

    reader, writer = os.pipe()
    pid = os.fork()

    if pid == 0:
        os.close(reader)

        def pause():
            os.write(writer, b"R")
            while True:
                signal.pause()

        try:
            action(pause)
        except BaseException:
            traceback.print_exc()
            os._exit(2)

        os._exit(3)

    os.close(writer)

    try:
        ready, _, _ = select.select(
            [reader], [], [], 20
        )

        assert ready, "Child readiness timeout"
        assert os.read(reader, 1) == b"R"

    finally:
        os.close(reader)

        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

        _, status = os.waitpid(pid, 0)

    assert os.WIFSIGNALED(status)
    assert os.WTERMSIG(status) == signal.SIGKILL


if phase == 1:

    print("=== ESTABLISH VERIFIED BASELINE ===")

    publish("generation-001", 1)
    choose("generation-001", None)

    baseline = verify("generation-001", 1)

    storage.publish_text(
        "baseline.sha256", baseline + "\n"
    )

    storage.publish_text(
        "status.txt", "previous complete publication\n"
    )

    pointer_before = (root / "LATEST.json").read_bytes()
    status_before = (root / "status.txt").read_bytes()

    print("PASS: Baseline established")

    print("\n=== INTERRUPTED FILE WRITER ===")

    def file_action(pause):
        def writer(stream):
            stream.write(b"incomplete replacement")
            stream.flush()
            pause()

        storage.publish_file("status.txt", writer)

    interrupt(file_action)

    assert (root / "status.txt").read_bytes() == status_before
    assert len(list(root.glob(".publish-*.tmp"))) == 1

    print("PASS: Previous file preserved")

    print("\n=== INTERRUPTED GENERATION BUILDER ===")

    interrupt(
        lambda pause: publish(
            "generation-002", 2, pause
        )
    )

    assert not (root / "generation-002").exists()
    assert len(list(root.glob(".generation-*"))) == 1

    assert (
        root / "LATEST.json"
    ).read_bytes() == pointer_before

    print("PASS: Incomplete generation unpublished")
    print("PASS: Authoritative pointer unchanged")

    print("\n=== INTERRUPTED AFTER ATOMIC RENAME ===")

    def rename_action(pause):
        original = atomic_generation._rename_noreplace

        def rename_then_pause(*args, **kwargs):
            original(*args, **kwargs)
            pause()

        atomic_generation._rename_noreplace = rename_then_pause

        publish("generation-003", 3)

    interrupt(rename_action)

    verify("generation-003", 3)

    assert (
        root / "LATEST.json"
    ).read_bytes() == pointer_before

    assert verify("generation-001", 1) == baseline

    print("PASS: Renamed generation complete and verifiable")
    print("PASS: Unselected generation remains non-authoritative")
    print("PASS: Previous generation preserved")

    inventory = recovery_inventory(storage)

    names = {item["name"] for item in inventory}

    expected = {
        path.name
        for pattern in (".publish-*.tmp", ".generation-*")
        for path in root.glob(pattern)
    }

    assert len(expected) == 2
    assert expected.issubset(names)

    storage.publish_text(
        "abandoned.json",
        json.dumps(sorted(expected)) + "\n",
    )

    print("PASS: Abandoned staging objects inventoried")
    print("PASS: No automatic cleanup performed")

elif phase == 2:

    print("=== CROSS-UID RECOVERY ===")

    assert latest()["generation"] == "generation-001"

    baseline = (root / "baseline.sha256").read_text().strip()
    assert verify("generation-001", 1) == baseline

    abandoned = json.loads(
        (root / "abandoned.json").read_text()
    )

    for name in abandoned:
        assert (root / name).exists()

    print("PASS: Previous Kubuntu generation verified")

    # The interrupted builder never published generation-002.
    # Retry that identifier using the second identity.

    publish("generation-002", 2)
    verify("generation-002", 2)

    choose("generation-002", "generation-001")

    assert latest()["generation"] == "generation-002"

    print("PASS: Interrupted generation successfully retried")

    # Generation-003 was renamed before the first process
    # was killed. Verify it and synchronize its parent
    # before allowing it to become authoritative.

    recovered_digest = verify("generation-003", 3)

    parent_fd = os.open(
        root,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
    )

    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)

    pointer = choose(
        "generation-003", "generation-002"
    )

    assert pointer["manifest_sha256"] == recovered_digest

    assert latest() == pointer

    print("PASS: Recovered generation verified and synchronized")
    print("PASS: Recovered generation selected")

    storage.publish_text(
        "status.txt", "recovered complete publication\n"
    )

    assert (
        root / "status.txt"
    ).stat().st_uid == 1001

    for name in abandoned:
        assert (root / name).exists()

    assert verify("generation-001", 1) == baseline

    print("PASS: Cross-UID atomic file recovery")
    print("PASS: Abandoned staging evidence preserved")

elif phase == 3:

    print("=== FINAL KUBUNTU VERIFICATION ===")

    baseline = (root / "baseline.sha256").read_text().strip()

    assert verify("generation-001", 1) == baseline
    verify("generation-002", 2)
    recovered_digest = verify("generation-003", 3)

    pointer = latest()

    assert pointer["generation"] == "generation-003"
    assert pointer["manifest_sha256"] == recovered_digest

    assert (root / "LATEST.json").stat().st_uid == 1001

    assert (
        root / "status.txt"
    ).read_text() == "recovered complete publication\n"

    assert (
        root / "generation-002"
    ).stat().st_uid == 1001

    abandoned = json.loads(
        (root / "abandoned.json").read_text()
    )

    for name in abandoned:
        assert (root / name).exists()

    print("PASS: All three complete generations verified")
    print("PASS: Cross-UID recovery pointer verified")
    print("PASS: Original generation unchanged")
    print("PASS: Interrupted staging evidence retained")

else:
    raise ValueError("Invalid probe phase")

print(f"PASS: Phase {phase}")
