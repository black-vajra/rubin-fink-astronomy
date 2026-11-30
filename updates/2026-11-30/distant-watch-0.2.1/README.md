# Rubin distant-watch repair 0.2.1

This update corrects the angular-error floor (0.20 arcseconds, previously about 720), identifies empty filters, explains temporal-coverage failures and unsuccessful seed selection, displays coverage diagnostics and ingestion totals, and records report provenance. Freshness is calculated at report generation. The existing field selection, motion model, flux/quality cuts and time thresholds are retained.

Save the archive in ~/Downloads. Extract it there and run `bash rubin-repair/install.sh` as pepper on Pots.

The installer runs numerical and synthetic regression checks in the existing Rubin environment, verifies imports, checks the installed source against the reviewed original, and backs up the original source beneath ~/Downloads before an atomic replacement. It then starts the existing report service and prints the exact new report location and diagnostics. It does not alter collectors or timers. The production report invocation uses the existing importer and database as usual; it can import newly saved packets and update analysis records. Synthetic tests use temporary databases only.

If the installed source differs, installation stops without replacing it. If report generation fails after installation, retain the output for diagnosis. Restore the printed backup source with `cp /path/to/backup/rubin-distant-watch.py ~/rubin-live/search/rubin-distant-watch.py` if needed. Existing data and older reports are preserved.

Validated locally: numerical unit conversion and 0.20 arcsecond floor; inconsistent-fit rejection; temporal coverage with real Astropy; independent-visit gates; synthetic six-visit parallax recovery; stationary-source rejection; report creation with a temporary SQLite database, current observation span, ingestion evidence and source provenance; Python compilation and shell syntax.

Not yet validated: execution against the full Pots database, field coverage for actual observations, detection completeness or discovery sensitivity. This patch makes diagnostic reporting useful; it does not turn the pilot into a validated Planet Nine search. Original uploaded HTML and JSON both contain November 14 data, while the supplied database log has November 30 runs. No frozen-clock code was found in the supplied helpers. The installer resolves the latest-report link and prints the newly generated report location to eliminate file-selection ambiguity.
