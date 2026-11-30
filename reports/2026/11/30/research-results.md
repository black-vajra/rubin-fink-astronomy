# November 30 research results

The current evidence establishes post-repair alert receipt and a working corrected pilot. It does not establish a new object, a measured unknown orbit, a new mass, or calibrated distant-object sensitivity.

## Input populations

| Dataset | Stored measurements | Globally eligible | Newest observation UTC | Scope |
|---|---:|---:|---|---|
| Live pilot | 6,846 | 2,810 | November 28 02:42:21.743 | Received sampled/general-stream packets, not verified complete nights |
| Historical field selection | 10,549 | 4,933 | November 15 04:20:49.910 | Selected original packets from a full historical transfer; October 30–November 15 |

The live pilot contains 267 post-repair detections on November 27–28 UTC. These are across the stored sample, not in the current field's eligible i/z inputs. The bright-source report separately has 90 accumulated detections and 47 objects or ungrouped detections; these are not discovery counts.

## Full historical audit

Both filters were tested with points=4,000 and seeds=10,000 per trial radius. No point or seed budget was reached. Field radius is 0.5 degrees plus the existing 0.5 degree analysis buffer. Scientific cuts were retained.

| Terminal outcome per seed/radius hypothesis | i | z |
|---|---:|---:|
| Fewer than six independent visits after fitting | 10,478 | 1,806 |
| Fewer than four observing-night bins | 1,240 | 0 |
| Span under seven days | 6 | 0 |
| Fitted speed outside the model bound | 82 | 0 |
| Duplicate detection-set hypothesis | 138 | 0 |
| Independent-night validation incomplete | 1 | 0 |
| Accepted | 0 | 0 |
| Total tests | 11,945 | 1,806 |

All 3,584 eligible i and 1,349 eligible z measurements were used. Outcomes count repeated seed/radius hypotheses, not independent physical objects. [Machine-readable diagnostics](../../../../updates/2026-11-30/distant-watch-0.2.3/SNAPSHOT_RESULTS.json).

## Validation-incomplete association

Six i-band visits span 13.0111 days on four UTC-noon night bins. The fitted model at the 50 AU trial radius has reduced chi-square 1.6158. Withholding the first night leaves three training visits, below the four-visit gate. Three other withheld-night maximum residuals are 0.683, 0.559 and 0.692 arcseconds. No gate was relaxed to accept this association.

| UTC | RA, degrees | Dec, degrees | Detection ID |
|---|---:|---:|---|
| 2026-10-30 03:13:02.645 | 34.6025099454 | -5.2409941487 | 171141216008667210 |
| 2026-10-30 03:13:22.191 | 34.6024345931 | -5.2409628739 | 171141216142884937 |
| 2026-10-30 05:05:42.806 | 34.6009698172 | -5.2415089125 | 171141237266448394 |
| 2026-10-31 05:15:25.161 | 34.5814944943 | -5.2482185004 | 171145624615387237 |
| 2026-11-11 04:07:07.536 | 34.3715459538 | -5.3110690764 | 171193991451639891 |
| 2026-11-12 03:29:00.042 | 34.3532388742 | -5.3157321591 | 171198395163082771 |

These observations are an unvalidated association. The assumed 50 AU radius is not a measured distance. Image review, a physical orbit fit, reliable catalog context and independent follow-up remain needed. This diagnostic item is not a newly adopted primary target.

## External checks

- Fresh Fink history retrieval for the five component IDs returned the same six detections. Additional moving-source detections might have other IDs or need position/time searches. This lookup is not independent confirmation of Fink-sourced packets.
- SkyBoT returned an intermittent remote SIGBUS. The initial user run failed October 30; the repeated run failed October 31. Other responses reported no match. A service failure is retained as unchecked, not an empty catalog result.
- Three precise JPL identification requests returned HTTP 500 once and timed out twice. A coarse two-body first pass returned 5,438 uncertainty-inclusive entries; it does not establish an identification or a successful three-epoch exclusion. No API key was required or archived.
- A broader four-object Fink watchlist refresh timed out. No fresh successful response from that attempt is claimed.
- Fink warns of catalog-crossmatch disruption during the CDS incident. Empty classifications cannot be interpreted as novelty, and tag-based stream selection may be affected. A causal connection with the separate SkyBoT/JPL failures is unproven.

[Raw responses](../../../../data/snapshots/2026-11-30/) · [Checksums and origins](../../../../data/manifests/2026-11-30-research.json).

## Empirical controls and earlier work

Among 398 named-object/filter groups that pass non-catalog quality cuts when labels are masked in memory, only 2013 JB21 in i satisfies the six-visit/four-night/seven-day prerequisites in this field. It has seven visits, five nights and 8.0078 days, but no seeds pass the distant-model motion bound. It is not a demonstrated positive control for this model. Other controls with about 6.97 days fail the unchanged seven-day requirement.

Earlier QY297/WV203/CR7 Sun-only orbit fits and ED138 public-astrometry work remain separate, documented accomplishments. Today's fixed-radius pilot is not a replacement for those physical-orbit benchmarks. The primary named moving-object campaign remains QY297, WV203, CR7 and ED138.
