# November 30 update sources

These are the reviewed source packages delivered and confirmed installed on Pots during the November 30 session. The old imported sources under `src/` retain their original checksums; this directory does not silently replace that historical baseline.

| Directory | Change |
|---|---|
| `distant-watch-0.2.1/` | Correct arcsecond uncertainty floor; initial diagnostics and report provenance |
| `distant-watch-0.2.2/` | Pair-motion diagnostics and bounded historical packet extraction |
| `distant-watch-0.2.3/` | Rejection-stage accounting, incomplete-validation review evidence and archive provenance |
| `report-schedule/` | 09:00 Eastern health check, 13:00 sequential science, collector window extension and rollback |

Version-to-version installers verify the previously reviewed source hash. Do not run all installers in arbitrary order or assume a repository clone modifies an installed host. Pots already has 0.2.3 and the new schedule according to the supplied terminal logs. Further use should follow the current status page and each package's README.

`distant-watch-0.2.3/check-update.py` and `integration-check.py` exercise numerical/synthetic behavior. Companion modules captured from Pots are retained under `data/snapshots/2026-11-30/source-captures/`. `report-schedule/test-schedule.py` includes timing, freshness, sequence, installation and rollback tests. Existing collectors, credentials and large raw archives are not included in these packages.

The catalog helper checks three epochs for a review hypothesis and never promotes it to an accepted discovery. External service failures remain explicitly unchecked. No NASA or Fink credentials are required or archived by these sources.
