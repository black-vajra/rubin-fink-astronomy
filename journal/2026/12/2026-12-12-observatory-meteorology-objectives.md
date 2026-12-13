# Observatory meteorology — research objectives

Date: 2026-12-12 EST (2026-12-13 UTC)
Status: proposed research backlog; implementation deferred.
Context: Z890 Kubuntu handover, HANDOVER-016/017.

## Motivation
Both Fink collectors had current heartbeats and established broker connections but zero new AVRO files between 19:02:27 and 19:14:29 EST. This does not establish an upstream outage or a weather-related observing interruption. Summit weather was not verified for this night.

## Objectives
- Evaluate public Rubin, Gemini South and SOAR summit weather sources at Cerro Pachón. Establish access terms, timestamps, cadence, station identity and historical availability before selecting sources.
- Acquire temperature, dew point, relative humidity, wind speed/direction/gusts, cloud coverage, atmospheric seeing, precipitable water vapour and observatory operational status where available. Distinguish direct measurements, forecasts and inferred quantities.
- Preserve raw responses, UTC observation/retrieval timestamps, units, station provenance, hashes, quality flags and missing-data indicators. Avoid silently substituting coastal forecasts for summit measurements.
- Correlate environmental conditions with observation timestamps, Fink arrival counts, collector liveness, broker connectivity and archive coverage. Distinguish observing gaps, processing latency, stream selection, network interruptions and local ingestion failures. Correlation is not causal proof.
- Integrate an environmental context section into daily Rubin scientific reporting only after source validation, historical replay and reproducibility tests. Keep weather acquisition independent of scientific writers and fail safely when data are unavailable.

## Candidate resources (not yet validated for machine access)
- https://www2.gemini.edu/observing/telescopes-and-sites/sites/weather-now
- https://www2.gemini.edu/observing/telescopes-and-sites/sites/site-status
- https://obs-ops.lsst.io/Observing-Constraints/AuxTel/index.html

## Engineering boundary
Rubin-specific environmental context belongs in Rubin/Fink research; broader multi-observatory acquisition infrastructure belongs in the Radio Astronomy project. No new services, timers, API polling or handover automation authorized by this entry.

## Handover evidence
Release 7611de29b81ba315993d121f4bd2ed25490d05d4; cumulative generation 20261213T001243874537Z reported LOCAL REPORTS COMPLETE at 19:15:16 EST. All 21 legacy units remained masked at HANDOVER-016. Euclid online acquisition demonstrated new records; cycle completion pending.
