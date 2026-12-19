# Independent meteorological calibration — December 19, 2026

## Investigation

MET-007A

## Validation

Completed at 11:03:22 EST on Z890 SableLinux.

Five synthetic tests passed.

All seven integrated analytical components passed in
morning, afternoon and evening shadow briefings.

Execution times: 55, 54 and 55 seconds.

## Scientific objective

Empirically investigate relationships between independently
collected meteorological measurements and actual official
Rubin observations.

The objective is longitudinal calibration, not inference
of telescope activity from sampled Fink detections.

## Evidence accounting

| Quantity | Result |
|---|---:|
| Expected ten-minute intervals | 96 |
| Verified published weather intervals | 84 |
| Intervals outside published weather coverage | 12 |
| Exposure-quality strata | 28 |
| Astronomical-darkness-classified intervals | 40 |
| Darkness-classified intervals with science activity | 40 |
| Science exposure starts in those intervals | 496 |
| Recorded science exposure minutes | 255.69 |
| Temporally matched camera captures | 40 |

The meteorological publication covers 22:00 UTC on
December 18 through 12:00 UTC on December 19.

The remaining twelve intervals are explicitly unavailable
in the pinned weather publication. This does not establish
absence of underlying satellite acquisition evidence.

## Astronomical darkness comparison

| Satellite diagnostic | Intervals | Science starts | Recorded science minutes |
|---|---:|---:|---:|
| cloud_detected_above_comparison_band | 1 | 11 | 5.59 |
| cloud_detected_height_indeterminate | 2 | 16 | 8.39 |
| local_clear_coarse_cloud_height | 12 | 149 | 76.88 |
| local_clear_or_probably_clear | 25 | 320 | 164.83 |

Solar-period classification uses the satellite scan midpoint.

Science observations occurred within all four satellite
diagnostic categories.

No causal relationship is established.

## Scientific limitations

- Satellite cloud classifications are not calibrated
  local optical observability measurements.
- Exposure intervals do not establish shutter-open duration.
- All-sky timestamps are matched but images are not
  automatically classified.
- Missing weather publication intervals are not clear skies.
- Individual nights do not establish statistical relationships.
- Observing purpose, filter, geometry and atmospheric
  conditions remain confounded.
- Original raw NetCDF hashes were not independently
  replayed by this new module.

## Engineering

Existing weather publication and satellite-result
fingerprints were verified.

No changes to acquisition services, timers, databases,
scientific acceptance criteria or external acquisition.

Validated deployment remains inactive pending consolidated
production activation.

## Evidence

MET-007A-20261219T160033Z-review.tar.gz

Preserved beneath the December 19 daily investigations tree.
