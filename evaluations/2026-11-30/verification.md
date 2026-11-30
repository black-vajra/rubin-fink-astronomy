# November 30 verification

All checks below passed in the isolated preparation checkout based on GitHub main `9dec0eb46d73dedc3c6d49bbe3e68373edde3e2e`.

- `python3 tools/verify_archive.py`: 120 original preserved-source hashes verified; original imported sources were not overwritten.
- New research manifest: 44 copied evidence/update files checked by SHA-256 and byte size.
- Distant-watch checks: degree-to-arcsecond conversion, 0.20 arcsecond floor, RA projection, inconsistent-fit rejection, empty-filter diagnostics, real Astropy temporal/visit gates.
- Integration: synthetic six-visit parallax recovery, stationary-source rejection, concentrated-night incomplete validation retained separately while other nights are tested, temporary database JSON/HTML generation and provenance.
- `python3 tools/audit_20261130.py --check`: all 10,549 archive measurements reproduced in an in-memory database, 4,933 eligible, 11,945 i and 1,806 z tests, no truncation, exact rejection accounting, zero accepted proposals, one incomplete-validation association and the temporally eligible 2013 JB21 control failing the distant-model motion envelope. The supplied database was opened read-only.
- Scheduler: seven offline test cases cover timing/DST/catch-up, missing data and corrupt input, sequencing/failure status, safe HTML target resolution and labeling, installation and rollback, including automatic rollback after an injected failure. The printed installation-failure line is intentional test output.
- `systemd-analyze calendar` accepted both `09:00:00 America/New_York` and `13:00:00 America/New_York`. User terminal output separately confirmed the installed Pots timers.
- Python compilation and shell syntax checks passed for the delivered code during preparation.
- Local links in ten current journal/status/report documents resolved; `git diff --check` passed.

External lookup errors are retained as errors, not test successes. No successful precise JPL identification or independent image/orbit validation of the diagnostic association is claimed. Credentials are excluded. The first installed 13:00 report has not been supplied. Remote publication still requires authenticated write access and separate verification.
