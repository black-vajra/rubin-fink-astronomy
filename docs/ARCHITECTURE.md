# Rubin Observatory Data Analysis — Architecture

Established: 2026-12-06.

## 1. Architectural principles

Rubin remains an independently operational scientific
research project within a coordinated research mission.

Original observational evidence is preserved.
Derived scientific products remain reproducible.
Supplemental evidence does not silently replace
canonical observations.

External project outages must not prevent Rubin/Fink
observational acquisition or local evidence preservation.

## Coordinated research projects

### Rubin Observatory Data Analysis

Repository:
https://github.com/black-vajra/rubin-fink-astronomy

Independent Rubin/Fink acquisition, optical science,
historical analysis, moving-object research and candidate
investigation.

Operational host: Kubuntu Z890, hostname `pots`.

### Radio Astronomy / Optical SETI Research

Repository:
https://github.com/black-vajra/radio-astronomy

Radio astronomy acquisition, monitoring, SETI research,
external observatory API integration, catalogue indexing
and multi-observatory observational evidence acquisition.

Operational acquisition host: Sable Linux, hostname `sable-hp`.

Rubin consumes relevant independently validated observational
evidence from Radio Astronomy without duplicating its
general-purpose acquisition infrastructure.

### Critical Infrastructure Security Intelligence

Repository:
https://github.com/black-vajra/critical-infrastructure-security-intelligence

Website:
https://bordercybergroup.com

CISI provides specialized defensive cybersecurity research
with ASTROSEC as its central analytical focus.

Rubin consumes relevant scientific infrastructure security,
availability, integrity and provenance intelligence without
duplicating CISI's security research infrastructure.

All three projects retain independent engineering
responsibilities, repositories, databases and services.


## 2. Current operational deployment

Authoritative Rubin operational environment:

- Hardware: Z890.
- Operating system: Kubuntu.
- Hostname: pots.
- Repository: ~/rubin-fink-astronomy.
- Rubin runtime: ~/rubin-live.
- Euclid runtime: ~/rubin-euclid.
- Historical archive: ~/rubin-historical-2026.

The Pavilion, sable-hp, is the Radio Astronomy acquisition
and monitoring host, not the Rubin acquisition host.

No Rubin host migration is authorized by this architecture.

## 3. Rubin acquisition and processing layers

### Acquisition

Continuous Fink alert collection, bright extragalactic
collection, historical archive retrieval and preservation
of original Avro packets.

Routine historical acquisitions require the writer-schema
structures defined by the PSA-001 acquisition policy.

### Canonical observations

Runtime database:

    ~/rubin-live/cumulative/measurements.sqlite3

The canonical store maintains current observations,
historical versions, acquisition files and provenance
associations. Conflicting observations remain quarantined.

The coordinator incrementally processes received inputs
and regenerates derived reports when appropriate.

### Historical enrichment

Runtime database:

    ~/rubin-live/enrichment/enrichment.sqlite3

Independent supplemental metadata storage preserves exact
observation-version association, acquisition provenance,
conflict isolation and read-time validation.

Production scanner integration remains outstanding.
Bulk historical recovery remains deferred.

The existing enrichment schema supports ssSource and xm.
It is not a general-purpose external evidence schema.

### Scientific analysis

Existing analysis includes extragalactic variability,
moving-object research, distant-object linking,
quality screening, candidate prioritization and
structural investigations.

PSA-002 remains the next principal structural investigation.

## 4. Cryptographic fingerprint semantics

The cumulative database uses different fingerprints
for different scientific purposes.

- current.hash: SHA-256 of the detection-only diaSource
  serialization.
- versions.hash: SHA-256 of the complete normalized payload.
- origins.hash: corresponding complete normalized payload hash.
- files.sha256: registered acquisition-file fingerprint.
- origins.file_sha: corresponding acquisition-file fingerprint.

Direct equality between current.hash and versions.hash
or origins.hash is not a valid provenance test.

To resolve the complete version, calculate SHA-256 over
the stored current.payload and match the source identifier,
processing timestamp and complete payload fingerprint.

Then resolve the registered acquisition origin using
the associated file path and file fingerprint.

Database-level fingerprint and provenance validation
does not replace independent verification of raw files.

Observation time scales must remain explicitly identified.
MJD TAI must not silently be interpreted as UTC.

## 5. Transitional Euclid subsystem

The existing Euclid acquisition subsystem remains
operational on pots under ~/rubin-euclid.

Its validated unattended acquisition cycle, independent
database, raw responses, coverage maps and scheduled
services must be preserved.

General-purpose external observatory acquisition belongs
to Radio Astronomy under the coordinated mission.

A future transfer of Euclid acquisition responsibility
requires a separately reviewed migration plan, backups,
data validation and operational continuity checks.

No migration, service interruption or data transfer
is authorized by this document.

## 6. Cross-project evidence interfaces

Proposed interfaces will allow Rubin to consume:

- External astronomical observations and catalogue evidence.
- Observatory coverage and sensitivity information.
- Astrometric and photometric measurements.
- Radio and optical counterpart assessments.
- Scientific infrastructure security intelligence.
- Archive availability and integrity notifications.

Interfaces must preserve stable identifiers, source
references, schema versions, observation and retrieval
timestamps, uncertainties, provenance and fingerprints.

External evidence must be validated independently.

Missing coverage or unavailable metadata is not evidence
of astronomical absence or novelty.

A cybersecurity incident is not proof of corruption of
specific scientific observations.

Detailed interface specifications and implementation
validation remain separate engineering tasks.

## 7. Engineering and evidence preservation

Maintain independent repositories, databases and services.
Use incremental, reviewed changes and reproducible tests.

Verify local and remote Git synchronization before changes.
Do not modify the same files locally and remotely concurrently.

Preserve original observational files, historical reports,
scientific findings and journal entries.

A comprehensive independent backup and recovery procedure
remains outstanding as of 2026-12-06.

Do not publish credentials, private operational data or
sensitive infrastructure information.

## References

- [Scientific objectives](OBJECTIVES.md)
- [Operational documentation](OPERATIONS.md)
- [Scientific acquisition policy](research/psa001/ACQUISITION_POLICY.md)
- [Structural research](research/PRIORITY_STRUCTURAL_ANALYSIS.md)
- [Enrichment implementation](../src/enrichment/README.md)
- [Euclid integration](research/2026-12-04-euclid-integration.md)

## Cross-project interface specification

See [Cross-project scientific evidence interfaces](CROSS-PROJECT-EVIDENCE.md).

The proposed initial interchange mechanism uses
versioned evidence packages with SHA-256 manifests.

This remains a requirements specification, not an
implemented operational dependency.

## Planned Z890 operating environment transition

The project owner intends to migrate the research
environment to SableLinux after reconciliation.

The current authoritative deployment remains Kubuntu
on pots until a separately validated cutover.

See [Scientific integrity, backup and recovery](INTEGRITY-AND-RECOVERY.md).
