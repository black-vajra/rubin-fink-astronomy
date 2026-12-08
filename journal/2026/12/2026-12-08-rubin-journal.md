# Rubin engineering journal - December 7-8, 2026

## Z890 cross-platform migration

Successfully reconstructed and validated the native
SableLinux general Rubin/Fink acquisition environment.

Reviewed the existing Kubuntu scientific architecture
before proceeding with production activation.

Retained the original Fink streaming implementation,
scientific directory hierarchy, consumer identity and
committed Kafka positions.

Deferred replacement Kafka acquisition development
to preserve cross-platform scientific compatibility.

Published the common acquisition policy at 4629b97.

## Overnight acquisition milestone

The first controlled native acquisition trial produced
2489 additional validated Avro files containing 2489
unique scientific detections and 617644800 bytes.

All 10824 original raw files were preserved.

The collector supervisor operated for approximately
14 hours without restarting.

Final broker reconciliation verified twenty valid
partitions, 2490 committed offset advancement and
zero remaining lag.

The single-offset discrepancy remains unexplained.

Controlled shutdown and post-shutdown packet checksum
verification completed successfully.

## Engineering decisions

Maintain one scientific architecture across both
Z890 operating systems.

Document this migration in Rubin/Fink rather than
the independent SableLinux distribution repository.

Keep scientific project components outside the
canonical operating system release boundary.

## Next checkpoint

Prepare safe Kubuntu boot conditions and validate
native access to shared scientific storage.

Do not permit unattended legacy acquisition into
the old Kubuntu data hierarchy during integration.

See the detailed acceptance report:

[Native acquisition validation](../../../docs/engineering/z890-native-acquisition-validation.md)

## Shared scientific output compatibility

Migration stages D.34-W and D.34-W1 confirmed two
application-level permission defects:

- Legacy atomic report replacement produces mode 0600.
- Implicit SQLite creation produces mode 0640.

The existing shared atomic writer passed all seven
regression tests. Explicit SQLite initialization at
mode 0660 passed sequential cross-UID write validation.

D.34-X establishes reusable shared SQLite infrastructure
and its regression suite.

Application integration and native cross-platform
validation remain outstanding.

### Z890 migration D.34-Z through D.34-Z3

Constructed and validated the shared-storage application
candidate 1.0.0 against the December 3 classification release.

Scientific regression and synthetic integration tests passed
using both local and encrypted shared storage.

Shared output permissions and SQLite integrity were validated.

Preserved the repeatable validation runner and candidate
manifest under updates/2026-12-08/shared-storage-1.0.0.

Production deployment, remaining migration staging and native
SableLinux validation remain outstanding.

### Z890 migration D.34-Z4 through D.34-Z7

Validated versioned application deployment, release-local
scientific backend isolation, atomic release selection,
explicit rollback, corruption rejection and preservation
of legacy application installations.

Release: shared-storage-1.0.0-54fd37b6f087e4d2

Manifest SHA256: 54fd37b6f087e4d286c024ecac817260b82a68150c5bbece63358d63794f7f98

Scientific regression and local/shared integration tests
passed following backend isolation.

All 21 production Rubin units remain masked.

Application staging and release selection are independent
of service activation. Code rollback does not reverse
scientific database migrations.

Remaining dataset reconciliation, production storage
mapping enforcement and native SableLinux validation
are required before activation.
