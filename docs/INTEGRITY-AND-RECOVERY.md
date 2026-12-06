# Scientific integrity, backup and recovery

Established: 2026-12-06.

Status: Integrity review completed.
Backup implementation and migration pending.

## 1. Verified scientific integrity

December 6 runtime verification established:

- Canonical detections: 314622.
- Active detections: 314576.
- Quarantined conflicts: 46.
- Overnight unique detections: 797.
- New conflicts: zero.
- Canonical SQLite quick_check: PASS.
- Enrichment SQLite quick_check: PASS.
- Euclid SQLite quick_check: PASS.
- Enrichment foreign-key violations: zero.
- Euclid foreign-key violations: zero.

All 797 overnight detections passed detection-only
fingerprint verification, complete payload-version
verification and registered acquisition provenance
verification.

These results establish database-level integrity
and provenance linkage for the tested population.

They do not constitute a complete raw-file checksum
replay or proof of comprehensive archive completeness.

## 2. Established acquisition safeguards

Preserve original Avro packets and scientific metadata.

Maintain historical observation versions, stable
identifiers, acquisition provenance and conflicts.

Apply the historical acquisition schema requirements
established under PSA-001.

Distinguish detection-only and complete-payload
fingerprints as documented in ARCHITECTURE.md.

Preserve native astronomical time scales.

Maintain reproducible scientific selection criteria,
measurement uncertainties and validation controls.

Do not silently overwrite canonical observations
with supplemental evidence.

## 3. Remaining integrity requirements

- Comprehensive independent scientific backups.
- Verified restoration and recovery procedures.
- Periodic raw acquisition checksum verification.
- Automated continuous-stream schema monitoring.
- Production integration of historical enrichment.
- Comprehensive enrichment failure-injection tests.
- Observation coverage and completeness validation.
- PSA-002 quality-screening and selection-bias research.

These remain separate engineering and scientific tasks.

## 4. Backup assessment

Existing backups include partial Euclid backups,
a pre-pilot enrichment database backup and historical
release assets.

A comprehensive current independent backup has not
been demonstrated.

GitHub publication does not constitute a complete
scientific data backup.

## 5. Proposed backup architecture

The project owner proposes:

- A dedicated internal NVMe backup filesystem
  accessible from both Z890 operating systems.
- Versioned backups of critical data from both systems.
- Scheduled local backups.
- A matching external 5 TB offline backup repository.
- Weekly external backup replication and verification.
- Physical disconnection of the external backup drive
  between backup sessions.

Storage identities, existing contents, capacity and
encryption requirements must be verified before
partitioning, formatting or repurposing any device.

Maintain separate backup namespaces for each system.

Use consistent SQLite backup operations for active
databases. Do not rely on copying live database files
without appropriate transaction consistency safeguards.

Preserve raw observations, repository histories,
uncommitted work, release assets, configuration,
service definitions, reports and engineering journals.

Credentials and sensitive configuration require
encrypted, access-controlled backup storage.

Do not publish them through GitHub.

Backup implementation belongs to the broader
SableLinux engineering project.

## 6. Git synchronization

The existing sable-git-sync version 0.1.0 utility
was inspected on Kubuntu on December 6.

It supports both SableLinux-to-Kubuntu and
Kubuntu-to-SableLinux synchronization.

Its current implementation is restricted to the
sablelinux repository and development branch.

It requires a published GitHub checkpoint and
uses Git bundles and fast-forward-only updates.

It is not a general-purpose scientific backup tool.

No dedicated automated synchronization timer
was identified in the inspected timer inventory.

Generalized multi-repository synchronization and
unattended execution require separate development
and validation.

## 7. Planned SableLinux migration

The project owner intends to migrate the Z890
research and development environment from Kubuntu
to SableLinux following mission reconciliation.

Current authoritative Rubin deployment remains:

- Kubuntu.
- Hostname pots.
- Repository ~/rubin-fink-astronomy.
- Runtime ~/rubin-live.
- Historical archive ~/rubin-historical-2026.
- Existing Euclid runtime ~/rubin-euclid.

The future SableLinux deployment has not yet been
established or validated.

Migration must preserve:

- Complete repository histories and local work.
- Raw astronomical observations.
- Canonical and supplemental databases.
- Scientific provenance and historical versions.
- Reports, research objectives and journals.
- Acquisition scripts and configuration.
- Systemd services and timers.
- Required API access and consumer state.
- Historical archives and release assets.

Rebuild and validate operating-system-dependent
software environments on the destination.

Preserve the original Kubuntu environment until
destination acceptance criteria have been met.

Prevent duplicate active collection processes
and unintended Kafka consumer-offset changes.

Transfer operational authority only after verified
destination acquisition and scientific integrity tests.

The migration must not relocate the independent
Radio Astronomy infrastructure on sable-hp.

## 8. Recovery acceptance criteria

Before declaring migration or backup completion:

- Verify source and destination inventories.
- Verify repository history and working-tree state.
- Verify consistent database backups.
- Verify scientific evidence fingerprints.
- Demonstrate restoration of representative data.
- Validate installed software and dependencies.
- Validate scheduled service execution.
- Demonstrate fresh observation receipt.
- Verify canonical scientific population continuity.
- Document limitations and recovery procedures.

No storage modification, migration, backup deployment
or service interruption was performed during this review.

## References

- [Architecture](ARCHITECTURE.md)
- [Operations](OPERATIONS.md)
- [Current status](STATUS.md)
- [Cross-project evidence](CROSS-PROJECT-EVIDENCE.md)
- [Acquisition policy](research/psa001/ACQUISITION_POLICY.md)
