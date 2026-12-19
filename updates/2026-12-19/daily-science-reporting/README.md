# Daily scientific reporting development

Validation date: 2026-12-19

## Population accounting (POP-001)

- Synthetic and integrated validation passed.
- Activated in production for morning, afternoon and evening briefings.
- Canonical identities, versions, conflicts and acquisition origins
  are distinguished.
- Successive population snapshots support longitudinal comparison.
- Exact first-receipt timestamps remain unavailable in the canonical schema.

## Observational selection (SEL-002)

- Synthetic and integrated validation passed for all three briefing modes.
- Exact replay of 2,532 overnight measurements.
- 264 official science visits, 30 locally represented science visits.
- 18 descriptive exposure-quality correlations.
- Population accounting remains operational in the combined implementation.
- Deployment prepared but not yet activated.

## Scientific safeguards

Local visit representation does not establish alert completeness.
Quality flags and descriptive correlations do not establish causation.
Official Rubin measurements provide independent observational evidence.
Satellite meteorology remains a separate empirical calibration experiment.
Existing candidate and moving-object acceptance criteria remain unchanged.

## Deployment safeguards

Versioned deployments preserve previous implementations.
Sky acquisition continues using its original deployment.
No canonical or enrichment database migration was performed.
No acquisition service interruption was performed.

The prepare.py programs construct inactive deployments.
Production activation requires a separate validation checkpoint.

## Contents

- baseline/: original reporting implementation
- population/: Phase 1 modules, tests and deployment recipe
- selection/: Phase 2 modules, tests and deployment recipe
- validated/: integrated briefing implementations
- SHA256SUMS: preserved source fingerprints

Production evidence and review packages remain in the local
reports/daily investigation tree.

## Recurring-object investigation (REC-003)

- Historical measurement replay and longitudinal object histories.
- Per-band difference-flux statistics and uncertainty diagnostics.
- Instrumental flag and reported template-epoch comparisons.
- Comparison of reported SNR with PSF flux/error.
- Candidate publication membership.
- Four synthetic tests passed.
- All three integrated shadow briefing modes passed.
- Combined Phase 3 deployment validated and inactive.

## Euclid scientific evidence (EUCLID-004)

- Pinned Rubin candidate population reconciliation.
- Catalogue-specific counterpart identity and positional diagnostics.
- Native redshift, classification and spectral-line evidence.
- Raw response and supplementary payload integrity verification.
- Image metadata and local FITS inventory distinguished.
- Five synthetic tests passed.
- All three full-scale shadow briefing modes passed.
- Combined four-phase deployment validated and inactive.

## Phase 5 — Optical-radio scientific coordination

RAD-005A introduces bounded, provenance-linked optical-radio
follow-up assessment across all three daily briefings.

Validation completed on 2026-12-19 at 10:27 EST.

- Five synthetic tests passed.
- All fifteen integrated component validations passed.
- Three current review candidates identified.
- Unchanged recommendations recognized in subsequent briefings.
- One historical radio pilot manifest verified.
- One documented historical handoff preserved.
- No automatic referrals or external acquisition.
- Full-scale execution time: 54 seconds per briefing.
- Validated deployment remains inactive pending consolidated activation.

Source: radio/
Integrated implementation: validated/combined-phase5-daily-briefing.py

## Phase 6 — Official Rubin operational chronology

OPS-006A implements independently verified official exposure
chronology, observing-purpose accounting, exposure interval
union, gap diagnostics, environmental measurements and
all-sky camera receipt validation.

Validation completed on 2026-12-19 at 10:52 EST.

- Five synthetic tests passed.
- All eighteen integrated component validations passed.
- Official day_obs: 20261218.
- Official exposures: 582, including 576 science exposures.
- Recorded exposure interval union: 4.784 hours.
- Verified all-sky frames: 190.
- Median capture spacing: 300 seconds.
- Invalid exposure intervals: zero.
- Invalid camera receipts: zero.
- Execution times: 54, 55 and 54 seconds.

Exposure interval union does not establish shutter-open
duration, telescope duty cycle or dome state.

Operational gap causes remain unestablished.

Validated deployment remains inactive pending consolidated
production activation.

Source: operations/
Integrated implementation: validated/combined-phase6-daily-briefing.py
