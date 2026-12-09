# Shared Storage Infrastructure 1.1.0

## Status

Validated infrastructure candidate, 2026-12-09.

This version establishes a common atomic publication and
integrity contract for Rubin scientific applications.

It does not replace operational applications, select an
active deployment, or authorize service activation.

The preceding shared-storage-1.0.0 candidate and standalone
scientific source baselines remain preserved.

## Components

- atomic_publication.py: atomic text and binary publication.
- storage_policy.py: explicit local and shared storage roots.
- atomic_generation.py: atomic directory publication.
- generation_manifest.py: artifact inventories, provenance,
  scientific validation and authoritative manifest verification.
- generation_selection.py: verified generation selection,
  expected-current conflict detection and recovery inventory.

## Publication contract

All complete file publications use temporary files on the
destination filesystem, explicit permissions, synchronization
and atomic replacement.

Complete scientific generations are built in unpublished
staging directories. Structural validation precedes scientific
validation. Artifact inventories are checked again after
scientific validation.

The generation manifest records required artifacts, inventory,
SHA-256 digests, generation identity, UTC time and provenance.

A generation is published only after successful validation.
Existing generation identifiers must not be overwritten.

LATEST.json is the authoritative generation selection record.
Publication of a generation does not automatically select it.

Readers must resolve the selected generation once and consume
its artifacts together rather than independently resolving
multiple latest-report filenames.

## Storage policy

Local storage is private by default.

Shared storage requires explicit configuration and verified
group membership. Published shared directories use mode 2770;
published shared files use mode 0660.

Unpublished shared generation directories use mode 2700.
Temporary publication files use mode 0600.

The tested Z890 shared research group is GID 3000. This is
a deployment configuration, not a universal requirement.

Production launchers must independently verify mount identity,
filesystem UUID, writable state and authorized storage roots.

## SQLite

Operational SQLite databases remain transactional databases.
They must not be treated as ordinary replaceable report files.

Database snapshots included in scientific generations must
use SQLite's native backup mechanism, preserve committed WAL
transactions, finalize journal mode, close all connections,
and pass integrity and application-specific validation.

Published snapshots must not depend on WAL, SHM or rollback
journal sidecars.

The regression suite demonstrates this procedure. A reusable
snapshot helper remains an application integration task.

## Failure and recovery

Before the rename commit point, publication failure must not
replace an existing complete publication.

After rename, synchronization failure must be distinguished
from failure before publication. Durability may be uncertain.

Interrupted staging objects are inventoried, not automatically
deleted or promoted.

A complete generation recovered after interrupted publication
must be verified and its parent directory synchronized before
explicit authoritative selection.

Recovery operations require cooperating writers and controlled
storage topology.

## Regression validation

From this directory:

    sha256sum -c SHA256SUMS
    PYTHONPATH=lib python3 -B -m unittest discover -s tests

Expected result: 76 passing tests.

The validation directory preserves the actual cross-UID and
process-interruption programs executed on the Z890 encrypted
research filesystem.

See VALIDATION.md for results and replay instructions.

## Limitations

- Process interruption is not physical power-loss testing.
- Published generations are immutable by application policy,
  not filesystem-enforced immutability.
- Shared group members are trusted cooperating writers.
- Scientific validators are not execution-sandboxed.
- Directory topology must remain stable during publication.
- Filesystem identity requires an external readiness guard.
- Native SableLinux execution remains to be validated.
- Scientific application integration remains pending.
- Atomic acquisition of incoming scientific packets remains
  an outstanding integration requirement.
- Legacy report consumers must be migrated to authoritative
  generation selection before activation.

No scientific algorithms are changed by this infrastructure
candidate.
