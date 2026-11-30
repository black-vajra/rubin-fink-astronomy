# Rubin journal · November 30, 2026

Today's work resumed the analysis of accumulated Rubin/Fink data, repaired the deployed pilot, tested fuller historical coverage, investigated one validation-incomplete association, and changed the Pots report schedule. Observation dates and job-generation dates are recorded separately throughout.

## Observatory recovery and fresh delivery

Rubin's November 28 operations update reported replacement cooling-system valve parts installed November 25, a successful pressure test the following morning, and resumed main-telescope observations on November 26. The Auxiliary Telescope shutter was repaired and being readied. This is the dated operations announcement, not proof of uninterrupted observing afterward. [Official weekly update](https://www.rubin.community/t/lsst-weekly-update-week-ending-2026-11-27/13010).

Pots' November 30 bright-source report contains 90 distinct detections and 47 objects or ungrouped detections, with no file errors. Its newest observation is November 28 at 02:42:21.743 UTC. Relative to the November 18 record of 60 detections/42 entries, these are net cumulative additions of 30 detections and five entries, not counts of new discoveries or necessarily counts of post-repair detections.

The live-pilot database supplied for audit contains 6,846 measurements. It includes 227 detections on November 27 UTC and 40 on November 28 UTC. Those 267 records establish received post-repair observations; they do not establish complete nightly coverage. Of all live-pilot measurements, 2,810 satisfy the linker's global eligibility cuts. None of the 33 eligible detections within the configured pilot field is post-repair.

## Engineering repairs and report provenance

Version 0.2.0 combined the 0.20 angular-error floor with errors expressed in degrees before multiplying by 3,600, yielding approximately a 720 arcsecond floor. Version 0.2.1 converts measurement errors to arcseconds before combining them with the 0.20 arcsecond floor. Focused numerical and synthetic regressions passed, followed by successful installation on Pots.

Version 0.2.2 added filter labels, independent visits, observing-night bins, temporal span, reasons for early termination, time-compatible pair diagnostics and report provenance. The live field has 25 i detections over nine visits/seven nights/10.0035 days and eight z detections over five visits/four nights/7.9621 days. The 222 time-compatible i pairs all fail the model's initial motion bound over the tested radius grid; the best excess over that bound is 193.0934 arcseconds. The z selection lacks six independent visits. Increasing a point budget alone cannot fix that sampled-input limitation.

The supplied distant-report HTML and JSON contain November 14 generation/observation dates, while current database runs and repaired reports contain November 30 run times and observations through November 28. The supplied clock/UTC helpers do not contain a frozen date. The precise cause of the earlier file mismatch remains undetermined; exact report paths and source hashes now make the outputs traceable. No claim is made that stale data were physically corrupted.

## Fuller archive selection and full-budget audit

The archive selector scanned all 10,439 historical Avro files and selected 10,549 distinct field detections: 7,364 i and 3,185 z, covering October 30 through November 15. These historical inputs are not post-repair full-night data. Selection preserves original packets, source schemas, coverage evidence and an explicit completion marker.

The validation database imported all 10,549 packets without errors: 1,414 with known Solar System associations and 9,135 without such an association. Global eligibility admits 3,584 i and 1,349 z measurements. The initial 3,000-point run omitted 584 eligible i detections and could reach seed limits. A later offline audit and Pots version 0.2.3 run used points=4,000 and seeds=10,000 per trial radius, reaching neither limit. There are zero accepted proposals after 11,945 i and 1,806 z seed/radius tests. Counts describe hypotheses, not physical objects. [Detailed audit](../../../reports/2026/11/30/research-results.md).

Version 0.2.3 preserves rejection-stage counts and retains incomplete-validation evidence separately from accepted proposals. It also records operator-declared archive provenance instead of universally labeling Avro input as a sampled stream. The installation and full validation run succeeded on Pots.

## Six-visit association: validation incomplete

One i-band association passes the preceding motion/fit/coverage checks under the 50 AU trial-radius assumption. It has six visits on four observing nights over 13.0111 days, with reduced chi-square about 1.616. Three observations occur on the first night; withholding that night leaves three training visits, below the existing requirement of four. The three other withheld-night tests have maximum residuals about 0.683, 0.559 and 0.692 arcseconds, within the unchanged 1.2 arcsecond limit. These tests reuse selected data and are not independent confirmation.

