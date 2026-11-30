# Rubin repair and archive validation tools 0.2.2

Save and extract this archive under ~/Downloads on Pots.

1. Run `bash rubin-repair-0.2.2/install.sh` to upgrade the reviewed 0.2.1 source. The installer runs regression tests, validates dependencies, verifies the installed-source hash, backs up the source beneath Downloads, atomically installs 0.2.2 and runs the existing production report service. Tests use temporary databases. The production report imports saved packets into its existing database as usual; collectors and timers are unchanged.
2. Run `~/rubin-live/venv/bin/python ~/Downloads/rubin-repair-0.2.2/prepare-archive.py` to scan `~/rubin-historical-2026/alerts` and select full-night packets in the current configured field. This may take several minutes. Progress is printed every 500 files. If the archive directory is elsewhere, supply `--source /actual/archive/alerts`. Existing source files are only read.
3. Review the printed counts and observation span, then run the printed NEXT COMMAND to generate the separate full-archive validation report. Its database is `~/rubin-live/distant-archive-validation/rubin-distant.sqlite3`. This does not replace the live pilot or alter its schedules.

If any step fails, retain its output. An incomplete extraction has no COMPLETE marker and must not be analyzed. The tool prints the next command only after a successful nonempty extraction. Coverage and known-control counts describe available raw packets, not measured survey completeness or detection sensitivity.

Read AUDIT.md for evidence and outstanding scientific work. This package does not claim a validated unknown-object search or new discoveries. The physical motion model and scientific cuts are retained.
