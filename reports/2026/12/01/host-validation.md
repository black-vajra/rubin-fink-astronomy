# Pots deployment evidence · December 1, 2026

## Confirmed by supplied output and artifacts

- The catch-up installer passed eleven checks and reported a backup under Downloads before installing its launcher. The prepared config selected the November 30 17:00–December 1 09:00 Eastern window, corresponding to November 30 22:00–December 1 14:00 UTC.
- Fink's supplied batch-529 log accepted diaSource/ssSource/xm, sent data to `ftransfer_lsst_2026-12-01_14476` and ended. The receipt reports client return code 0, 149 files and 14,362 valid target-window detections. The exact final expected job count was not separately supplied.
- The initial isolated catch-up analysis imported all 14,362 detections but had only one eligible i-band visit in the current field. It could not test multi-night linkage hypotheses. Its [original supplied products](pots-catchup/report.json) are preserved.
- The cumulative installer output/screenshot showed ten behavioral tests and the synthetic real-backend test passing, installation of a user service/timer and initial background import. The supplied [cumulative dashboard/manifest](pots-cumulative/report.json) records successful local report generation, 13,064 imported files, no input errors/pending files and successful watchlist requests.
- The coordinator's declared analysis window is 90 observed days. Its service is designed to check two minutes after user-manager startup and every 15 minutes after the previous invocation completes, importing current live inputs, successful catch-up receipts and completed historical validation packet sets.

## Boundaries

No direct remote session to Pots was used. This checkout has the delivered code, installation messages described in the journal and uploaded scientific report products; it does not include a new complete installed-source/systemd-unit capture, all raw Avro, or the live cumulative SQLite database. Timer scheduling is evidenced by installer output and the reviewed source, not a fresh independent post-install `systemctl cat/list-timers` capture.

The existing November 30 09:00 health and 13:00 science schedule remains in place. Its December 1 13:00 catch-up execution was not separately reviewed. The new cumulative output is a separate dashboard. Switching out of Kubuntu stops Pots execution; local import catches up when its user manager runs again. New Fink portal job submission is still manual. No lingering/boot-policy change was made.

The screenshot's browser-process broken-pipe messages occurred after report opening and did not correspond to a reported analysis failure.

Raw source integrity and completeness must be checked through their manifests and a future durable capture. Scientific source IDs and public topic names are retained; credentials, SSH material and unrelated user files are excluded.
