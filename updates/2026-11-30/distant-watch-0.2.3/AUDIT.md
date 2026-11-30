# Full archive audit — November 30, 2026

Source: rubin-archive-audit-20261130T163554Z.sqlite3, opened read-only and analyzed using an in-memory copy. Output details are in SNAPSHOT_RESULTS.json. This is historical coverage from October 30–November 15, not post-repair full-night data.

## Using all eligible measurements

The database holds 10,549 measurements. 4,933 satisfy existing global eligibility: 3,584 i-band and 1,349 z-band. All were analyzed with a 4,000-point per-filter limit and a 10,000-seed per-radius limit. No point or seed limit was reached. Scientific thresholds and the trial-radius grid were retained.

| Terminal seed outcome | i | z |
|---|---:|---:|
| Fewer than six independent visits after fitting | 10,478 | 1,806 |
| Fewer than four observing-night bins | 1,240 | 0 |
| Span under seven days | 6 | 0 |
| Fitted angular speed outside model bound | 82 | 0 |
| Duplicate detection-set hypothesis | 138 | 0 |
| Independent-night validation incomplete | 1 | 0 |
| Accepted seed hypotheses | 0 | 0 |
| Total seed/radius tests | 11,945 | 1,806 |

Counts are seed/radius tests and include repeated detection sets; they are not physical-object counts. No accepted proposals were found. This does not establish distant-object sensitivity or exclude planets.

## One hypothesis needs further validation

One i-band hypothesis contains six visits on four UTC-noon night bins, spanning about 13 days, under the 50 AU trial-radius model. That radius is an assumed search input, not a measured distance. Its full-fit reduced chi-square is about 1.616.

The first night contains three measurements. Withholding that night leaves only three training visits, below the existing requirement of four. The original implementation stopped there. Testing the three other withheld nights gives maximum residuals about 0.683, 0.559 and 0.692 arcseconds, within the unchanged 1.2 arcsecond held-out limit. These checks reuse the selected data and are not independent confirmation.

This is an unvalidated association. Its unknown catalog status does not establish novelty. It needs a catalog comparison across epochs, image checks, a physical orbit fit and independent or withheld additional observations. The new report retains it separately from accepted proposals. The provided catalog helper checks three epochs with the existing SkyBoT implementation and retains failures as unchecked; a nearby catalog object is not automatically an identity match.

## Known controls

There are 398 named-object/filter groups passing the same non-catalog quality cuts when known-object labels are masked in memory. Only 2013 JB21 in i passes the six-visit, four-night and seven-day prerequisites: seven visits, five nights, 8.0078 days. Its positions produce no admissible seeds in the distant-body model, with a minimum excess over the motion envelope of approximately 1,104.8 arcseconds. It is not a demonstrated positive control for this model. Several other controls fail the strict seven-day prerequisite by less than one hour; the cut has not been changed to make them pass.

Empirical positive-control recovery for the distant-body model remains unestablished. Synthetic recovery validates implementation behavior only.

## Changes in version 0.2.3

- Retains terminal rejection-stage counts for tested seed/radius hypotheses.
- Evaluates every testable withheld night even when another night lacks enough training measurements.
- Separates incomplete-validation review evidence from accepted proposals; no cut is relaxed.
- Permits an explicit bounded point budget up to 10,000, so the 3,584 i-band measurements can be tested without truncation.
- Records operator-declared Avro input kinds, replacing the inaccurate universal sampled-stream label. Completeness still depends on the archive manifest and observing coverage.
- Adds a validation launcher using points=4,000, seeds=10,000 and archive-selection provenance, plus a separate catalog-review helper.

Tests passed: numerical units and fit rejection; real Astropy temporal and visit gates; synthetic parallax recovery; stationary-source rejection; concentrated-night validation-incomplete regression; all supplied archive measurements with exact rejection accounting; finite JSON, review HTML and archive provenance. All snapshot analysis ran on an in-memory database, preserving the uploaded database.

## Next objectives

1. Resolve the unvalidated association's catalog status and inspect its images before interpreting it.
2. Obtain an appropriate distant-body positive control with sufficient observed coverage, then test held-out prediction and false associations.
3. Fit physical orbits with observer motion and uncertainty before discovery claims.
4. Obtain post-repair full-night transfers to supplement the live sample, preserving source provenance and coverage.
5. Resume same-filter extragalactic follow-up independently of the moving-object validation work.
