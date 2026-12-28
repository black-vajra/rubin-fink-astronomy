# Rubin/Fink Morning Briefing — 2026-12-28

- Generated UTC: 2026-12-28T14:30:18.873083+00:00
- Snapshot started UTC: 2026-12-28T14:30:04.548951+00:00
- Scheduled Eastern: 2026-12-28T09:30:00-05:00
- Retrospective or late run: False
- Observation window Eastern: 2026-12-27 17:00:00-05:00 to 2026-12-28 09:00:00-05:00
- Evidence: `evidence/morning-20261228T143018873083Z.json`
- Evidence SHA256: `b32265e7442aeba2cdd2c7802876004b807198fd6b5b26f89454ea1f4ae602fe`

## Scientific findings and next investigations

- Synthesis validation: REVIEW_REQUIRED
- Evidence: `interpretation/morning-20261228T143018873083Z/interpretation-evidence.json`
- SHA256: `4cacc48bdff4b92ac1684c35012bbb321507507d2cca502804103de74b88235c`
- Scientific interpretation withheld pending evidence review.
- observational_selection: Component status: UNAVAILABLE
- recurring_object_investigation: Component status: UNAVAILABLE
- radio_followup: Component status: UNAVAILABLE
- rubin_operations: Component status: UNAVAILABLE
- weather_calibration: Component status: UNAVAILABLE
- scientific_integrity: Integrity evidence failed

### Proposed research and engineering follow-up

- **HIGH — EVIDENCE-REVIEW:** Why is the evidence chain incomplete? Review component errors before interpreting scientific findings.

- Rule-based scientific synthesis; recommendations do not change objectives or initiate acquisitions.

## Acquisition and scientific population

- Cumulative canonical detections: 1,509,763
- Valid non-conflicting overnight records: 76,193
- Overnight quarantined conflicts: 0
- Invalid records: 0
- Provenance linkage passed: 76,193
- Provenance linkage failures: 0
- Distinct visits: 94
- Distinct nonzero DIA objects: 75,987
- First observation UTC: 2026-12-28T01:50:31.534927+00:00
- Latest observation UTC: 2026-12-28T07:23:58.065360+00:00

## Hourly detection activity

| UTC hour | Detections |
|---|---:|
| 2026-12-28 01:00 | 177 |
| 2026-12-28 02:00 | 2,970 |
| 2026-12-28 03:00 | 54,844 |
| 2026-12-28 04:00 | 855 |
| 2026-12-28 05:00 | 7,386 |
| 2026-12-28 06:00 | 1,703 |
| 2026-12-28 07:00 | 8,258 |

## Previous seven observing windows

| Ending date (Eastern) | Non-conflicting | Conflicts |
|---|---:|---:|
| 2026-12-27 | 232,351 | 0 |
| 2026-12-26 | 312,052 | 0 |
| 2026-12-25 | 144,481 | 0 |
| 2026-12-24 | 0 | 0 |
| 2026-12-23 | 0 | 0 |
| 2026-12-22 | 167,239 | 0 |
| 2026-12-21 | 47,094 | 0 |

Historical counts use the current archive, not reconstructed
historical receipt snapshots. Zero records does not establish
zero telescope activity.

## Photometric bands

| Band | Detections |
|---|---:|
| i | 58,267 |
| r | 249 |
| z | 17,677 |

## Acquisition origins

A detection may have multiple acquisition origins.

- sampled-stream: 76,193

## Measurement quality

- Finite SNR measurements: 76,193
- Median SNR: 10.413684844970703
- Maximum SNR: 1238.696533203125

| Quality flag | Set | Missing |
|---|---:|---:|
| isNegative | 14638 | 0 |
| isDipole | 28191 | 0 |
| trail_flag | 12123 | 0 |
| centroid_flag | 0 | 0 |
| psfFlux_flag | 0 | 0 |
| pixelFlags_saturated | 108 | 0 |
| pixelFlags_cr | 6784 | 0 |
| pixelFlags_edge | 19 | 0 |
| pixelFlags_injected | 0 | 0 |
| pixelFlags_streak | 3 | 0 |

## Frequently observed DIA objects

| DIA object ID | Detections |
|---|---:|
| 171400687965438218 | 2 |
| 171400688690005109 | 2 |
| 171400688900243944 | 2 |
| 171400688907059710 | 2 |
| 171400688958440208 | 2 |
| 171400688978362651 | 2 |
| 171400689320198854 | 2 |
| 171400692070090059 | 2 |
| 171400692070090172 | 2 |
| 171400692198539389 | 2 |

## Extreme SNR measurements for review

