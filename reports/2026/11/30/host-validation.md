# Pots deployment evidence · November 30, 2026

This record summarizes user-supplied terminal output. It is not a remote filesystem capture of every installed unit or script.

## Distant-watch repairs

The user confirmed installation of versions 0.2.1, 0.2.2 and 0.2.3 into `/home/pepper/rubin-live/search/rubin-distant-watch.py`. Regression tests and imports with the installed companion modules passed. Backups were created beneath Downloads. The full 0.2.3 archive-validation run reported 10,549 unchanged imported packets, 4,933 eligible measurements and zero accepted proposals. Its report path was:

`/home/pepper/rubin-live/distant-archive-validation/reports/20261130T164450625215Z/index.html`

The incomplete-validation association appears separately in that report and the catalog-review JSON. Synthetic objects were not inserted into production observing databases.

## Schedule installation

Seven tests passed, including a deliberately injected failure and rollback. The printed line `Installation failed; restoring the prior schedule.` occurred inside that test. The actual installer subsequently reported success.

Confirmed next timer activations from the user's output:

| Unit | Next activation at installation |
|---|---|
| `rubin-science-report.timer` | November 30, 13:00 EST |
| `rubin-quasar-collector-stop.timer` | November 30, 13:00 EST |
| `rubin-quasar-collector-start.timer` | November 30, 17:00 EST |
| `rubin-health-check.timer` | December 1, 09:00 EST |

The three prior standalone science-report timers were disabled. Their services remain available and are invoked sequentially by the coordinator. Bright collection now runs 17:00–13:00 America/New_York; the general collector is unchanged. Eastern calendar expressions account for daylight-saving time.

The installed health report is `/home/pepper/rubin-live/daily/health-latest.html`. The science dashboard is `/home/pepper/rubin-live/daily/science-latest.html` after its first run. That first scheduled 13:00 report has not been supplied or inspected in this session.

The backup is `/home/pepper/Downloads/rubin-schedule-backup-20261130T171730261850Z`. Its `restore-schedule.py` and `manifest.json` record the original files and timer states. No claim is made that this backup directory has been uploaded here.

## Readiness semantics

Local freshness is based on observation times in packets, using the preceding 17:00–09:00 Eastern observation window. Collection remains open until 13:00 for delayed delivery. Missing local input is labeled awaiting data; a local branch with no current observations does not rerun old science as fresh input. The public-API/research branch may still query current API data and run explicitly dated historical benchmarks. Published Fink statistics do not certify a local download.

Automatic new nightly bulk-transfer submission is not installed. No user-lingering or boot policy changed. Catalog-service health is not yet independently monitored by this schedule helper. Pots must be booted, awake and online; these services have not been migrated to Wing.
