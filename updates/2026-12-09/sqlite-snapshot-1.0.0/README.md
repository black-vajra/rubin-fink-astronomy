# SQLite Snapshot Infrastructure 1.0.0

Status: validated infrastructure candidate
Date: 2026-12-09
Engineering checkpoint: D.34-AN.23-D

## Purpose

Create self-contained SQLite snapshots suitable for publication
inside verified scientific report generations without replacing
or modifying operational transactional databases.

## Dependency

Shared storage publication infrastructure 1.1.0:

    updates/2026-12-09/shared-storage-1.1.0

Validated dependency checkpoint:

    f17b4e45f61ea691d5e085d7592e622201754a0b

The snapshot helper itself uses Python's standard library.
Generation publication and selection use the existing 1.1.0
infrastructure.

## Public API

    create_sqlite_snapshot(
        source, destination, *, timeout_seconds=60.0
    )

    validate_sqlite_snapshot(destination)

    SnapshotError

The source is an existing caller-owned SQLite connection.
The caller must not use that connection concurrently.

Active source transactions are rejected.

The destination must be a new file inside a trusted private
staging directory owned by the effective user.

The helper uses SQLite's native backup API against the main
database, preserving committed transactions represented in WAL.

Snapshots are finalized in DELETE journal mode and validated
before being returned.

## Validation contract

A finalized snapshot must:

- Be an independent regular file.
- Have exactly one filesystem link.
- Have a valid SQLite header.
- Use rollback journal format.
- Have no WAL, SHM or journal sidecars.
- Pass SQLite integrity_check.
- Pass SQLite foreign_key_check.

## Publication contract

Snapshot creation does not publish or select a generation.

The existing publication infrastructure performs:

1. Private generation staging.
2. Snapshot creation.
3. Scientific artifact validation.
4. Manifest construction.
5. File and directory synchronization.
6. Atomic generation publication.
7. Explicit authoritative generation selection.

Published snapshots are immutable by application policy.
They must not be reopened as writable operational databases.

## Failure behavior

Existing destinations and existing sidecars are rejected.
An unsuccessful snapshot does not replace an existing file.

Artifacts created by an unsuccessful ordinary snapshot
operation are removed from its private staging directory.

An interrupted process may leave unpublished staging artifacts.
Existing generation recovery procedures apply.

An invalid generation must not displace the previously
selected valid generation.

## Runtime

Validated on Kubuntu using:

- Python 3.12.3
- SQLite 3.45.1
- Linux 6.17.0-40-generic
- Local and encrypted shared ext4 storage

## Regression tests

From the repository root:

    V=updates/2026-12-09/shared-storage-1.1.0
    C=updates/2026-12-09/sqlite-snapshot-1.0.0

    PYTHONPATH="$C/lib:$V/lib" \
        python3 -B -m unittest discover -s "$C/tests" -v

## Limitations

The backup timeout is cooperative, not a hard OS deadline.

The timeout does not bound subsequent integrity validation.

Only the main database is copied. Attached databases are
outside this contract.

Consistency across multiple independent source databases
requires application-specific coordination.

The source must be accessed through a correctly configured
SQLite connection. The helper does not manage source locks,
source transaction boundaries or mount authorization.

Trusted staging topology and cooperative writers are required.

Physical power-loss testing, representative production-scale
database validation, and native SableLinux runtime validation
remain outstanding.

No operational applications or services are activated by
this component.
