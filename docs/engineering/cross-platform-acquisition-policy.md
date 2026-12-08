# Cross-platform Rubin acquisition policy

Established: 2026-12-07 America/New_York
Checkpoint: Z890-MIG-004D.29-R4

## Governing objective

Maintain one scientific acquisition and processing
architecture across SableLinux and Kubuntu.

Migration must not introduce incompatible scientific
implementations, database schemas or acquisition semantics.

## Verified migration evidence

- Native SableLinux Python 3.13.7.
- Fink Client 12.3.0.
- Isolated collector lifecycle validation: PASS.
- Historical raw alert inventory: 10824 files.
- Total raw alert bytes: 1361110623.
- Kubuntu, preservation snapshot and shared alert
  dataset checksum comparison: PASS.
- Fink credential continuity: PASS.
- Three Kafka brokers reachable.
- Two configured scientific topics.
- All twenty committed partition offsets valid.
- Zero broker backlog at the offset audit.
- Original acquisition architecture review: PASS.
- Final collector compatibility preflight: PASS.

## Acquisition contract

Retain the existing Fink streaming implementation,
consumer identity, committed offsets, complete delivered
Avro packets and established alert directory hierarchy.

Use the validated versioned collector supervisor,
storage guard, activation authorization and atomic
heartbeat implementation.

Do not reset Kafka offsets during migration.

## Shared scientific storage

Canonical general alert destination:

/srv/research/data/rubin/live/alerts/unattended

Both operating systems must ultimately resolve their
native alert paths to the same physical storage.

Historical database provenance paths require separate
validation and reconciliation. Do not blindly rewrite
existing provenance records.

## Scientific integrity

Retain existing cumulative ingestion protections:

- File stability checks.
- Complete-file transaction rollback.
- Corrupt-file retry.
- Exact detection identity.
- Scientific measurement versioning.
- Conflict quarantine.
- Acquisition provenance and source hashes.
- Historical catch-up and recovery.

## Deferred improvements

A replacement Kafka acquisition implementation is not
a migration prerequisite.

Explicit durable-write-before-offset-commit behavior,
raw packet overwrite protection and continuous schema
monitoring remain shared Rubin project improvements.

The following prepared directory remains unused:

/srv/research/data/rubin/live/incoming/general

## Operational authority

Only one Z890 operating system may acquire scientific
data using the general Rubin consumer identity.

The legacy Kubuntu automatic collector must not resume
independently following acquisition cutover.

Controlled destination acquisition does not constitute
completion of the entire migration.

## Outstanding acceptance criteria

- Cross-boot activation exclusion.
- Production service installation and validation.
- Fresh scientific observation receipt.
- Native Kubuntu shared-storage integration.
- Historical provenance-path reconciliation.
- Independent backup and restoration validation.
- Remaining scientific service migration.

The independent Radio Astronomy acquisition authority
on sable-hp remains unchanged.
