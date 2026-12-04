# Euclid integration and deferred research — 2026-12-04

Research target RUC-EUC-001: Rubin OID 313862200773574662. Strong positional association with Euclid MER Wide, Deep and Q1 entries; shared Gaia source ID reported in MER. Blending flags and inconsistent photometric/spectroscopic classifications and redshift hypotheses require independent validation. No secure redshift, intrinsic variability mechanism or discovery is claimed. Preserve complete raw data and alternate hypotheses. Further scientific analysis deferred by project owner until infrastructure development is complete.

## Engineering baseline

- Existing database: 7 targets, 12 queries, 60 catalog sources, 60 catalog matches, 1632 image product metadata rows, 7 coverage maps; integrity and foreign keys passed.
- SIA2 historical CSV contained unquoted cloud_access JSON commas. 622 records recovered previously, original retained. v0.1.2 adds narrow validated repair, derivative and repair metadata.
- Supplementary import: 29 data responses (excluding schema discovery), 235 row occurrences, expected 209 unique catalog payloads. Two spectroscopy runs are byte-identical by host checksum comparison. Preserve both query histories.
- Existing backup on Pots: ~/rubin-euclid/backups/pre-v0.1.2-20261204T145853Z.
- v0.1.2 adds schema initialization, persistent request-attempt status, exclusive operation lock, request progress, strict CSV validation, target selection and offline supplementary ingestion. Original acquisition report stays unchanged.
- Remaining: validate historical CSV on Pots, actual local import and rerun, bounded live control, register historical failures if desired, automated target registration, map refresh, schedule and reporting, supplementary live acquisition, Git publication. CSV remains the live response format pending verified VOTable integration. No bulk FITS acquisition or Rubin collector changes.

## Production acquisition and automation

### Validated acquisition baseline

- Registered targets: 464 (462 scientific, 2 controls).
- Coverage overlap: 114 scientific targets.
- Outside cached footprint: 348 scientific targets.
- Base acquisition components: 378.
- Base components completed: 38.
- Base components pending: 340.
- Supplementary acquisition components: 2542.
- Supplementary components completed: 34.
- Supplementary components pending: 2508.
- Database integrity and foreign-key validation: PASS.

### Coverage refresh

All seven established Euclid MOC products were successfully
retrieved and validated on 2026-12-04.

Changed maps: 0.
Unchanged maps: 7.

Historical coverage maps and acquisition evidence are retained.

### Scheduled operation

Deployment host: pots.
Runtime: ~/rubin-euclid
Canonical source: ~/rubin-fink-astronomy/src/euclid

- Daily acquisition: 19:00 UTC (14:00 fixed EST).
- Daily engineering report: 23:00 UTC (18:00 fixed EST).
- Coverage refresh: every seven days.
- Base acquisition budget: ten targets per cycle.
- Supplementary acquisition budget: thirty HTTP requests.
- Persistent systemd user timers enabled.
- User lingering enabled.
- Bulk FITS downloads disabled.

### Outstanding operational validation

- First unattended production cycle.
- Offline orchestration and consolidated reporting confirmation.
- Production network-failure recovery.
- Changed-map refresh transaction.
- Batched spectroscopic acquisition validation.
- Discovery of new Euclid releases.

Scientific interpretation remains deferred.

The integration architecture is intended to provide a reusable
foundation for subsequent astronomical archive integrations.

Next integration: Gaia.
