# Shared SQLite write infrastructure

## Discovery

Z890 migration stages D.34-W and D.34-W1 established
that default POSIX ACL inheritance and umask 007 do
not guarantee group-writable SQLite files.

Observed legacy permissions:

- Database: 0640
- WAL: 0640
- SHM: 0640

Explicit initialization with mode 0660 before SQLite
connection produced mode 0660 for all three files.

Sequential writes by UID 1000 and simulated UID 1001,
both with research GID 3000, succeeded.

## Implementation

The reusable src/shared/shared_sqlite.py module provides:

- Exclusive initialization of new database files.
- Explicit mode 0660.
- Research group and directory setgid validation.
- Existing database and sidecar validation.
- Rejection of symbolic-link database destinations.
- Rejection of orphaned sidecars.
- SQLite connection without implicit file creation.

Existing database contents and permissions are preserved.

## Caller obligations

The caller must validate mounted research storage and
hold the appropriate application writer lock.

The module does not establish mount identity, coordinate
independent writers, or protect against concurrent
untrusted directory modification.

Private application databases must not use this module.

## Integration status

Reusable infrastructure implemented and regression tested
under Kubuntu on Z890.

Application integration remains pending for cumulative
analysis, extragalactic indexes, distant-object databases
and database backups.

Native SableLinux application validation remains pending.

Historical application release snapshots are unchanged.
