"""Atomic, non-replacing persistence of individual Rubin alerts."""

import hashlib
import io
import os
import secrets
import stat

from pathlib import Path

from fastavro import reader, writer

from rubin_identity import normalize_identifier
from atomic_generation import _rename_noreplace


class AlertPersistenceError(RuntimeError):
    """Alert cannot be safely persisted."""


def require(condition, message):

    if not condition:
        raise AlertPersistenceError(message)


def encode_alert(alert, schema):

    output = io.BytesIO()

    # Fixed synchronization marker removes the random
    # container identifier from duplicate comparison.
    writer(
        output,
        schema,
        [alert],
        codec="null",
        sync_marker=b"\x00" * 16,
    )

    return output.getvalue()


def normalize_record(value):

    # Avro records are serialized in schema field order.
    # Sorting dictionaries also normalizes unordered maps.

    if isinstance(value, dict):

        return {
            key: normalize_record(value[key])
            for key in sorted(value)
        }

    if isinstance(value, list):

        return [
            normalize_record(item)
            for item in value
        ]

    if isinstance(value, tuple):

        return tuple(
            normalize_record(item)
            for item in value
        )

    return value


def canonical_alert(alert, schema):

    return encode_alert(
        normalize_record(alert),
        schema,
    )


def decode_single(content):

    source = reader(io.BytesIO(content))

    schema = source.writer_schema

    records = list(source)

    require(
        len(records) == 1,
        "Expected exactly one alert record",
    )

    return records[0], schema


def alert_identity(alert):

    identifier = normalize_identifier(
        alert.get("diaSourceId"),
        required=True,
    )

    nested = alert.get("diaSource")

    if isinstance(nested, dict):

        nested_id = normalize_identifier(
            nested.get("diaSourceId"),
            required=True,
        )

        require(
            nested_id == identifier,
            "Conflicting alert source identities",
        )

    return identifier


def read_existing(directory_fd, name, shared_gid):

    try:

        fd = os.open(
            name,
            os.O_RDONLY
            | os.O_NOFOLLOW
            | os.O_NONBLOCK,
            dir_fd=directory_fd,
        )

    except FileNotFoundError:

        return None

    with os.fdopen(fd, "rb") as stream:

        before = os.fstat(stream.fileno())

        require(
            stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1,
            "Invalid existing alert artifact",
        )

        if shared_gid is not None:

            require(
                before.st_gid == shared_gid,
                "Incorrect existing alert group",
            )

        content = stream.read()

        after = os.fstat(stream.fileno())

        current = os.stat(
            name,
            dir_fd=directory_fd,
            follow_symlinks=False,
        )

        def identity(info):

            return (
                info.st_dev,
                info.st_ino,
                info.st_size,
                info.st_mtime_ns,
                info.st_ctime_ns,
            )

        require(
            identity(before)
            == identity(after)
            == identity(current),
            "Existing alert changed during validation",
        )

        require(
            len(content) == before.st_size,
            "Existing alert size mismatch",
        )

        # A replay can follow an interrupted earlier
        # directory synchronization. Synchronize again
        # before treating this record as durable.
        os.fsync(stream.fileno())

    return decode_single(content)


def persist_alert(directory, alert, schema, *, shared_gid=None):

    directory = Path(directory)

    require(
        directory.is_absolute()
        and directory.resolve() == directory,
        "Canonical alert directory required",
    )

    identifier = alert_identity(alert)

    content = encode_alert(alert, schema)

    decoded, decoded_schema = decode_single(content)

    require(
        alert_identity(decoded) == identifier,
        "Serialized alert identity mismatch",
    )

    canonical = canonical_alert(decoded, decoded_schema)

    fingerprint = hashlib.sha256(canonical).hexdigest()

    names = (
        identifier + ".avro",
        identifier + "-revision-" + fingerprint + ".avro",
    )

    directory_fd = os.open(
        directory,
        os.O_RDONLY
        | os.O_DIRECTORY
        | os.O_NOFOLLOW,
    )

    temporary = None

    try:

        info = os.fstat(directory_fd)

        if shared_gid is None:

            require(
                info.st_uid == os.geteuid()
                and stat.S_IMODE(info.st_mode) == 0o700,
                "Invalid private alert directory",
            )

            mode = 0o600

        else:

            require(
                shared_gid in {
                    os.getegid(), *os.getgroups()
                },
                "Missing research group membership",
            )

            require(
                info.st_gid == shared_gid
                and stat.S_IMODE(info.st_mode) == 0o2770,
                "Invalid shared alert directory",
            )

            mode = 0o660

        for index, name in enumerate(names):

            existing = read_existing(
                directory_fd, name, shared_gid
            )

            if existing is not None:

                previous, previous_schema = existing

                require(
                    alert_identity(previous) == identifier,
                    "Existing alert identity mismatch",
                )

                if (
                    canonical_alert(previous, previous_schema)
                    == canonical
                ):

                    os.fsync(directory_fd)

                    return {
                        "status": "duplicate",
                        "path": str(directory / name),
                        "source_id": identifier,
                        "scientific_sha256": fingerprint,
                    }

                require(
                    index == 0,
                    "Conflicting revision fingerprint",
                )

                continue

            temporary = (
                ".alert-"
                + secrets.token_hex(16)
                + ".tmp"
            )

            fd = os.open(
                temporary,
                os.O_WRONLY
                | os.O_CREAT
                | os.O_EXCL
                | os.O_NOFOLLOW,
                0o600,
                dir_fd=directory_fd,
            )

            with os.fdopen(fd, "wb") as stream:

                stream.write(content)
                stream.flush()

                os.fchmod(stream.fileno(), mode)

                metadata = os.fstat(stream.fileno())

                if shared_gid is not None:

                    require(
                        metadata.st_gid == shared_gid,
                        "Incorrect staged alert group",
                    )

                os.fsync(stream.fileno())

            # Atomic publication without replacement.
            # No intermediate hard-linked final artifact.

            try:

                _rename_noreplace(
                    directory_fd,
                    temporary,
                    name,
                )

            except FileExistsError:

                raise AlertPersistenceError(
                    "Concurrent alert publication; retry required"
                )

            temporary = None

            os.fsync(directory_fd)

            return {
                "status": (
                    "published"
                    if index == 0
                    else "revision"
                ),
                "path": str(directory / name),
                "source_id": identifier,
                "scientific_sha256": fingerprint,
            }

        raise AlertPersistenceError(
            "No safe alert destination"
        )

    finally:

        try:

            if temporary is not None:

                try:

                    os.unlink(
                        temporary,
                        dir_fd=directory_fd,
                    )

                except FileNotFoundError:

                    pass

        finally:

            os.close(directory_fd)
