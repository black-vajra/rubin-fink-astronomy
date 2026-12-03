# Cumulative Rubin science coordinator · 1.0.0 · December 1, 2026

This adds automatic cumulative processing on Pots, including the distant pilot and extragalactic work. It does not replace your existing collectors, scheduled reports, working databases, historical physical-orbit analyses, or Fink credentials.

## Install on Pots as pepper

Download `rubin-cumulative.zip` into Downloads, then:

```bash
cd ~/Downloads
unzip rubin-cumulative.zip
bash rubin-cumulative/install.sh
```

The installer checks the reviewed installed distant-watch 0.2.3 source hash, runs ten offline behavioral tests and a real-backend synthetic integration check, backs up files it replaces under Downloads, installs a user service and timer, and starts the first import in the background. No root privileges or package upgrades are needed. A different backend hash stops installation before any files or timers change. The printed rollback command restores the previous coordinator installation and preserves acquired data.

Watch the initial import:

```bash
journalctl --user -u rubin-cumulative.service -f
```

Ctrl+C stops following the log; it does not stop the service. When complete:

```bash
xdg-open ~/rubin-live/cumulative/latest.html
~/rubin-live/operations/rubin-cumulative --export-review
```

Upload the resulting `rubin-cumulative-review-*.tar.gz` from Downloads for interpretation. Its full run manifest, both science reports, local logs, watchlist responses and photometry CSVs are included. The large raw inputs and SQLite databases are excluded.

## Automatic behavior

The timer checks two minutes after the user systemd manager starts and every 15 minutes after the preceding check finishes. It needs Pots running with its user manager active. It catches up with already saved local packets after time away; it cannot collect or calculate while Pots is powered off. If inputs are unchanged and recent reports succeeded, the heavy work is skipped. Watchlist refresh/report attempts occur at least every six hours while running; successful watchlist queries are cached for one hour. Offline/API failures remain explicit and are retried by later timer cycles.

Inputs discovered automatically:

- Original Avro beneath `~/rubin-live/alerts` and `~/rubin-quasar/alerts`.
- Successful catch-up downloads beneath `~/rubin-live/catchup/DATE/TOPIC/raw`, gated by the catch-up receipt. Intermediate `selected` copies are not reimported.
- Historical validation selections beneath `~/rubin-live/archive-validation-input/*/packets` only where their `COMPLETE` marker exists. This includes the previously validated October 30–November 15 selection if it remains on Pots.

Every file is tracked by absolute path, byte count, mtime and SHA-256. Cached unchanged files are skipped. A corrupt file is rolled back completely and retried on later checks; it does not silently contribute a partial packet set. Recently modified files wait at least 30 seconds to avoid collecting an unfinished live write. A complete unchanged file is assumed immutable until its size or mtime changes; hashes are recorded on ingestion, not recomputed on every timer tick. Catch-up completeness is not independently established by this service.

Measurements are deduplicated by exact integer source ID. All imported compact versions and source origins persist in `~/rubin-live/cumulative/measurements.sqlite3`; raw originals remain in their existing locations. Newer processing versions replace the current view, withdrawals are excluded, and conflicting same-epoch detection versions are quarantined. Catalog enrichment differences alone do not create an astrometric conflict. Catalog health is not inferred from missing values. Future observations and malformed IDs/times produce explicit input errors. No observations are deleted for age.

The analysis uses a **90-day window ending at the latest stored observation**, with its actual observation date and age shown. This is separate from arrival time. It is intentionally longer than seven days: seven consecutive observing dates can span less than seven elapsed days, and observations of a given field may be sparse. Unknown-body motion prerequisites remain **six visits, four UTC-noon night bins, and at least seven elapsed days**, one band at a time. Existing field geometry and its 0.5-degree analysis buffer are unchanged. Points are budgeted at 4,000 and seeds at 10,000 per trial radius, as in the reviewed historical validation; budget exhaustion stays visible. A nightly receipt does not guarantee that the current field was observed or that any hypothesis passes validation.

The durable cumulative store is separate from per-run analysis products. Each report rebuilds a fresh derived distant database from the current valid cumulative selection, so old withdrawn/revised versions cannot remain eligible in an earlier analysis database. Input kind is declared unspecified for the mixed archive/stream snapshot; the coordinator manifest and source-origin tables retain the actual input populations. No all-night/all-survey completeness is implied. Existing data directories are never overwritten by the updater.

## Extragalactic work

The cumulative dashboard links two outputs:

1. **Archive-wide variability triage.** The previously reviewed scanner is included unchanged. It groups by object and filter and retains its three-visit/three-night, Galactic latitude, positional consistency and variability thresholds. The new input index first removes withdrawn/conflicting detections and measurements with bad or missing core quality flags or invalid flux errors. Known Solar System associations exclude their whole local object group. All passing groups appear in CSVs; the displayed shortlist remains capped. Positions/Galactic latitude do not establish an extragalactic identity. The score is a heuristic, not significance. Image inspection and external catalog checks remain necessary.
2. **Four existing targets.** PGC 766016 (`171141216913588260`), the quasar crossmatch (`313774266976305153`), science-image-high target (`313862200773574662`), and AT 2019hkw (`170653056044630027`). The official Fink sources endpoint refreshes returned histories, retaining raw JSON, request metadata, response hashes, added/removed/revised IDs, retrieval time and latest observation time. First successful retrieval establishes a baseline. Each target has a per-band photometry CSV with flux errors and quality exclusions, plus descriptive same-band ranges. No API results are substituted for missing complete-night acquisition.

The existing PGC science/template/difference-image investigation remains a separate image-level task. This coordinator does not claim to resolve its measurement/reference discrepancy, download image cutouts, confirm a flare, or replace physical-orbit work on QY297/WV203/CR7/ED138. Bright science-flux detections are counted separately as an unclassified inventory; they are not automatically labeled extragalactic candidates.

## Backfill the recent baseline

Prepare an eight-night request, allowing the existing >=7-day span gate to be met if the field was sufficiently revisited:

```bash
~/rubin-live/operations/rubin-cumulative --plan-backfill 8 --report-date 2026-12-01
```

Upload the printed configuration at https://lsst.fink-portal.org/download, review the size/selection, save the final configuration, and submit. The window spans November 23 17:00 through December 1 09:00 Eastern, covering eight completed observing nights. It is a continuous interval, not a guarantee of observations on every night. Packet content is diaSource/ssSource/xm; image cutouts and embedded histories are omitted.

Download its topic using the existing catch-up launcher:

```bash
~/rubin-live/operations/rubin-catchup fetch \
  --report-date 2026-12-01 \
  --topic ACTUAL_TOPIC \
  --config /path/to/this-backfill-configuration.yml \
  --job-finished
```

Supply `--job-finished` only after verifying successful completion in Fink. The old catch-up inventory still reports its final single-night target window; **the cumulative updater reads every received raw observation in the successful multi-night transfer**, including earlier epochs. Its own manifest describes the cumulative baseline. No separate `--analyze` is required: cumulative analysis will run automatically at the next timer check. Use `systemctl --user start --no-block rubin-cumulative.service` to request it sooner.

**Automatic local ingestion/reporting is installed; new Fink archive-job submission remains manual.** Fink documents portal submission and up to seven days of availability for the resulting Kafka topic. That transfer retention does not limit the persistent local science history. The updater does not poll arbitrary API pages to simulate a complete archive. Fetching, starting/finishing a Fink job, local imports and scientific coverage remain distinct states.

## Manual controls

```bash
# Refresh from existing inputs now, with normal HTTP watchlist checks.
systemctl --user start --no-block rubin-cumulative.service

# Inspect status and logs.
systemctl --user status rubin-cumulative.service rubin-cumulative.timer --no-pager

# Force a fully local report while offline (serializes with the service).
~/rubin-live/operations/rubin-cumulative --force --offline

# Stop automatic checks without deleting any data.
systemctl --user disable --now rubin-cumulative.timer
```

For other original Avro roots, run the launcher with `--extra-input /absolute/path`. This adds them to the durable evidence store on that run; repeated scheduled runs continue processing the normal discovered roots. These explicit paths are operator-declared selections, not independently verified bulk requests.

## Verification and sources

Ten offline checks cover exact IDs, source-version ordering, duplicate origins, withdrawals, tied conflicts, corrupt-file rollback/retry, receipt-gated discovery, preservation of Solar System labels, quality/accounting, watchlist failure/cache states, and installation/rollback. The real-backend integration combines historical and new Avro to meet seven visits over eight days, runs both reports, verifies idempotency, then adds a withdrawal and checks that rebuilt temporal coverage shrinks correctly.

The updater has not been installed or run on Pots from this workspace. The supplied attachment contains report metadata, not the original 14,362 packets. The actual merged counts and scientific outcomes must be checked after the first Pots run.

- Official Fink historical transfer: https://doc.lsst.fink-broker.org/services/data_transfer/
- Official Fink object-history API: https://doc.lsst.fink-broker.org/services/api/diaobjectid/
- Existing scientific source: reviewed local distant-watch 0.2.3 and the repository's extragalactic_scan.py. No discovery threshold has been relaxed.
