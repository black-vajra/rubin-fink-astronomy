# Rubin research journal — 2026-12-28

## Morning production

The scheduled 09:30 Eastern briefing completed unattended
at 09:33:01. Population accounting passed.

- Cumulative canonical detections: 1,509,763.
- Active detections: 1,509,717.
- Historical quarantined conflicts: 46.
- Valid overnight records: 76,193.
- Represented visits: 94.
- Distinct nonzero DIA objects: 75,987.
- Overnight database provenance linkage failures: zero.
- Scientific synthesis: REVIEW_REQUIRED.
- The weather report was preserved without additional
  meteorological investigation.

## RUB-REC-001 — Official Rubin acquisition diagnosis

The December 27 official visit Parquet request returned
HTTP 404 during the morning briefing.

At 16:52 UTC, a range-request control against the
December 26 file returned HTTP 206, while the target
December 27 file continued to return HTTP 404.

Current and previous acquire_direct.py versions were
byte-identical. Research storage remained mounted and
writable. Delayed upstream publication is a hypothesis;
the reason for absence remains unconfirmed.

Dependent selection, recurrence, operations,
meteorological calibration and radio analyses were
correctly withheld. Recovery remains pending official
visit evidence. No acquisition software change made.

## RUB-REC-002 — Euclid diagnosis

Production cycle 20261227T190000544875Z failed during
supplementary acquisition. Its original report matched
the SHA256 fingerprint preserved in morning evidence.

Registration, refresh, coverage screening and base
acquisition completed successfully.

Twelve of fifteen supplementary batches completed,
returning 400 rows. Three catalogue count queries
experienced read timeouts.

Database integrity and foreign-key checks passed.
Automatic exponential retry and a three-attempt review
gate were confirmed in the installed software.
No Euclid configuration changes made.

## RUB-REC-004 — Scientific investigation

Three new candidate-cohort objects were identified:

- 171141216559169560
- 171391905744551987
- 171391911901266051

Fourteen retained observations were examined. Changes
in science and template flux complicate interpretation
of difference-flux variability. These objects remain
provisional photometric diagnostic targets.

Five extreme-SNR measurements were reviewed. Three
carried cosmic-ray flags. Two unflagged measurements
were selected for individual image investigation.

Both original acquisition packets independently passed
SHA256 verification. Six FITS cutouts were recovered,
fingerprinted and visualized. Both detections show
compact positive science/difference signals with no
obvious central template counterpart.

Primary: 171400735801475192.
Secondary: 171400692202209398.

Both broker Gaia/SIMBAD crossmatches failed.
No previous ordinary or forced measurements were
present in their original alert histories.

Measured source-to-PSF moment-sum ratios were 0.879
and 0.688 respectively. Each same-detector control
population contained only one source, and neither
contained comparable-flux controls. Quantitative
morphological validation remains incomplete.

## RAD-RUBIN-003

Both objects are referred manually to Radio Astronomy
for independent catalogue identification and optical/
radio observational coverage screening.

This is not an automated production referral and does
not override failed scientific evidence gates.

Referral:
reports/daily/2026/12/28/radio-followup/RAD-RUBIN-003.json

Image investigation:
reports/daily/2026/12/28/investigations/
RUB-REC-004H-20261228T173256163195Z/

No new astronomical discovery, physical association,
radio counterpart or technosignature is established.

## Outstanding actions

- Await publication of official December 27 visit data.
- Recover and validate missing dependent analyses.
- Review the next scheduled Euclid production cycle.
- Receive independently validated RAD-RUBIN-003 findings.
- Preserve full local evidence and investigate the missing
  December 27 evening summary separately.
