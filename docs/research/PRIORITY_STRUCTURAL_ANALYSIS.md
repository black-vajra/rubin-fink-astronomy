
# Priority Structural Analysis

Registered: 2026-12-04
Scientific baseline: December 3, 2026
Priority: HIGH
Status: OPEN

## PSA-001 — Supplemental SSO metadata completeness

The full-archive classification audit identified 64,448 known
Solar System detections.

All 64,448 contain valid diaSource.ssObjectId values, but only
3,542 contain valid supplemental ssSource.ssObjectId and
designation evidence.

Supplemental identification coverage: 5.496%.
Detections without supplemental identification: 60,906.

Determine whether this disparity originates from:

- Rubin alert production.
- Fink broker enrichment and serialization.
- Acquisition selections and field projections.
- Differences between sampled streams and archive transfers.
- Alert schema and processing-version differences.
- Local ingestion, normalization or storage procedures.

Use acquisition provenance, original Avro packets, source
identifiers and record-version histories to isolate causes.

Distinguish absent fields, null values, empty dictionaries
and explicit negative association results.

Deliverables:

- Reproducible metadata completeness audit.
- Coverage statistics stratified by acquisition origin,
  observing night, schema and processing version.
- Documented explanation of missing supplemental metadata.
- Recommendations for improved acquisition and preservation.

Do not weaken the canonical SSO classification rules without
supporting evidence.

## PSA-002 — Differential quality-screening bias

The December 3 active archive contains 313,779 detections.

Known SSO:
- Active: 64,448
- Retained: 64,141
- Excluded: 307
- Exclusion rate: approximately 0.48%

Non-SSO:
- Active: 249,331
- Retained: 196,072
- Excluded: 53,259
- Exclusion rate: approximately 21.36%

Non-SSO detections exhibit an approximately 44.8-fold higher
exclusion rate than known SSO detections.

The scanner reports 52,224 dipole exclusions. Individual
quality-flag counters overlap and must not be interpreted
as mutually exclusive populations.

Investigate:

- Individual and overlapping quality flags.
- Dipole morphology and its astronomical significance.
- Dependence on observing conditions, detector and filter.
- Dependence on source brightness and signal-to-noise.
- Reference-template provenance and instrument differences.
- Upstream and local acquisition selection effects.
- Differences between known SSO and non-SSO populations.
- Potential rejection of genuine astronomical variability.

Use matched observational populations wherever practical.
Distinguish intrinsic source properties from acquisition
and processing biases.

Deliverables:

- Reproducible quality-flag population audit.
- Stratified exclusion statistics.
- Representative image-level investigations.
- Quantified effects on scientific candidate selection.
- Evidence-based screening recommendations.

Preserve all original observations and existing rejection
criteria until proposed changes have been validated.

## Governance

These investigations are priority scientific infrastructure
work, not optional cosmetic improvements.

Keep both investigations open until their underlying causes
and scientific consequences are adequately characterized.

Archive completeness remains unverified. Findings from the
current local population must not be generalized to the
entire Rubin alert population without supporting evidence.

