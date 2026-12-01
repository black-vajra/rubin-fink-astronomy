# Rubin archive catch-up option · 2026-12-01

Run on Pots as pepper. Pots can be offline during the observing night or morning; run this when back online in the afternoon, evening, or on another day. Sable does not need to run the Pots collector. This is an on-demand option; existing collectors and timers remain in place.

## Install once

Save the zip in `~/Downloads`, then:

```bash
cd ~/Downloads
unzip rubin-catchup.zip
bash rubin-catchup/install.sh
```

The installer checks existing Python dependencies and runs offline tests. It installs a Python program and short command launcher, backing up an earlier installation under Downloads if present. No root privileges or new Python packages are needed on Pots.

## 1. Prepare the observing window

```bash
~/rubin-live/operations/rubin-catchup plan --report-date 2026-12-01 --open
```

The date is the **Eastern morning ending the night**: December 1 means November 30 at 17:00 through December 1 at 09:00 Eastern, end exclusive. Without `--report-date`, the most recent window ending at 09:00 is selected, regardless of the 13:00 report schedule. Use an explicit date when catching up after several days. Daylight saving is handled using America/New_York.

Upload the printed `request.yml` in Fink's [Data Transfer portal](https://lsst.fink-portal.org/download). It covers both intersecting UTC dates and applies exact TAI observation-time conditions. It requests all alerts in that window, with **diaSource, ssSource, and xm** fields. There is no sky-region, class, brightness or known-object filter. This compact choice omits image cutouts and embedded histories. It supports detection inventory, catalog values where supplied, and the existing distant-watch importer. It is not a full-packet backup.

Review the dates, selected roots, SQL conditions and estimated transfer volume in the portal. Save its final configuration to Downloads before submitting. If Fink has not yet published that night, try later; an empty transfer is not evidence that no observations occurred. Keep the **topic name**, the actual **final job count** and job status. The topic's embedded date is the job creation date, not necessarily the observation date.

**One portal submission is required for each new request.** This launcher does not use an undocumented submission API. It does automate downloading an existing topic, local validation and optional analysis. Fink credentials already registered on Pots are used by its client; do not paste them into chat.

## 2. Download when Fink starts sending

Replace the example topic and configuration filename with the actual values from your job:

```bash
~/rubin-live/operations/rubin-catchup fetch \
  --report-date 2026-12-01 \
  --topic ftransfer_lsst_2026-12-01_123456 \
  --config ~/Downloads/fink-final-configuration.yml \
  --analyze
```

The installed Fink client downloads Avro using two consumers. Its output is saved in `transfer.log` in the printed topic directory; use `tail -f` on that file to watch progress. Ctrl+C interrupts the download, preserves what was received, and produces an explicitly incomplete report. Rerun the same command to resume using Fink's saved offsets; do not use `--restart_from_beginning`. Do not delete the local raw files while resuming. If the topic is not ready, wait and rerun. If local files are lost or a topic expires, request a new transfer with a new topic.

Fink documents transfer-topic availability for up to seven days. That retention is for the prepared transfer, not a seven-day limit on the historical dates selectable in the portal.

## 3. Verify and read the reports

The command prints the HTML and JSON report paths beneath:

`~/rubin-live/catchup/2026-12-01/ACTUAL_TOPIC/`

- `raw/`: original received Avro packets.
- `submitted-config.yml`: the operator-supplied final Fink configuration.
- `report.html` and `report.json`: observing window, retrieval time, source-ID deduplication, packet/file counts, bands, withdrawn/future/out-of-window detections, errors, byte counts and SHA-256 inventory.
- `distant-analysis/reports/latest.html`: optional existing distant-watch analysis, using its current configured fields, a separate per-topic database, and only the selected observation window. One night may be insufficient for linking. No validation threshold is changed and no catalog check/discovery is asserted. `analysis.log` records success/failure.

For stronger transfer reconciliation, once the portal says the job finished successfully, rerun with its **actual final packet count**:

```bash
~/rubin-live/operations/rubin-catchup fetch \
  --report-date 2026-12-01 \
  --topic ftransfer_lsst_2026-12-01_123456 \
  --config ~/Downloads/fink-final-configuration.yml \
  --verify-only --job-finished --expected-count 12345 --analyze
```

Replace 12345 with the actual final count. Never substitute the volume estimate, Fink statistics total, object count or our distinct-source count. A count match is explicitly operator-supplied job reconciliation, not independent proof of a complete observing night. Every received file must parse; errors, future timestamps and a mismatching count block analysis. No target-window data is an explicit non-success. Withdrawn records are excluded and duplicate source IDs use the newest processing epoch. IDs remain integers throughout.

The optional analysis is the existing distant-object analysis, not a new bright-source science pipeline. The retrieval inventory lists all returned sources; it does not classify them as bright/quasar candidates. Regular bright-source and public-API research reports remain separate. Catch-up reports do not replace the scheduled dashboards or import a broad archive into their sampled-stream inboxes. Share the catch-up `report.json` and linked analysis for review.

## Sources and validation limits

- Fink Data Transfer: https://doc.lsst.fink-broker.org/services/data_transfer/ (checked 2026-12-01).
- Fink client: https://github.com/astrolabsoftware/fink-client.

Offline tests cover UTC/TAI and DST windows, explicit dates, high-precision IDs, repeated/reprocessed/withdrawn records, time filtering, corrupt Avro, source selection export, configuration mismatch, topic validation, process failure and resumable client arguments. The real Fink submission, local credentials, network transfer and installed Pots backend still require a first run on Pots. This package has not fetched last night's archive in this environment.
