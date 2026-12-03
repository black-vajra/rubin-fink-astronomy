# Joint Optical–Radio Reference Observation Program

Established: 2026-12-03
Status: Planned — acquisition feasibility validation pending

## Objective

Establish a shared set of known astronomical reference
targets for continuous optical and radio monitoring.

Use these targets to validate acquisition, identity
resolution, photometry, time synchronization, ephemeris
processing, cross-wavelength correlation, and scientific
reporting across both astronomy projects.

## Reference Target 1 — 3C 279

Classification: Flat-spectrum radio quasar / blazar.
Redshift: approximately 0.536.

Research objectives:
- Monitor optical and radio variability.
- Identify significant flaring events.
- Investigate cross-wavelength correlations and time lags.
- Compare results with published multiwavelength studies.
- Establish a reproducible long-term observation baseline.

Candidate data providers:
- SIMBAD
- Rubin/Fink
- AAVSO
- OVRO 40-meter telescope, 15 GHz
- SMARTS historical photometry
- Steward Observatory historical polarimetry
- Optional Fermi LAT gamma-ray observations

Rubin saturation and survey cadence limitations require
supplementary optical observation sources.

## Reference Target 2 — Jupiter–Io System

Classification:
- Jupiter: gas giant planet.
- Io: volcanically active natural satellite.

Research objectives:
- Monitor Jovian radio emission events.
- Calculate Io orbital phase.
- Calculate Jupiter central meridian longitude.
- Correlate radio events with orbital geometry.
- Acquire supplementary optical observations.
- Investigate Io-associated magnetospheric activity.
- Compare actual radio detections with predicted
  favorable emission geometries.

Candidate data providers:
- NASA Radio JOVE public archive
- JPL Horizons API
- Public planetary optical observation archives
  (provider selection pending)

JPL Horizons predictions are not observations.
Io-associated Jovian emissions must not be mislabeled
as direct radio emissions from Io's volcanic surface.

## Acquisition and Storage Requirements

- Daily provider polling where permitted.
- Preserve native observation cadence.
- Record observation and retrieval timestamps separately.
- Preserve original time scales and normalized UTC.
- Retain measurement uncertainties and quality flags.
- Preserve native optical filters and radio frequencies.
- Retain original observations and provenance.
- Never synthesize observations to fill coverage gaps.
- Separate nondetection from unavailable observations.
- Support historical acquisition and incremental updates.
- Maintain shared cross-project target identifiers.
- Require measured data before claiming correlations.

## Artificial Satellite Interference Screening

Establish a shared optical/radio interference research
component.

Acquire publicly available historical orbital elements
with epoch, source, and provenance.

Implement SGP4 orbital propagation and observatory-specific
topocentric geometry calculations.

Optical objectives:
- Identify potential satellite trails and glints.
- Compare exposure intervals and sky positions.
- Quantify potential contamination.

Radio objectives:
- Identify potential satellite interference.
- Compare observation time, frequency, geometry, and
  Doppler signatures where available.
- Quantify potential contamination.

Preserve all original observations. Flag suspected
interference rather than automatically deleting data.

Orbital coincidence alone does not establish causation.
Account for orbital prediction uncertainties.

## Hardware Allocation

HP Pavilion:
- API acquisition.
- Catalog indexing.
- Continuous target monitoring.
- Shared observation and ephemeris databases.

Z890:
- Computationally intensive orbital propagation.
- Optical/radio correlation.
- Statistical analysis.
- Candidate investigation.
- Cross-wavelength scientific reporting.

## Initial Acceptance Criteria

1. Resolve target identities through authoritative sources.
2. Demonstrate programmatic access to actual observations.
3. Retrieve historical optical and radio measurements.
4. Determine provider cadence and publication delays.
5. Establish common database schemas and target identifiers.
6. Produce an initial parallel observation report.
7. Validate at least one historical correlation experiment.
8. Establish automated daily acquisition checks.

Daily fresh measurements are desirable but not guaranteed.

## References

https://doi.org/10.1051/0004-6361/201935170
https://doi.org/10.3847/1538-4357/ac4d95
https://rubinobservatory.org/explore/rubin-basics/saturated-stars
https://radiojove.gsfc.nasa.gov/science/
https://radiojove.net/archive.html
https://ssd-api.jpl.nasa.gov/doc/horizons.html