| Source ID | Band | SNR | Provenance linked |
|---|---|---:|---|
| 171400736902480516 | z | 1238.70 | True |
| 171400691199246393 | i | 1041.57 | True |
| 171400691086524888 | i | 1022.87 | True |
| 171400692202209398 | i | 964.76 | True |
| 171400735801475192 | z | 946.64 | True |

## Meteorology and observability

- Weather report present; SHA256: `9fa37378b56b729c48df5f1889f9d6254769e2da0840a9d69078f3a1d9854269`
- Weather interpretation remains a separate evidence product.

## Scientific limitations

- Local receipt does not establish complete telescope coverage.
- A retrospective run cannot reconstruct historical receipt state.
- Missing detections do not establish telescope inactivity.
- Extreme SNR and recurrence do not establish astronomical novelty.
- Complete-payload provenance linkage is database-level only.
- Detection-only and full-payload hashes replayed from retained database versions; see selection evidence.
- Original acquisition-file checksum replay is bounded; see scientific evidence integrity.- Existing moving-object acceptance criteria remain unchanged.


## Population accounting and longitudinal changes

- Status: PASS
- Accounting evidence: `population/morning-20261228T143018873083Z/population-evidence.json`
- SHA256: `e1aa261bd43c0cfb1004a53c5b8ac15909bb33a6bacc1560965ced231a94b7cb`
- Independent population snapshot UTC: 2026-12-28T14:30:19.114661+00:00
- Canonical records at accounting snapshot: 1,509,763

| Current measurement state | Count |
|---|---:|
| active | 1,509,717 |
| conflict | 46 |
| withdrawn | 0 |
| invalid | 0 |

| Origin partition | Any retained version | Current selected version |
|---|---:|---:|
| archive-only | 510,076 | 510,163 |
| stream-only | 689,811 | 692,282 |
| both | 309,876 | 307,318 |
| other or mixed | 0 | 0 |
| none | 0 | 0 |

### Changes since previous verified population snapshot

- Prior snapshot: 2026-12-27T23:16:28.897393+00:00
- shared: 1,433,570
- new to current view: 76,193
- new previously observed: 0
- new observed after prior snapshot: 76,193
- new observation epoch unknown: 0

### Membership reconciliation against this briefing

- historical count: 76,193
- current count: 76,193
- added ids: 0
- removed ids: 0
- changed detection ids: 0
- changed payload ids: 0

### Pinned cumulative publication

- Generation: 20261228T081313306315Z
- Canonical at publication: 1,509,763
- scored object filter groups: 6,522
- candidate object filter groups: 1,982
- candidate unique objects: 1,711
- passing_groups: +3, -0, unchanged 1,979
- passing_objects: +3, -0, unchanged 1,708
- Distant eligible: 5888
- Accepted proposals: 0

| Band | Input points | Used points | Point cap | Seed cap | Status |
|---|---:|---:|---|---|---|
| u | 0 | 0 | False | False | insufficient_points |
| g | 0 | 0 | False | False | insufficient_points |
| r | 0 | 0 | False | False | insufficient_points |
| i | 4184 | 4000 | True | True | tested_no_proposals |
| z | 1704 | 1704 | False | False | tested_no_proposals |
| y | 0 | 0 | False | False | insufficient_points |

- i rejection stages: duplicate_hypothesis=99, fewer_than_4_nights=505, fewer_than_6_visits=14946, fit_speed=79, span_under_7_days=6, validation_incomplete=1
- z rejection stages: fewer_than_4_nights=24, fewer_than_6_visits=7008

- Receipt timestamps unavailable in the canonical database.
- Accounting and briefing use separate read snapshots. Concurrent ingestion can explain differences.
- Candidate counts are screening results, and limits are preserved.


## Observational selection and measurement quality

- Validation: UNAVAILABLE
- Reason: Official context unavailable


## Recurring-object and extreme-measurement investigation

- Validation: UNAVAILABLE
- Reason: Official visit evidence unavailable


## Euclid scientific evidence

- Validation: PASS
- Evidence: `euclid-science/morning-20261228T143018873083Z/euclid-evidence.json`
- Evidence SHA256: `b23505ba1f50f55bc1c7d9819f65d71b14e8751b61f52bb4ab2f012fbf97262c`
- Rubin candidate publication: 20261228T081313306315Z
- Euclid production cycle: 20261227T190000544875Z
- Production cycle status: FAILED
- Published cycle inventory: UNAVAILABLE
- Retained evidence validation is independent of cycle completion.
- Current candidate objects: 1711

