# December 1 cumulative results

The on-demand archive retrieval and automatic cumulative local processing have been demonstrated on Pots. No discovery, measured unknown orbit or radio identification is established.

## Acquisition

Topic `ftransfer_lsst_2026-12-01_14476` returned 14,362 unique target-window detections in 149 readable Avro files. Band counts g=4,003, i=9,397, z=962 match the earlier supplied Fink December 1 statistics. There were no file errors, duplicate source IDs, withdrawals, future rows or out-of-window detections in this receipt. Independent transfer-job/offset reconciliation remains absent. [Receipt](catchup-retrieval-receipt.json).

The first cumulative run imported 13,064 files into 310,957 unique source IDs. Forty-six conflicting same-processing-epoch versions were excluded. The 310,911 active records include historical selections and sampled live streams; counts do not establish a complete recent week. [Coordinator manifest](pots-cumulative/report.json).

## Motion pilot

| Band | Eligible points | Visits | Nights | Elapsed days | Tests | Budget outcome |
|---|---:|---:|---:|---:|---:|---|
| i | 3,901 | 25 | 11 | 31.9766 | 15,641 | Seed limit hit; points not truncated |
| z | 1,348 | 14 | 6 | 29.9158 | 1,836 | Neither point nor seed limit hit |

No accepted proposals. The validation-incomplete 50 AU trial has exactly the six November 30 source IDs; withholding its first night leaves only three training visits. It is not a new association or measured 50 AU orbit. The field's total month-long span does not extend that diagnostic association beyond its November 12 final observation. [Full analysis](pots-cumulative/distant/reports/20261201T225903130905Z/report.json).

## Extragalactic triage and watchlist

Quality prescreening retained 257,868 detections. The scanner scored 2,157 object/filter groups and retained 477 groups/429 source IDs for review. Scores are heuristic; the table's fractional difference-flux range is not total-brightness percentage variation. [Results](pots-cumulative/extragalactic/results.json) · [All passing groups](pots-cumulative/extragalactic/shortlist.csv).

Priority source 171193975370678326 has g-band nightly difference flux of about 3.645, 6.399 and 22.403 microJy on November 13, November 15 and December 1. Its science-image flux also rises. Source 170666303733891176 supplies a longer i-band comparison (16 visits, nine nights). Neither has an independent catalog/image classification here.

The retained November 20 responses and December 1 queries have identical rows for PGC 766016 (8), quasar crossmatch (9), and AT 2019hkw (5). Science-image-high increases from 426 to 431 rows with five added IDs and no old row changes/removals. New observations occur November 27, November 30 and December 1. Recent local i-band difference flux remains around 62–64 microJy and does not pass this screen's variability cut. [Freshness and photometry](pots-cumulative/watchlist/report.json).

[Self-contained interpretation and plots](review.html) · [Original dashboard](pots-cumulative/index.html) · [Radio handoff](radio-handoff.md).
