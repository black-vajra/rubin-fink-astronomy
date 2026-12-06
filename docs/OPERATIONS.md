# Operational reconciliation - December 6, 2026

## Authoritative deployment

Rubin acquisition and processing remain on Kubuntu Z890,
hostname pots.

Radio Astronomy acquisition and monitoring operate on
Sable Linux, hostname sable-hp.

These environments are separate. No Rubin migration to
the Pavilion is planned or authorized.

## Current Rubin runtime paths

- Repository: ~/rubin-fink-astronomy.
- Live acquisition: ~/rubin-live.
- Historical archive: ~/rubin-historical-2026.
- Canonical database:
  ~/rubin-live/cumulative/measurements.sqlite3.
- Enrichment database:
  ~/rubin-live/enrichment/enrichment.sqlite3.
- Euclid runtime: ~/rubin-euclid.
- Euclid database: ~/rubin-euclid/euclid.sqlite3.

## Verified user services

- rubin-collector.service
- rubin-quasar-collector.service
- rubin-cumulative.service
- rubin-health-check.service
- rubin-science-report.service
- rubin-quasar-collector-window.service
- rubin-euclid.service
- rubin-euclid-report.service

## Verified user timers

- rubin-cumulative.timer
- rubin-health-check.timer
- rubin-science-report.timer
- rubin-quasar-collector-start.timer
- rubin-quasar-collector-stop.timer
- rubin-euclid.timer
- rubin-euclid-report.timer

## Verified schedule

December 6 checkpoint, Eastern Standard Time:

| Operation | EST | UTC |
|---|---|---|
| Morning health report | 09:00 | 14:00 |
| Scientific reporting | 13:00 | 18:00 |
| Bright collector stop | 13:00 | 18:00 |
| Euclid acquisition | 14:00 | 19:00 |
| Bright collector start | 17:00 | 22:00 |
| Euclid engineering report | 18:00 | 23:00 |

The cumulative coordinator checks for new inputs at
approximately fifteen-minute intervals after completion.

The general collector operates continuously.

Scheduled one-shot services normally remain inactive
between executions. Inspect their execution results
rather than interpreting inactivity as a failure.

The table describes observed winter scheduling.
Do not infer daylight-saving behavior without examining
the actual systemd timer definitions.

## Acquisition and provenance

Follow the December 5 scientific acquisition policy:

[Acquisition policy](research/psa001/ACQUISITION_POLICY.md).

Routine historical acquisitions require diaSource,
ssSource and xm writer-schema structures.

Preserve rejected files and document intentionally reduced
acquisition projections.

The canonical store uses separate detection-only and
complete-payload fingerprints.

See [Architecture](ARCHITECTURE.md) before performing
provenance joins or enrichment validation.

## Cross-project operational boundaries

Existing acquisition services remain operational during
scientific mission reconciliation.

General-purpose external observatory acquisition is a
Radio Astronomy responsibility.

The existing Euclid installation on pots is transitional.
Do not disable, relocate or transfer it without an approved
migration and evidence-preservation procedure.

CISI intelligence may inform scientific infrastructure
availability and integrity assessments.

Neither external project becomes a mandatory operational
dependency of Rubin acquisition.

---

The following earlier operational documentation remains
preserved. Later verified evidence supersedes earlier
deployment statements where applicable.

---

# Implementations and installed operations

## December 1 cumulative additions

[Catch-up retrieval](../updates/2026-12-01/catchup/README.md) is an on-demand portal-topic download/verification option. [Cumulative coordinator 1.0.0](../updates/2026-12-01/cumulative/README.md) scans successful received data and live/validation packets, retains a versioned evidence store, and rebuilds separate distant-pilot and extragalactic reports. Supplied installer output and the uploaded review confirm installation/execution on Pots; a complete current unit/source capture remains pending.

The new user timer checks two minutes after user-manager startup and 15 minutes after each prior invocation finishes. It does not change lingering, power-state behavior or the November 30 reporting/collector schedule. The cumulative dashboard is `~/rubin-live/cumulative/latest.html`; export review products with `~/rubin-live/operations/rubin-cumulative --export-review`. The original raw packets and live SQLite store remain on Pots.

The 90-day analysis window is based on observing epochs and retains the original minimum six visits/four nights/seven elapsed days. It does not delete older imports. Source revisions/withdrawals and tied conflicts are handled before rebuilding derived reports. Mixed sampled/archive origins and completeness limits remain visible. New archive requests still need manual Fink portal submission; no unattended bulk-job submission was installed.

The extragalactic input index is quality-prescreened before the unchanged heuristic scorer runs. Formal photometric errors are absent from that reduced index, so its score has no formal significance interpretation. Four-object API histories/photometry are refreshed separately; PGC image/reference interpretation and radio follow-up are not automatically solved by these reports.

## Preserved earlier operations

| Directory | Provenance and caveat |
|---|---|
| `src/public-watch` | Earlier public-API watcher; shipped examples may contain limited coverage |
| `src/distant-watch` | Later live/Avro distant-body candidate linker; not an orbit solver |
| `src/bright-watch` | Original bright-alert package and original systemd units; some text still says Pavilion |
| `src/morning-research` | Updated report script with optional strict-benchmark configuration; real footprint inputs still needed |
| `src/historical` | Original historical importer and JPL control-recovery implementation |
| `archive/source-versions` | Earlier distant-watch source retained as historical evidence |
| `archive/report-generators/2026-11-20` | Workspace reporting copies; never installed into Pots nightly jobs in this session |

The original historical importer resolves data next to its script, while JPL recovery assumes `~/rubin-historical-2026`. The morning report assumes `~/rubin-live`. Preserve those deployment directories or deliberately adapt/test configuration before running. This repository reorganizes and archives sources; it is not an implicit installation or automatic path migration.

Current Pots schedule, installed and timer-confirmed November 30, 2026: health at 09:00 America/New_York; sequential science reports at 13:00; bright collection 17:00–13:00. The general collector is unchanged. The three old individual science timers are disabled. The coordinator stops the bright collector before evaluating local freshness and invoking eligible report branches. See [deployment evidence](../reports/2026/11/30/host-validation.md) and [schedule source](../updates/2026-11-30/report-schedule/README.md).

A local branch without target-window observations is labeled awaiting data and retains explicitly dated previous output. The public-API/research branch can still query API histories and run historical benchmarks. Broker statistics do not certify a downloaded night. Bulk-transfer submission and explicit catalog-service health are still separate work. Pots must be running, awake and online; lingering and boot behavior were not changed.

Current distant-watch delivered source is [0.2.3](../updates/2026-11-30/distant-watch-0.2.3/README.md). Earlier imported `src/` sources are preserved rather than overwritten. The user confirmed installation and successful report runs, but this workspace does not contain a complete post-install host-unit capture. Use `tools/capture-pots.py` for that capture before claiming a complete installed-system snapshot.

Do not publish Fink credentials, WireGuard configs, SSH keys or home-directory backups. Public topic names, scientific packet data and non-secret service definitions are sufficient for this archive.