| Evidence category | Objects |
|---|---:|
| registered | 1708 |
| queried | 205 |
| base queried | 205 |
| catalog neighbours | 192 |
| verified raw catalog neighbours | 192 |
| image product metadata | 203 |
| supplementary evidence | 79 |
| verified linked supplementary evidence | 79 |

Raw query fingerprint results: VERIFIED=968

| Separation diagnostic | Objects with neighbour | Multiple neighbours in same catalogue |
|---|---:|---:|
| 0.1 arcsec | 127 | 4 |
| 0.3 arcsec | 162 | 7 |
| 0.5 arcsec | 166 | 8 |
| 1.0 arcsec | 169 | 11 |
| 2.0 arcsec | 179 | 79 |
| 5.0 arcsec | 191 | 179 |

| Instrument | Image metadata records | Distinct recorded URLs |
|---|---:|---:|
| NISP | 65310 | 23634 |
| VIS | 22720 | 8034 |
- Local FITS files named as coverage maps: 35
- Other candidate FITS files under raw/: 0
- These are filename diagnostics, not a verified science-image manifest.

| Recurring object | Candidate cohort | Registered | Queries | Neighbour records | Supplementary records |
|---|---|---|---:|---:|---:|
| 171400687965438218 | No | Not evaluated | — | — | — |
| 171400688690005109 | No | Not evaluated | — | — | — |
| 171400688900243944 | No | Not evaluated | — | — | — |
| 171400688907059710 | No | Not evaluated | — | — | — |
| 171400688958440208 | No | Not evaluated | — | — | — |
| 171400688978362651 | No | Not evaluated | — | — | — |
| 171400689320198854 | No | Not evaluated | — | — | — |
| 171400692070090059 | No | Not evaluated | — | — | — |
| 171400692070090172 | No | Not evaluated | — | — | — |
| 171400692198539389 | No | Not evaluated | — | — | — |

- Native redshift, classification, spectral-line and quality fields retained in evidence.
- Positional proximity is not a validated physical association.
- Missing query evidence is not a non-detection; no new acquisition or acceptance criteria.


## Radio follow-up opportunities

- Validation: UNAVAILABLE
- Reason: recurring_object_investigation not validated
- No referrals issued.


## Contemporary radio coverage — Orville

- Validation: UNAVAILABLE
- Coverage review mode: UNAVAILABLE
- Coordinated radio review: UNAVAILABLE
- Reason: recurring_object_investigation not validated
- Unavailable radio evidence is not a non-detection.


## Official Rubin operational chronology

- Validation: UNAVAILABLE
- Reason: observational_selection not validated


## Independent meteorological calibration

- Validation: UNAVAILABLE
- Reason: rubin_operations not validated


## Scientific evidence integrity

- Validation: REVIEW_REQUIRED
- Evidence: `integrity/morning-20261228T143018873083Z/integrity-evidence.json`
- SHA256: `545150e75e413e03f0d8a47b81717107e87c4d8fc21bcf5b54b0c2815a3f4262`
- Independently verified component sidecars: 2/7
- Cross-component checks passed: 0/0
- Sampled original Rubin file outcomes: {}
- Sampled original satellite file outcomes: {}
- Raw bytes independently replayed: 0 of budget 268,435,456

- Original-file replay is bounded, not a full raw archive replay or packet-level validation.
- Missing original files and deferred budget are explicitly distinguished from hash mismatches.


## Official Rubin telescope activity

- Direct acquisition refresh: FAILED_THIS_RUN; existing same-night evidence may be retained
- Verified overnight all-sky frames: 0
- Invalid sky receipts: 0
- First sky capture UTC: None
- Last sky capture UTC: None
- Automated sky image interpretation remains pending.

- Evidence status: UNAVAILABLE_OR_UNVERIFIED
- [Errno 2] No such file or directory: '/srv/research/data/rubin/meteorology/direct-observatory/visits/2026-12-27/LATEST.json'

## Cumulative scientific investigations

- Evidence status: VERIFIED
- Publication generation: 20261228T081313306315Z
- Generated UTC: 2026-12-28T08:14:52.186322+00:00
- Distant-object proposals: 0
- Extragalactic candidate groups: 1982
- Unclassified candidate objects: 1711
- Archive completeness: Unverified; source origins retain archive selections versus sampled streams
- Candidate lists are not astronomical discovery counts.

## Euclid production cycle

- Report UTC: 2026-12-27T19:21:25.535141+00:00
- Cycle status: FAILED

## Euclid engineering inventory

- Report UTC: 2026-12-27T23:00:00.238229+00:00
- integrity: PASS
- targets: 1712
- queries: 968
- catalog_sources: 6947
- catalog_matches: 6962
- image_products: 88030
- supplementary_records: 31566
- acquisition_attempts: 1257