# PSA-001 — Supplemental SSO Metadata Completeness

Investigation date: 2026-12-05
Host: Pots (Z890)
Status: Principal cause established; remediation pending

## Scientific baseline

- Canonical detections: 313,825
- Active non-conflicting detections: 313,779
- Conflicting detections: 46
- Known SSO detections: 64,448
- Non-SSO detections: 249,331
- Complete supplemental SSO identification: 3,542
- Missing supplemental SSO identification: 60,906

## Investigation methodology

1. Verify canonical classifier and deployed implementation.
2. Stratify detections by acquisition provenance.
3. Stratify by observing date and archive transfer.
4. Replay representative original Avro packets.
5. Recover historical archive configuration evidence.
6. Verify all registered original file checksums and
   correlate writer schemas with canonical payload origins.

## Principal findings

All 60,906 incomplete known SSO detections correspond
to verified original writer schemas omitting ssSource.

All 3,542 complete known SSO detections correspond
to verified writer schemas containing ssSource.

All 13,124 registered original Avro files passed
SHA256 checksum verification.

Representative forensic examination reproduced all
32 selected packet occurrences from 22 original files.

No missing supplemental identification was recoverable
from the existing normalized version histories.

Historical request templates and research journal
entries support reduced archive field projection as
the explanation for the delivered schema differences.

The individual submitted configurations for all six
affected transfers were not recovered.

## Secondary finding: cross-match metadata

289,617 active detections originate from verified
writer schemas omitting xm.

Of these, 227,302 are non-SSO detections.

All 24,162 detections whose verified canonical origins
include xm possess values passing the existing
descriptive catalog-value heuristic.

This heuristic does not establish a successful
astronomical cross-match.

Absent acquisition fields must not be interpreted
as negative catalog-association results.

## Engineering implications

The cumulative normalization layer collapses absent,
null and empty supplemental records into dictionaries.

Canonical replacement of equal-processing payloads
does not explicitly preserve enrichment completeness.

Neither mechanism was demonstrated to have caused
the observed PSA-001 deficit.

Both warrant independent engineering safeguards.

## Scientific implications

Historical acquisition projection introduces a
significant metadata availability bias.

Catalog completeness statistics and candidate
rankings must account for this limitation.

Canonical known-SSO classification remains unchanged.

## Remediation objectives

- Preserve all original acquisition files.
- Recover supplemental metadata through targeted
  historical reacquisition.
- Retain original source identifiers without
  floating-point conversion.
- Validate processing-version consistency.
- Reconcile recovered metadata without silently
  replacing contradictory evidence.
- Recalculate scientific inventories and rankings.
- Investigate catalog and quality-selection effects
  independently under PSA-002 and related objectives.

## Limitations

Archive completeness remains unverified.

Writer-schema verification was exhaustive for registered
files, but individual packet replay was representative.

Successful recovery of all missing metadata is not
guaranteed.

No canonical database records were modified during
this investigation.

## Evidence

See evidence/ and scripts/ in this directory.

Original reports are retained with SHA256 checksums.
