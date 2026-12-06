# Rubin development journal - December 6, 2026

## Scientific mission reconciliation

The project owner authorized reconciliation of Rubin's
scientific mission with Radio Astronomy and Critical
Infrastructure Security Intelligence (CISI).

Existing scientific data, candidate investigations,
engineering history and acquisition infrastructure
remain preserved.

This is a coordinated mission reconciliation, not a
project restart.

## Stage 1 - Authoritative repository assessment

Authenticated GitHub access independently verified.

- Repository: black-vajra/rubin-fink-astronomy.
- Canonical branch: main.
- HEAD: 1be2e4183bf712082f18b69a39ad65903235a046.
- Reported repository read and push permissions available.
- Read capability demonstrated.
- Write capability not tested during read-only assessment.

Repository documentation, structure, recent history,
scientific objectives and relevant schemas inspected.

PSA-001 principal investigation confirmed complete.
PSA-002 confirmed as the next structural investigation.

## Stage 2 - Runtime verification

The project owner clarified the authoritative Rubin
acquisition host as Kubuntu Z890, hostname pots.

The Pavilion, sable-hp, remains the Radio Astronomy host.

Local and remote Git state were synchronized before
documentation modifications.

Continuous collectors and scheduled services were healthy.

At 2026-12-06T15:39:44Z:

- Canonical detections: 314622.
- Active detections: 314576.
- Quarantined conflicts: 46.
- Overnight unique detections: 797.
- New conflicts: zero.

All 797 overnight detections originated from sampled-stream
acquisition.

Canonical, enrichment and Euclid SQLite quick checks passed.

An initial provenance diagnostic incorrectly compared
detection-only fingerprints with complete-payload
fingerprints.

Source inspection established the different fingerprint
semantics. The corrected diagnostic verified all 797
detection fingerprints, complete versions and registered
acquisition associations without failures.

No database repair was necessary.

The first unattended Euclid production cycle was validated
from December 5 runtime reports.

Comprehensive current independent backup coverage remains
unverified. Complete-night acquisition coverage also
remains unverified.

## Stage 3 - Scientific mission decisions

The project owner approved continuation into foundational
documentation reconciliation.

Rubin remains independently responsible for Rubin/Fink
observational acquisition, historical analysis, candidate
research, moving objects and structural investigations.

Radio Astronomy is responsible for broader external
observatory acquisition and radio/optical SETI research.

CISI provides specialized defensive scientific
infrastructure intelligence through ASTROSEC.

Cross-project evidence interfaces are proposed, not
operational dependencies.

Existing Euclid acquisition remains operational on pots
pending a separately reviewed migration plan.

Existing scientific priorities and restricted moving-object
research scope remain preserved.

## Stage 4 - Foundational documentation

Batch 1 successfully updated:

- README.md.
- docs/OBJECTIVES.md.
- docs/ARCHITECTURE.md (new).

Batch 2 prepared:

- docs/STATUS.md.
- docs/OPERATIONS.md.
- docs/DAILY-WORKFLOW.md.
- This journal entry.

Existing historical documentation is retained.

No scientific software, database schemas, observations
or service configurations were modified.

Repository project card, initial engineering prompt,
cross-project interface specifications, integrity review
and final publication remain pending.

### Foundational documentation batch 3

Repository-backed ChatGPT project instructions and
a reusable engineering continuation prompt prepared.

- chatgpt/PROJECT_CARD.md
- chatgpt/INITIAL_PROMPT.md

Both remain provisional pending reconciliation closeout.

The active ChatGPT project configuration remains unchanged.

Consolidated documentation validation follows before
cross-project evidence-interface specification.

## Stage 5 - Cross-project evidence interfaces

Prepared a proposed common evidence envelope,
package manifest, Radio Astronomy evidence
categories and CISI/ASTROSEC evidence categories.

Initial interchange design uses versioned JSON
evidence packages with SHA-256 manifests.

Producer authentication, machine-readable schemas,
automated transport and supplemental evidence
storage require separate implementation validation.

The existing PSA-001 enrichment schema remains
unchanged.

No database migration, software implementation,
service interruption or cross-project transfer
was performed.

Specification:
docs/CROSS-PROJECT-EVIDENCE.md

## Stage 6 - Scientific integrity and recovery review

Reviewed verified database integrity, provenance,
scientific evidence preservation and backup limitations.

The project owner proposed dedicated internal NVMe
backup storage, scheduled versioned backups and weekly
replication to an external offline 5 TB drive.

The project owner also established the intention to
migrate the Z890 research environment to SableLinux
after mission reconciliation.

Inspected the existing sable-git-sync version 0.1.0
utility on Kubuntu. Bidirectional support is present,
but the utility is restricted to the sablelinux
repository and development branch.

Automated synchronization remains unimplemented
in the inspected environment.

The broader backup and migration engineering work
will be handled separately under SableLinux development.

Current Rubin acquisition remains operational on pots.

Specification:
docs/INTEGRITY-AND-RECOVERY.md

No scientific databases, storage devices or acquisition
services were modified.

## Stage 7 - Publication preparation

Finalized the repository-backed ChatGPT resources
for the scientific mission reconciliation edition.

Recorded the planned SableLinux transition while
preserving Kubuntu pots as the current authoritative
operational environment.

Local and remote baseline synchronization verified
before publication preparation.

Final staged-content validation and publication
remain pending.

No scientific software, databases, storage devices
or operational services were modified.
