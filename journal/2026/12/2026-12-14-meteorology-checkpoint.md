# RUB-MET scientific development checkpoint

Date: 2026-12-14
Host: Z890 / Kubuntu / pots
Acceptance checkpoint: RUB-MET-012B

## Scientific objectives

Independent meteorological characterization of
Rubin Observatory observing conditions.

Preserve distinctions between atmospheric evidence,
potential observing opportunities and confirmed
observatory operations.

## Official geographical reference

Reference version: 1.0.0
Site: El Penon, Cerro Pachon, Chile
Observatory code: X05
Latitude: -30.244633333333333
Longitude: -70.74941666666666
Elevation: 2647 metres

Source:
https://rubinobservatory.org/for-scientists/rubin-101/key-numbers

The provisional 2682-metre elevation has been
superseded. Original pilot evidence is retained.

## Satellite acquisition and reconstruction

Provider: NOAA GOES-19.

Pilot window:
2026-12-12 22:00 UTC through 2026-12-13 14:00 UTC.

| Product | Validated scans |
|---|---:|
| ABI-L2-ACMF | 96 |
| ABI-L2-ACHAF | 96 |
| ABI-L2-CODF | 96 |
| ABI-L2-ACTPF | 96 |
| Total | 384 |

All 384 original source fingerprints verified.

All 384 official-reference results passed
coordinate and source identity acceptance.

Central pixel indices remained unchanged.

Regional result differences:

- ACMF: 96 scans.
- ACHAF: 18 scans.
- CODF: 0 scans.
- ACTPF: 96 scans.

## Central classifications

Cloud mask:

- Cloudy: 84.
- Probably cloudy: 3.
- Probably clear: 2.
- Clear: 7.

Cloud-top height:

- Above summit comparison band: 89.
- Indeterminate quality: 7.

Comparison margin: 500 metres.
This is a provisional analytical threshold,
not an instrument uncertainty estimate.

Cloud optical depth:

- Degraded retrievals: 92.
- Unavailable retrievals: 4.
- Good central retrievals: 0.

Cloud phase:

- Ice: 89.
- Clear sky: 7.

## Scientific limitations

Satellite products have different native spatial
resolutions and sampling geometries.

Cloud-height retrievals represent nearby satellite
pixels, not independently verified summit conditions.

Cloud parallax and terrain corrections remain pending.

Degraded optical-depth retrievals must remain
separate from good-quality measurements.

No astronomical extinction calibration or actual
observatory operating-state inference is established.

## Surface meteorology

DMC Chile station 300034, Cerro Tololo.

Historical December 2026 pilot retrieval:
1110 unique observation timestamps.

The station is a regional reference, not a direct
measurement of Rubin summit conditions.

Production DMC acquisition adapter remains pending.

## Evidence preservation

Authoritative shared pilot archive:

    /srv/research/data/rubin/meteorology/pilot

Files: 1164.
Original NetCDF files: 384.
JSON files: 776.
Python source checkpoints: 4.

Total bytes transferred: 3654878146.

Original and shared SHA-256 manifests identical.

All preserved individual file fingerprints verified.

Manifest:

    /srv/research/data/rubin/meteorology/manifests/pilot-shared.sha256

Manifest SHA-256:

    3c4194218567b847069cd1c18788a378286762e5a8a9e289c982c963c83e260c

Research-group ownership and permissions verified.

Original Kubuntu archive remains intact.

Shared storage preservation is not an independent
physical backup.

## Implemented development components

- GOES cloud-mask extraction.
- GOES cloud-height extraction.
- GOES cloud optical-depth extraction.
- GOES cloud-phase extraction.
- Bounded inventory-driven batch acquisition.
- Official observatory geographical reference.
- Astronomical twilight and darkness context.
- Initial cloud-mask, height and surface report engine.
- Kubuntu dependency lockfile.

Python source compilation: PASS.

## SableLinux continuation

1. Verify shared evidence manifests.
2. Establish independent native Python environment.
3. Validate scientific dependency compatibility.
4. Implement portable evidence path resolution.
5. Reproduce reference scientific extractions.
6. Extend reporting to all four satellite products.
7. Implement human-readable report rendering.
8. Add additional scientific regression tests.
9. Implement regional array preservation.
10. Implement canonical meteorological database.
11. Implement production DMC acquisition.
12. Validate bounded recurring satellite acquisition.
13. Validate retention policy before raw cleanup.
14. Integrate meteorological reporting with Rubin review.
15. Investigate December 13-14 atmospheric conditions
    alongside confirmed Rubin observational activity.

No continuous meteorological service is yet operational.

No raw evidence deletion authorized.

No production Rubin acquisition service modifications.
