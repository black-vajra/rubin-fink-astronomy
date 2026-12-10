"""Destination inheritance and invalid source regression tests."""

import hashlib
import os
import stat
import sys
import tempfile

from pathlib import Path

from private_product_copy import (
    ProductCopyError,
    copy_private_products,
)


local = Path(sys.argv[1])
shared = Path(sys.argv[2])

source = local / "copy-source"
source.mkdir(mode=0o700)

nested = source / "nested"
nested.mkdir(mode=0o700)

(nested / "measurements.avro").write_bytes(b"synthetic-data")
(source / "report.json").write_text("{}\n")


def hashes(root):
    return {
        path.relative_to(root).as_posix():
        hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file()
    }


before = hashes(source)

for parent, gid, mode in (
    (local, None, 0o700),
    (shared, 3000, 0o2700),
):

    stage = parent / "copy-stage"
    stage.mkdir(mode=0o700)
    stage.chmod(mode)

    copy_private_products(
        source,
        stage,
        shared_gid=gid,
    )

    assert hashes(stage) == before

    for path in (stage, *stage.rglob("*")):

        info = path.lstat()

        expected = (
            mode if path.is_dir() else 0o600
        )

        assert stat.S_IMODE(info.st_mode) == expected

        if gid is not None:
            assert info.st_gid == gid

    # Test creation after transfer, when the old copytree
    # implementation had already removed setgid.
    for directory in (stage, stage / "nested"):

        probe = directory / "creation-probe"

        fd = os.open(
            probe,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )

        os.close(fd)

        if gid is not None:
            assert probe.stat().st_gid == gid

        probe.unlink()

    print("PASS: Content-only copy:", parent)
    print("PASS: Destination modes and group inheritance")


def reject(label, mutate):

    with tempfile.TemporaryDirectory(
        prefix="copy-negative-",
        dir=local,
    ) as temporary:

        root = Path(temporary)

        src = root / "source"
        src.mkdir(mode=0o700)

        dst = root / "stage"
        dst.mkdir(mode=0o700)

        (src / "report.json").write_text("{}")

        mutate(src)

        try:
            copy_private_products(src, dst)

        except ProductCopyError as exc:

            assert not list(dst.iterdir())

            print("PASS:", label, "-", exc)

        else:
            raise AssertionError(
                f"Invalid source accepted: {label}"
            )


reject(
    "Symbolic link rejected",
    lambda src: (src / "alias").symlink_to(
        src / "report.json"
    ),
)

reject(
    "Hard link rejected",
    lambda src: (src / "alias").hardlink_to(
        src / "report.json"
    ),
)

reject(
    "FIFO rejected",
    lambda src: os.mkfifo(src / "fifo", 0o600),
)

reject(
    "Nonprivate source rejected",
    lambda src: (src / "report.json").chmod(0o660),
)

assert hashes(source) == before

print("PASS: Original product contents unchanged")
