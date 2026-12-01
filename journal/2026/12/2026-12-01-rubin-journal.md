# Rubin research journal · December 1, 2026

Reporting day: America/New_York. Observation and service timestamps below are UTC. This entry records only the Rubin work and the agreed radio-project handoff; it does not assert a deployment or radio measurement from the separate project.

## Goals and operating constraint

Review the night ending December 1, support the regular morning switch from Pots/Kubuntu to Sable, recover stored Rubin/Fink observations after returning, and automatically accumulate scientific evidence instead of analyzing isolated nightly databases. Preserve both moving-object and extragalactic work.

## Verified acquisition and installation

- The morning health receipt showed 126 target-window general detections and five bright-stream detections. Both collectors were active, with no readable-file errors. These streams may overlap and are not complete-night acquisitions.
- After Pots was offline during the afternoon, the Fink portal prepared batch 529 and topic `ftransfer_lsst_2026-12-01_14476`. Supplied portal logs reported the schema accepted, data sent and the job ended. The saved operator-side configuration selected diaSource, ssSource and xm, without image cutouts or embedded histories.
- Catch-up retrieval returned 14,362 unique current detections from 149 readable Avro files, all in the November 30 22:00–December 1 14:00 UTC observation window. No duplicate, withdrawn, future or out-of-window rows were reported. Counts by band were g=4,003, i=9,397 and z=962, exactly matching the morning December 1 Fink statistics entry. This is a consistency check, not independent final-job/offset reconciliation or proof of complete coverage.
- The catch-up program's separate per-topic analysis database exposed a design gap: one night's data could not meet multi-night motion requirements and repeated nightly runs would not accumulate a baseline. The new cumulative coordinator corrects this by retaining a durable versioned evidence store and rebuilding derived analyses from its current valid records.
- User-supplied installer/screenshot output and the uploaded cumulative review confirm that the coordinator was installed and ran on Pots. The service checks after user-manager startup and every 15 minutes after its prior invocation finishes. Existing collection and 09:00/13:00 scheduling are retained. Automatic **new Fink job submission remains unimplemented**; the portal request is manual. Local ingestion and report generation after receipt are automatic.

## Cumulative inventory

The first supplied run began December 1 22:57:51 UTC and imported 13,064 files with no ingestion errors or pending files. It contains 310,957 unique source IDs. Forty-six tied conflicting source versions were quarantined, leaving 310,911 active records. Original raw files and live databases remain on Pots; the uploaded review contains reports, logs and public API responses, not the underlying Avro archive.

The coordinator retains imported versions and origins, excludes withdrawals/conflicts, preserves exact integer IDs, and analyzes the last 90 observed days. This longer window allows the unchanged >=7 elapsed-day gate to be met when observations revisit a field. Seven consecutive calendar dates alone need not span seven days. The local record remains sparse on several recent dates; no seven-complete-night claim is established.

## Distant-field analysis

The existing pilot field and 0.5-degree analysis buffer are unchanged. The four named moving-object research targets remain QY297, WV203, CR7 and ED138; the pilot does not replace their physical-orbit benchmarks.

| Filter | Eligible points used | Independent visits | Night bins | Span, days | Seed/radius tests | Seed cap hit |
|---|---:|---:|---:|---:|---:|---|
| i | 3,901 | 25 | 11 | 31.9766 | 15,641 | Yes |
| z | 1,348 | 14 | 6 | 29.9158 | 1,836 | No |

No point limit was reached; no proposal was accepted. The i-band computation is seed-limited and cannot be called exhaustive. Zero proposals is not a planet exclusion or sensitivity measurement.

The validation-incomplete 50 AU trial has **exactly the same six detection IDs** as the November 30 record. It spans 13.0111 days and ends November 12. Its reduced chi-square is 1.6158; the completed held-out checks have maximum residuals about 0.683, 0.559 and 0.692 arcsec. Withholding the first night leaves three training visits, below the unchanged four-visit validation requirement. It remains the same unresolved diagnostic association, not a new object, accepted track, measured distance or orbit. More seed tests alone cannot supply its missing independent validation epochs.

