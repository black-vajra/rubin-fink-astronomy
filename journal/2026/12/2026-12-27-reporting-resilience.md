# 2026-12-27 — Integrated scientific reporting resilience

## Euclid failure diagnosis

December 26 production cycle completed registration, coverage
assessment and primary queue processing. Two supplementary
spectroscopic catalogue requests timed out.

Database integrity and foreign-key verification passed.
Existing supplementary retry and review policies were preserved.

The failed production report lacked its final inventory field,
causing an unconditional dictionary lookup in the scientific
evidence consumer to fail.

## Euclid reporting repair

- Preserve the actual production-cycle status.
- Explicitly distinguish unavailable published inventory.
- Independently evaluate retained scientific evidence.
- Reject a completed cycle with missing published inventory.
- Preserve all existing association and acceptance criteria.

Retrospective evidence validation verified 916 of 916 raw
Euclid query-response fingerprints.

## Independent Orville coverage

- Full coordinated review retains existing candidate admission rules.
- Existing-watchlist-only mode permits coverage assessment when
  coordinated radio review is unavailable.
- Verified recurrence evidence and candidate-generation identity
  remain mandatory.
- No new target admissions without a validated coordinated review.
- No automatic bulk acquisitions.
- No modifications to Radio Astronomy infrastructure.

Independent replay screened three existing watchlist objects,
producing 27 outside-screening-elevation comparisons.
The production watchlist was unchanged.

## Integrated retrospective acceptance

Evidence generation: 20261227T163906690733Z

Evidence SHA256:
87b7df132faf4a7790def27328fc2e7a06f9056cf0ff3ab487017d5a2139d9f4

- All ten reporting components: PASS.
- Independent cross-component integrity checks: 19/19 PASS.
- Sampled original Rubin files: 16 verified.
- Sampled original satellite files: 4 verified.
- Overnight retained detections: 189209.
- Provenance failures: 0.
- Invalid records: 0.
- Original scheduled briefing: preserved.
- Production watchlist: preserved.

The retrospective report is not a reconstructed historical
receipt snapshot. Orville passed its own metadata validation
but is not yet included in the 19-check integrity procedure.

## Production deployment

Morning:
daily-briefings-EUC-RES-001-20261227

Afternoon and evening:
daily-briefings-EUC-RES-BASE-20261227

Installed mode-specific 95-evidence-resilience.conf overrides.
Previous deployments and timer schedules preserved.
Sky acquisition remains unchanged.

Rollback: remove the new mode-specific overrides and reload
the systemd user manager.

## Pending operational acceptance

Verify the first scheduled execution of each repaired
production service.

No candidate acceptance thresholds, database schemas,
acquisition budgets or research objectives were changed.
