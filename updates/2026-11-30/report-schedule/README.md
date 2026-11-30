# Rubin reporting schedule

Apply on Pots as pepper:

```bash
cd ~/Downloads
unzip rubin-report-schedule.zip
bash rubin-report-schedule/install.sh
```

## Daily schedule — America/New_York

- 09:00: a collection-health report checks observation timestamps, file-read errors, collector states and published Fink statistics.
- 13:00: stop the windowed bright-source collector, then run the science-report coordinator. The coordinator checks input observations and upstream statistics before sequentially invoking the existing bright-source, distant-object and morning-research report services.
- 17:00: the existing bright-source collector start timer is retained. Its stop timer and window helper are changed from 09:00 to 13:00, allowing delayed delivery until the main report. The continuously running general collector is untouched.

The three separate original science-report timers are disabled. Their report services and source programs are retained. The new coordinator is the only daily scheduling entry point for those reports. Timers explicitly use America/New_York, including daylight-saving changes. Persistent timers allow catch-up after downtime. Before today's scheduled hour, a catch-up report targets the previous scheduled reporting day.

## Data readiness and limits

The target observation window is the preceding day's 17:00 through reporting-day 09:00 Eastern. Extending collection until 13:00 is for delayed alerts from those observations; it does not redefine the astronomical night. Missing observations are labeled AWAITING DATA. No-observation and no-published-statistics results do not establish no observing or no objects. Source packet timestamps, rather than file modification dates, establish freshness.

When a local branch has no valid target-window observations or input errors, its local science analysis is skipped and the previous output is explicitly labeled. The research service still queries the public API and can rerun dated historical benchmarks; its banner distinguishes that from fresh local-night input. Failed science jobs remain explicit failures in the coordinator output. Collector states and per-stream counts remain visible.

This update DOES NOT submit new Fink bulk-transfer jobs or claim full-night completeness. Existing received Avro packets are imported by the retained report service as before. The dashboard explicitly labels bulk-transfer verification as not configured. Published broker statistics establish an availability clue, not a successful local transfer. Nightly bulk-download automation remains separate work.

## Reports

- `~/rubin-live/daily/health-latest.html`
- `~/rubin-live/daily/science-latest.html`

JSON companions and daily dated versions are saved alongside them. Existing individual report paths continue to work and receive a dated status banner. The installer creates the health report immediately. The science dashboard appears after its first scheduled run. If installed after 13:00 and the science timer does not catch up immediately, you can explicitly run `systemctl --user start --wait rubin-science-report.service`.

Pots must be running, online and have its user manager active. Moving to Wing requires migrating the services and data; this installer does not change lingering or boot behavior.

## Backup and rollback

Before changing files or timer states, the installer saves originals and previous enabled/active states beneath `~/Downloads/rubin-schedule-backup-<UTC timestamp>`. It prints the exact rollback command. Installation failures restore the prior schedule automatically. The rollback helper is copied into that backup, so it remains available independently of the extracted download.

No root privileges are needed. The installer preflights required existing services and refuses to modify the schedule while a legacy science report is running. No API keys or broker credentials are stored in this package.

## Validation

Seven offline checks cover DST, delayed boot/catch-up targeting, observation-time freshness, deduplication and corrupt Avro detection, sequential service execution, missing-data and failure states, safe report-link resolution, idempotent historical-report labeling, installation state changes, rollback and failure rollback. Systemd parsed both Eastern calendar expressions successfully. These checks do not substitute for verifying the installed timers on Pots; paste the installer output to confirm that deployment.