## Extragalactic results

The input quality screen retained 257,868 of 310,911 active local detections. The unchanged triage scored 2,157 object/filter groups; 477 groups representing 429 source IDs passed its exploratory variability cut. These are unclassified review entries, not confirmed extragalactic objects or discoveries. The index omits formal errors after quality prescreening; the score is not significance. Its fraction is the signed nightly difference-flux range divided by the median absolute nightly difference flux, not a percentage increase in total brightness.

Two retained examples were selected for follow-up, not scientific confirmation:

- **171193975370678326, g:** three sampled nights (November 13, November 15, December 1), with nightly difference flux approximately 3.645, 6.399 and 22.403 microJy, and rising science-image flux. The user specifically elevated this source as a priority optical/radio test case.
- **170666303733891176, i:** 16 visits over nine nights, with a generally increasing difference-flux series from about 3.712 to 7.882 microJy and intervening fluctuations. It is an additional review example, not a newly identified extragalactic object.

All four existing watchlist queries succeeded. An explicit comparison of the retained full November 20 responses with the new responses found:

| Target | November 20 rows | December 1 rows | Added IDs | Revised/removed prior rows | Latest returned observation UTC |
|---|---:|---:|---:|---:|---|
| PGC 766016 | 8 | 8 | 0 | 0 | November 15 05:31:12.579 |
| Quasar crossmatch | 9 | 9 | 0 | 0 | November 15 05:30:32.245 |
| Science-image high | 426 | 431 | 5 | 0 | December 1 03:54:47.159 |
| AT 2019hkw | 5 | 5 | 0 | 0 | November 15 00:35:36.762 |

The coordinator's first-run `added_ids` arrays establish its own cache baseline; they are not all newly observed objects. Science-image-high added observations on November 27, November 30 and December 1. Its recent local i-band nightly difference flux stays about 62–64 microJy and fails this triage's variability threshold. PGC's science/template/reference discrepancy remains an image-level investigation; no flare has been confirmed.

## Radio-project handoff

The user intends API acquisition/indexing and catalog monitoring on HP Pavilion, with heavier computation possible later on Z890. For source 171193975370678326 the retained optical mean position is RA 10.017381127789125 degrees, Dec -43.807846879181966 degrees. This is a search-center summary, not an epoch-specific motion solution.

The handoff requires survey coverage, positional counterpart searches with survey-specific uncertainties/resolution, radio observing frequency/epoch/sensitivity, and image/blending review. No radio API query, counterpart, radio flux, classification or non-detection limit was established here. Preserve this boundary between the two projects.

## Verification, artifacts and next work

Ten cumulative behavioral tests and a real-backend synthetic test passed before delivery. The integration test combined old and new packets into seven visits across eight days, exercised both science branches and idempotency, then introduced a withdrawal and confirmed that rebuilt coverage shrank. The catch-up package passed eleven offline checks. systemd syntax was checked with the test host interpreter path substituted; actual installation/execution on Pots was subsequently evidenced by user output and uploaded reports.

1. Review the priority optical candidate's original errors/flags, catalog identity and science/reference/difference cutouts; prepare the Pavilion radio comparison.
2. Fill recent data gaps with the included eight-night backfill planner, without inferring continuous coverage from a submitted date range.
3. Assess i-band seed exhaustion while keeping validation requirements fixed; obtain additional independent epochs for the old six-detection association before any acceptance claim.
4. Continue PGC image/reference diagnostics and the established named-object physical-orbit campaign.
5. Capture current installed host unit/source hashes and preserve the original raw archive durably; current report receipts do not substitute for a complete host/data backup.

[Research review and plots](../../../reports/2026/12/01/review.html) · [Results](../../../reports/2026/12/01/research-results.md) · [Pots verification](../../../reports/2026/12/01/host-validation.md) · [Radio handoff](../../../reports/2026/12/01/radio-handoff.md) · [Delivered code](../../../updates/2026-12-01/README.md) · [Checksums](../../../data/manifests/2026-12-01-research.json).