The trial radius is a model assumption, not a measured distance. No physical orbit, novelty, mass or Planet Nine identification has been established. The association remains a diagnostic review item from the preexisting deployed pilot, not a newly adopted primary research target.

SkyBoT initially failed with a remote SIGBUS at one epoch and returned no match at two others. Repeating the queries moved the crash to a different epoch. Successful empty responses do not establish novelty; the service failures remain explicitly unchecked. The crash was returned by the remote service, not a failure of Pots.

The user explicitly authorized NASA/JPL checks. Three precise JPL identification requests returned one HTTP 500 and two timeouts. A preliminary two-body pass returned a large uncertainty-inclusive list, unsuitable for definitive identification. No counterpart was established. API credentials are neither needed for this JPL endpoint nor included in this archive.

Fresh Fink queries for the five component object IDs return the same six detections and no additional ID-associated epochs in that response. Moving-source follow-up must also consider time-dependent positions and other IDs. Full science/template/difference image review and a physical orbit fit remain pending. No inquiry, discovery report or message was sent to researchers.

## Extragalactic work remains a separate priority

The supplied PGC 766016 report still contains six i-band measurements ending November 15. Earlier image/reference investigations and fit-choice sensitivity work are retained; the science/template rise is not treated as an independently confirmed flare. Object 313862200773574662 has a November 27 g-band detection; it must be compared with g-band history, not the earlier i-band brightening metric. A fresh four-object API refresh attempted today timed out; it is not an empty-history result or evidence that nothing changed.

## Reporting schedule installed on Pots

The user confirmed successful installation and seven passing checks:

- 09:00 America/New_York: collection-health check.
- 13:00: stop the windowed bright-source collector, then run the bright, distant-pilot and public-API/research reports sequentially.
- 17:00: existing bright-source collection start retained; its window now continues until 13:00 for delayed delivery. The general collector remains unchanged.

Three old individual science timers are disabled. Data with no current target-window observations are labeled awaiting data, historical outputs remain explicitly dated, and published broker statistics do not certify a download. Automatic nightly bulk-transfer submission is not installed by this schedule change. Pots must be running and online; no user-lingering or boot-policy change was made. The first scheduled 13:00 science result was not supplied during this closeout. The rollback-test message about an injected installation failure was expected test output; actual installation succeeded.

## Catalog-service disruption

The user supplied Fink's warning that the CDS cybersecurity incident affects crossmatching and other services. CDS publicly acknowledged protective shutdowns on October 28. Missing catalog labels must be interpreted in the context of availability; affected tag-based selections may also be incomplete. No causal link between this incident and the observed SkyBoT/JPL errors has been established. Catalog-service health still needs a separate explicit field in the reporting workflow; the newly installed scheduler checks freshness/availability but does not yet implement that catalog-health feature. [CDS notice](https://bsky.app/profile/cdsportal.bsky.social/post/3myx3gzqoak2w).

## Next objectives

1. Verify the first 13:00 coordinator report and actual new-night arrival, retaining sampled/full-transfer distinctions.
2. Inspect images and resolve catalog context for the validation-incomplete diagnostic association before interpreting it.
3. Continue the restricted primary moving-object campaign: QY297, WV203, CR7 and ED138. Today's deployed-pilot audit does not replace earlier Sun-only physical-orbit benchmarks or expand the primary target list.
4. Obtain suitable empirical distant-body controls, evaluate false associations and usable footprints, and validate held-out predictions.
5. Implement appropriate post-repair nightly bulk acquisition and provenance, then automate science processing against those verified inputs.
6. Resume same-filter extragalactic follow-up and retain the existing IRAS–AKARI watch without unsupported identifications.

[Evidence inventory](../../../data/manifests/2026-11-30-research.json) · [Pots deployment record](../../../reports/2026/11/30/host-validation.md) · [Update packages](../../../updates/2026-11-30/README.md).

## Version-control closeout

Today's preparation uses an isolated checkout based on GitHub main, preserving earlier uncommitted November 23 work in the original preparation checkout. Scientific source snapshots and all delivered repair/schedule sources are included, with checksums and a reproducible full-snapshot audit. Original imported source hashes remain intact. Publication must be verified against the remote commit; no successful push is asserted before that check.
