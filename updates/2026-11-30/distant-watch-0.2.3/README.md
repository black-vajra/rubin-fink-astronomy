# Rubin repair 0.2.3

Extract in ~/Downloads on Pots, then run:

```bash
bash ~/Downloads/rubin-repair-0.2.3/install.sh
bash ~/Downloads/rubin-repair-0.2.3/run-validation.sh
```

The installer targets the reviewed installed 0.2.2 source, checks its hash, backs it up beneath Downloads, runs regression tests, atomically installs the update and starts the existing production report. It leaves collector and report schedules in place. If the installed source differs, it stops without replacing it. The printed source backup can be copied back for rollback.

The validation launcher reads the previously completed archive selection, imports it into the existing separate validation database and runs all eligible points using a 4,000-point and 10,000-seed-per-radius budget. No scientific fit or coverage threshold is relaxed. It then checks the first incomplete-validation hypothesis at three epochs using SkyBoT, which requires internet access from Pots. Catalog results and a cache are saved beneath a new timestamped Downloads directory. Service failures remain explicitly unchecked, and catalog proximity is not automatically an identity match. No results are sent as messages or published.

Read AUDIT.md for the findings and limits. SNAPSHOT_RESULTS.json contains reproducible snapshot diagnostics and the unvalidated six-visit association. It is not an accepted discovery. The absence of accepted proposals is not a measured completeness or sensitivity result.

Local validation passed numerical, synthetic, temporal, reporting and complete supplied-snapshot checks. Catalog service availability and full production execution of this update on Pots remain to be checked there.
