# December 17, 2026 — Scientific acquisition expansion

## Operational authority

Z890 SableLinux is the operational acquisition environment
for this checkpoint.

## Scientific objective

Expand live Rubin/Fink acquisition within the established
scientific research mission, improving candidate discovery
and reducing observational selection gaps.

## Retrospective coverage validation

Transfer: ftransfer_lsst_2026-12-17_728627

Total validated distinct DIA sources: 71,910.

Observation timestamps established two separate nights:

- December 15-16: 9,589 detections, 90 distinct visits.
- December 16-17: 62,321 detections, 53 distinct visits.

December 16-17 local comparison:

- Local detections: 656.
- Matched detections: 656.
- Additional transferred detections: 61,665.
- Local visits: 52.
- Matched visits: 52.
- Additional transferred visits: 1.

Local detection coverage: approximately 1.05%.
Local alert-producing visit coverage: approximately 98.11%.

No Fink detections or visits occurred during the tested
clear-sky interval, 01:40-04:50 UTC on December 17.

Local selection limitations do not explain this particular
absence of Fink alerts. Observatory inactivity, maintenance,
calibration and exposures without alerts remain unresolved.

The earlier cross-night comparison using transfer
ftransfer_lsst_2026-12-17_920174 against December 16-17
weather evidence is scientifically invalid and superseded
by the timestamp-corrected comparison.

Original evidence remains preserved.

## Observing-night policy

Night assignment must use the native observation timestamp,
converted from MJD TAI to UTC.

The current research acquisition window is 22:00 UTC on the
previous date through 14:00 UTC on the following date,
with an exclusive ending boundary.

Astronomical darkness is calculated separately for each night.

Fink request dates and file creation dates are acquisition
metadata and must not determine observing-night identity.

Overlapping acquisitions require scientific identity
deduplication and preservation of provenance.

This policy is implemented in the new compact SSO component.
Broader reporting integration remains pending.

## General collector subscriptions

- fink_extragalactic_lt20mag_candidate_lsst
- fink_extragalactic_new_candidate_lsst
- fink_faint_trails_lsst
- fink_fink_fat_sso_candidate_lsst
- fink_hostless_candidate_lsst
- fink_mdwarf_flare_lsst
- fink_uniform_sample_lsst

All seven topics passed broker metadata visibility checks.

Per-topic delivery completeness remains to be evaluated.

The established quasar collector remains operational.

## Lightweight solar-system acquisition

Additional topic:

fink_is_solar_system_lsst

Development revision: b6d3fefb48ddbcd5eec60bb3436ca28cff24d6ba

Software:

- deploy/coverage/sso_compact.py
- deploy/coverage/sso_collect.py

Service:

rubin-native-sso.service

Independent evidence database:

/srv/research/data/rubin/coverage/sso/measurements.sqlite3

The canonical cumulative database remains unchanged.

The compact collector retains scalar diaSource and ssSource
measurements, uncertainties, quality flags, native identifiers,
observation timestamps, schema fingerprints, broker-message
fingerprints and topic/partition/offset provenance.

Image cutouts and other full-packet fields are not retained
by this lightweight acquisition component.

## Scientific storage replay

- Validated measurements: 1,000.
- Distinct solar-system objects: 972.
- Original bytes: 149,072,514.
- Compressed scientific payload bytes: 1,772,062.
- Mean compressed bytes per measurement: 1,772.
- Payload storage reduction: 98.81%.

Projection at 50,000 detections per night:

Approximately 30.12 GiB annually for compressed payloads,
excluding database and provenance overhead.

## Live validation

Offline durability, duplicate replay, conflicting replay,
fingerprint and database integrity tests passed.

Bounded live acquisition:

- 100 acknowledged measurements.
- 100 verified scientific fingerprints.
- 91 distinct known solar-system objects.
- 5 distinct observing visits.

Persistent deployment subsequently reached 139 measurements.

All three collectors were active with zero unexpected restarts
at the production checkpoint.

The compact collector uses the existing authorized consumer
group with a disjoint topic subscription.

## Next scientific reporting development

Integrate the following into the scheduled reporting workflow:

1. Canonical Rubin measurements.
2. Independent compact solar-system measurements.
3. Deduplicated observing-visit coverage.
4. Nightly meteorological and astronomical context.
5. Candidate identification against scientific priorities.
6. Relevant validated radio and external catalog evidence.
7. Human-readable reports with technical terms introduced
   gradually and explained in observational context.

Target daily reporting times: 09:15, 13:15 and 18:00 Eastern.

The December 16-17 retrospective transfer was a one-time
coverage investigation. Daily retrospective bulk transfers
are not part of the revised default architecture.

Complete reporting integration remains pending.
