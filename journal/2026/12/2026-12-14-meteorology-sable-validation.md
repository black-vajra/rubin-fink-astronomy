# RUB-MET — SableLinux scientific acceptance

Date: 2026-12-14
Host: Z890 / SableLinux
Development branch: dev/rubin-meteorology
Baseline revision: b902179

## Runtime

- Python 3.13.7
- NumPy 2.5.5
- Astropy 8.0.3
- NetCDF4 1.7.5.1.post1
- NetCDF native library 4.10.1
- HDF5 2.2.0
- PyProj 3.8.0
- PROJ 9.8.1
- Matplotlib 3.11.2

All 19 pinned Python dependencies reproduced exactly.
Dependency consistency and scientific imports passed.

Kubuntu and SableLinux dependency lockfile SHA-256:

7eaa1fde4e40e2809691ca9494da8cc76c7916c4ceb059da28cce01038e0b3f9

## Observatory reference

Reference version: 1.0.0
Observatory code: X05
Latitude: -30.244633333333333
Longitude: -70.74941666666666
Elevation: 2647 m

## Original reference regression

Source SHA-256:

edecb03a6c671b1d9cfc0373eebaf1b677ec54987128619f62d45f22811d7f19

- Source fingerprint: PASS
- Central pixel: PASS
- Regional classifications: PASS
- Numerical equivalence: PASS

The original rounded-coordinate fixture remains unchanged.

## Complete official-coordinate reproduction

Observational window:

2026-12-12 22:00 UTC through 2026-12-13 14:00 UTC

| Product | Passed | Failed |
|---|---:|---:|
| ABI-L2-ACMF | 96 | 0 |
| ABI-L2-ACHAF | 96 | 0 |
| ABI-L2-CODF | 96 | 0 |
| ABI-L2-ACTPF | 96 | 0 |
| Total | 384 | 0 |

Elapsed processing time: 69.9 seconds.

Overall result: PASS.

Comparison included source fingerprints, scientific schema,
geolocation, central pixels, regional statistics, quality flags,
classifications and missing-value semantics.

Floating-point comparison tolerances:
- Relative: 1e-10
- Absolute: 1e-8

Integer and categorical comparisons were exact.

Six acquisition-only provenance fields were excluded from
numerical comparison.

## Operational state

- Native meteorological Python environment established.
- DMC credentials transferred and permissions verified.
- Production Rubin/Fink acquisition remains operational.
- Original meteorological evidence preserved.
- No production database changes performed.

## Limitations

Numerical reproducibility does not establish independent
physical accuracy of satellite atmospheric retrievals.

Cloud parallax, terrain effects, atmospheric extinction
and observatory operating conditions remain unvalidated.

DMC provider authentication and recurring acquisition
remain unvalidated on SableLinux.

The complete reproduction harness was executed interactively
and remains to be incorporated into version-controlled tests.

## Next development priorities

- Preserve the complete reproduction harness.
- Integrate optical depth and cloud phase into weather reports.
- Validate native DMC acquisition.
- Reconstruct the December 13-14 observational window.
- Establish canonical meteorological storage.
- Implement bounded recurring acquisition and reporting.
