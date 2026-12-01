# Status · December 1, 2026

[Today's journal](../journal/2026/12/2026-12-01-rubin-journal.md), [results](../reports/2026/12/01/research-results.md), and [supplied host evidence](../reports/2026/12/01/host-validation.md) supersede earlier operating-state statements. No unknown-body discovery, measured unknown orbit or radio identification is established.

- After afternoon time away from Pots, archive catch-up returned 14,362 unique detections in 149 readable Avro files. Band counts exactly match the earlier supplied December 1 Fink statistics; complete-night transfer reconciliation remains unverified.
- The installed cumulative coordinator automatically indexes successful local receipts/live/historical inputs and regenerates separate science reports. First supplied run: 13,064 files, 310,957 unique source IDs, 46 quarantined tied conflicts, no ingestion errors or pending files. Data/versions persist; analysis uses 90 observed days and unchanged motion validation gates.
- Distant pilot: 3,901 eligible i points across 25 visits/11 nights/31.98 days, and 1,348 z points across 14 visits/6 nights/29.92 days. All points were used. The i-band seed cap was reached. No accepted proposals; the same prior six-ID association remains validation-incomplete.
- Extragalactic triage: 257,868 quality-screened detections, 2,157 scored object/filter groups, 477 passing groups/429 unclassified source IDs. Three watchlist histories match retained November 20 rows; science-image-high has five added observations and no older revisions/removals.
- User priority: optical/radio follow-up of g-band source 171193975370678326 from Pavilion, mean RA 10.017381, Dec -43.807847 degrees. No radio query or counterpart was established. [Handoff](../reports/2026/12/01/radio-handoff.md).

## Next gates

1. Original source errors, flags, catalog identity and science/reference/difference images for the priority optical candidate; survey-specific radio coverage/matching on Pavilion.
2. Fill recent observation-date gaps using the backfill planner. New Fink portal job submission remains manual; local cumulative processing after downloaded receipt is automatic. Do not equate topic retention with science-history retention or date requests with observing completeness.
3. Assess i-band computation limits without relaxing scientific acceptance. More independent epochs, catalog context and image review remain necessary for the old six-detection diagnostic item.
4. Continue PGC image/reference diagnostics and the unchanged four-named-object physical-orbit campaign.
5. Capture current installed sources/units and preserve the original raw data and live cumulative database durably. The uploaded review is not a full host/data backup.

The December 1 13:00 scheduled report was not separately reviewed. The new cumulative dashboard is a distinct confirmed run. Delivered code: [December 1 updates](../updates/2026-12-01/README.md); evidence checksums: [manifest](../data/manifests/2026-12-01-research.json).

---

# Status · November 30, 2026

[Today's journal](../journal/2026/11/2026-11-30-rubin-journal.md) and [research results](../reports/2026/11/30/research-results.md) supersede older operating-state statements below. No new discovery, measured unknown orbit, Planet Nine identification or mass measurement is established.

## Confirmed today

- Post-repair alert receipt is demonstrated through November 28 02:42:21.743 UTC. The supplied live database has 6,846 measurements, including 267 on November 27–28 UTC; these are not complete-night counts.
- Distant-watch 0.2.3 is installed on Pots. It corrects the angular-error floor, records rejection stages and input provenance, and separates incomplete validation from accepted proposals.
- The historical field selection contains 10,549 measurements and 4,933 eligible inputs. A run using all eligible data and non-truncating seed budgets produced zero accepted proposals after 13,751 seed/radius tests. One six-visit association remains validation-incomplete and catalog-unresolved. It is a diagnostic review item, not an adopted primary target.
- The report schedule is installed and its timers were confirmed in user output: 09:00 Eastern health check, 13:00 sequential science, bright collection 17:00–13:00. General collection is unchanged. The first scheduled 13:00 science result has not yet been reviewed.
- SkyBoT checks are intermittently failing remotely. Precise JPL identification requests failed; a coarse first pass does not establish identification. Fink's five component histories return the same six detections. Catalog absence is not demonstrated.
- CDS disruption affects Fink crossmatching; affected missing labels and selections require availability context. No connection between that incident and the separate SkyBoT/JPL errors is established.

## Next gates

1. Inspect the first 13:00 report and actual new-night input; distinguish sampled local receipt from verified bulk acquisition. Automated nightly bulk-transfer submission and explicit catalog-service health monitoring are not yet installed.
2. Inspect the six science/template/difference cutout sets and catalog context for the incomplete-validation diagnostic item. A physical orbit and independent follow-up are pending.
3. Continue the named primary moving-object campaign (QY297, WV203, CR7, ED138), earlier Sun-only physical-fit benchmarks, usable-footprint controls and uncertainty/false-association tests.
4. Resume same-filter extragalactic histories and reference/image interpretation. A fresh four-object API refresh today timed out; no unchanged-history conclusion follows from that failure.
5. Preserve IRAS–AKARI monitoring without unsupported identification or mass claims.

Earlier imported code under `src/` is retained as checksummed historical evidence. Current delivered sources are under [November 30 updates](../updates/2026-11-30/README.md). The [Pots deployment record](../reports/2026/11/30/host-validation.md) distinguishes terminal-confirmed installation from files not remotely captured. [Evidence inventory](../data/manifests/2026-11-30-research.json).

---

## Earlier dated status records

The material below is preserved history. Its statements about outage, schedules and pending work may have been superseded by later dated entries.

# Status · November 21, 2026

[Current review](../reports/2026/11/21/overnight-review.md): scheduled overnight reports completed; fresh public watchlist histories remain unchanged and statistics still end November 15. ED138 public MPC data are now acquired and a new historical prediction benchmark completed. PGC image-fit sensitivity was explored without a flare claim. [Journal](../journal/2026/11/2026-11-21-rubin-journal.md).

## Earlier November 20 status notes

# Status · November 20, 2026

Current moving-object addendum: work is restricted to QY297, WV203, CR7 and ED138. User-supplied Pots results confirm QY297's full-night JPL recovery (rank 1/235,039; 0.094 arcsec). New independent Sun-only fits predict withheld detections within 0.652 arcsec (QY297), 0.054 arcsec (CR7), and 0.539 arcsec (WV203 after three training dates). WV203's two-date fit fails badly and is retained as a control. Physical fitted-track all-alert ranking, planetary perturbations, global orbit uncertainty, usable footprints and ED138 astrometry remain pending. See [new report](../reports/2026/11/20/physical-orbit-watchlist/report.md) and [journal f](../journal/2026/11/2026-11-20f-rubin-journal.md). Earlier paragraphs below retain previous status observations and pending statements superseded by this addendum.

Later moving-object addendum: [2001 QY297 investigation](../reports/2026/11/20/qy297-investigation/report.md) retrieved ten catalog detections and checked them against JPL within 0.140 arcsecond. Simple angular fits failed the existing 60-arcsecond November 12 radius. QY297 is a published binary with an external system-mass benchmark; no new mass was measured. Full-night QY297 recovery remains to run against the Pots database using `bash tools/run-qy297-review.sh`. [Journal e](../journal/2026/11/2026-11-20e-rubin-journal.md) records this work. The paragraphs below retain earlier status observations; later dated reports supersede them.

Seven fresh Fink queries found no added or removed source IDs in four watchlist histories or two named slow-control histories compared with saved November 19 responses. November statistics still ended November 15.

The official repair notice last found earlier on November 20 was dated November 17. It described loss of pumped-coolant cooling capacity on November 15, safe camera shutdown and continued troubleshooting. No restart date was established in that check. This is a dated status observation, not a continuously updated operations feed.

The full compact export on Pots contained 1,043,458 unique valid sources across October 30–31 and November 5–15. Counts matched published statistics for those 13 dates. A July 16–November 15 request does not imply four months of continuous observations.

PGC 766016's latest i-band science flux is 1.477 times its earlier median, while difference flux is 0.981 times it. Template measurements rise alongside science measurements. This discrepancy requires image/reference/calibration review. The other watchlist sources remain in their dated reports.

Independent JPL known-orbit predictions recovered four out of four labeled later detections on November 19, with position errors 0.013–0.086 arcsec. Earlier empirical linear predictions failed; a WV203 quadratic prediction still missed by 122.979 arcsec, outside the preselected 60 arcsec radius. These successes and failures address different prediction methods. A 60 arcsec circle also admitted an unrelated detection in one JPL test.

Physical orbit fitting from our training data, verified usable detector footprints, ED138 astrometry integration, unknown-object linking and conditional size/mass work remain pending.

The repository has all five available journal files, including the original November 15 file containing an appended November 18 entry. It has the available analysis scripts and scientific snapshots, with original source checksums. It does not yet have the full Pots raw archive or a fresh export of installed host services. See `data/manifests/external-data.json`.

GitHub creation and publication of the initial archive were subsequently confirmed by the user's successful Pots terminal log. New changes prepared elsewhere still need installation and push from Pots.

Follow-on November 20 work: a broad discovery-triage scanner is implemented and checked on synthetic data and a 45-source real subset. The full million-alert run remains pending on Pots. See [scan methodology](EXTRAGALACTIC-SCAN.md).

PGC image/reference review retrieved all nine November 11/13/15 FITS cutouts. Both PGC and comparison object 313862200773574662 show increasing reported PSF shape moments alongside increasing science/template flux, with unchanged reported template date summaries. WCS orientation and mask interpretation remain gates for independent photometry. See the [investigation report](../reports/2026/11/20/image-reference/report.md) and the extended November 20b journal.

Session closeout: [journal g](../journal/2026/11/2026-11-20g-rubin-journal.md) records final archive preparation. The physical-orbit entry is journal f; the earlier QY297 entry e is retained separately. PGC quantitative reference diagnostics and follow-up source snapshots are now included in this checkout.
