# December 1 delivered updates

- [On-demand Fink archive catch-up](catchup/README.md): prepare the exact observation window, submit the portal job manually, fetch/resume its topic, validate received packets, and optionally generate an isolated report.
- [Cumulative science coordinator 1.0.0](cumulative/README.md): automatically import completed local data, retain versions/origins, combine time baselines and generate the distant-field, extragalactic-triage and four-object watchlist reports. Includes the service/timer installer, tests, rollback, eight-night backfill planner and review export.

Both packages were delivered and installed on Pots according to supplied output and scientific reports. See [host evidence and limits](../../reports/2026/12/01/host-validation.md). Copying these sources into the repository does not rerun an installer or change a host.

Older source trees and November 30 updates are preserved. No moving-object validation threshold was relaxed. Archive job submission and final transfer completeness verification remain distinct from automatic local cumulative processing. Original raw data and live SQLite databases remain on Pots.
