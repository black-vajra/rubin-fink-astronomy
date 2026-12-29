# 2026-12-29 — Infrastructure evidence and daily security reporting

## Objectives

Establish read-only consumption of independently produced
astronomical infrastructure and cybersecurity evidence.

Preserve separation between Rubin scientific research and
CISI/ASTROSEC defensive intelligence acquisition.

## Evidence interface

- Schema: rubin-infrastructure-review/1.
- Evidence selection through LATEST.json.
- SHA-256 verification before consumption.
- UTC timestamp validation.
- Freshness threshold: 24 hours.
- Original review preserved with generated scientific evidence.
- Statuses: AVAILABLE, STALE, UNAVAILABLE, REVIEW_REQUIRED.

Missing infrastructure evidence does not establish normal
operations or absence of cybersecurity incidents.

A cybersecurity incident does not independently establish
corruption of specific astronomical observations.

## Validation

Synthetic tests passed for:

- Missing evidence.
- Fresh evidence.
- Stale evidence.
- Fingerprint mismatch.
- Unsupported schema.
- Evidence preservation and fingerprint verification.
- Evening security review rendering.

Additional validation of review fields was implemented.

Actual evidence source was UNAVAILABLE at validation time.
The upstream intelligence publication interface remains pending.

## Production deployment

Two independent deployment snapshots were activated:

- daily-briefings-INFRA-MORNING-20261229
- daily-briefings-INFRA-BASE-20261229

Morning preserves existing scientific reporting and incorporates
the previously isolated, validated Orville local optical fallback.

Afternoon and evening retain their existing scientific baseline.

The evening report incorporates a dedicated Daily Security Review
without duplicating the standing infrastructure section.

Activation was accomplished through mode-specific
98-infrastructure.conf systemd overrides.

All previous overrides and deployment snapshots were retained.
The morning execution budget and sky briefing were preserved.

No scientific databases were modified.
No acquisition services were restarted.

## Acceptance status

- Software syntax validation: PASS.
- Deployment manifest integrity: PASS.
- Effective systemd execution definitions: PASS.
- Timer continuity: PASS.
- First scheduled end-to-end execution: PENDING.
- CISI/ASTROSEC evidence publication: PENDING.

## Next objectives

1. Verify the first scheduled afternoon and evening reports.
2. Establish independently validated CISI/ASTROSEC publication.
3. Verify evidence consumption using an authentic published review.
4. Preserve scientific and operational project boundaries.

The preserved deployment manifests describe complete runtime
deployments, not solely the source files included in this update.
