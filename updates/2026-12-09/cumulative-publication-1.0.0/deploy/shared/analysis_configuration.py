"""Fingerprint the inputs governing cumulative analysis."""

import hashlib
import json
import os
import stat

from pathlib import Path


def digest(content):
    return hashlib.sha256(content).hexdigest()


def capture_fields(path):
    """Read one stable version of the configured field definitions."""

    path = Path(path).resolve()

    if not path.is_file():
        raise ValueError("Missing analytical fields configuration")

    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())

        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Invalid analytical fields configuration")

        content = stream.read()
        after = os.fstat(stream.fileno())

    def identity(info):
        return (
            info.st_dev,
            info.st_ino,
            info.st_size,
            info.st_mtime_ns,
            info.st_ctime_ns,
        )

    if (
        identity(before) != identity(after)
        or identity(after) != identity(path.stat())
        or len(content) != after.st_size
    ):
        raise RuntimeError("Fields configuration changed during capture")

    return content


def write_fields_snapshot(directory, content):
    """Write captured field bytes into a private analytical workspace."""

    directory = Path(directory)

    info = directory.lstat()

    if (
        directory.resolve() != directory
        or not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_mode & 0o077
    ):
        raise PermissionError("Private configuration workspace required")

    destination = directory / "fields.json"

    fd = os.open(
        destination,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o400,
    )

    with os.fdopen(fd, "wb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())

    destination.chmod(0o400)

    if destination.read_bytes() != content:
        raise RuntimeError("Configuration snapshot verification failed")

    return destination


def analysis_configuration(args, deployment, *, fields_bytes=None):

    deployment = Path(deployment).resolve()

    if fields_bytes is None:
        fields_bytes = capture_fields(args.fields)

    if not isinstance(fields_bytes, bytes):
        raise TypeError("Captured fields must be bytes")

    implementation = {}

    for path in sorted(deployment.rglob("*.py")):

        if path.name.startswith("test-"):
            continue

        if path.is_symlink() or not path.is_file():
            raise ValueError(
                f"Invalid implementation file: {path}"
            )

        relative = path.relative_to(deployment).as_posix()

        implementation[relative] = digest(
            path.read_bytes()
        )

    if not implementation:
        raise ValueError("Empty scientific implementation")

    inputs = {
        "schema_version": 1,
        "analysis_days": args.days,
        "offline": bool(args.offline),
        "fields_sha256": digest(fields_bytes),
        "extra_input_roots": sorted({
            str(Path(path).resolve())
            for path in args.extra_input
        }),
        "implementation_sha256": implementation,
    }

    encoded = json.dumps(
        inputs,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    return {
        "sha256": digest(encoded),
        "inputs": inputs,
    }
