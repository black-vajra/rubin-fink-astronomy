# 2026-12-27 — IERS calibration maintenance and weather recovery

## Failure

Both scheduled morning meteorology executions failed because
Astropy rejected IERS Earth orientation predictions older than
the permitted 30-day limit.

The offline astronomical context module disabled automatic
downloads without providing independent calibration maintenance.

## Implementation

- Dedicated IERS download and validation utility.
- Immutable retained calibration generations.
- SHA256 fingerprints and calibration metadata.
- Atomic publication through the current generation pointer.
- Persistent systemd user timer at 07:45 Eastern.
- Offline astronomical calculations use the validated local table.
- Freshness, fingerprint and date-coverage checks preserved.
- Last valid calibration remains available after refresh failure.

## Validation

- Astropy version: 8.0.3.
- Initial prediction age: approximately 2.65 days.
- UTC-to-UT1 conversion: PASS.
- Offline solar boundary calculation: PASS.
- Installed maintenance service execution: PASS.
- Timer enabled and user linger enabled.
- Morning meteorology recovery: PASS at 10:43:25 EST.
- Original 09:30 scientific briefing fingerprint unchanged.
- No scientific acceptance criteria modified.

## Recovered meteorological evidence

Observation night: 2026-12-26_27

- 84 satellite scans per product.
- 56 DMC observations.
- 40 darkness scan bins classified clear or probably clear.
- Reported local five-kilometre cloud fraction: 0 percent.
- 174705 verified detections in recovered weather analysis.

Weather evidence SHA256:
d0552430950973b09424d54230a13ca47e34699154e6ac424727dada9619c4cf

The original briefing and recovered weather analysis retain
their independent processing snapshots and selection boundaries.

## Follow-up

Verify the first unattended scheduled calibration refresh
on December 28.

Embed explicit IERS generation provenance in future weather
evidence products. Calibration fingerprints are currently
retained in calibration metadata and execution logs.
