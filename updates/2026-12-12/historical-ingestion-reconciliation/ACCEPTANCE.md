# AN.23-E.17 — Historical ingestion reconciliation

Date: 2026-12-12 UTC
Host: Z890 SableLinux
Status: retained acquisition inventory reconciled
Production authorization: false

## Physical inventory

Total shared AVRO files: 27400

- Cumulative indexed acquisition files: 16714
- Historical archive files: 10439
- Catch-up selected files: 181
- Derived scientific exports: 56
- PSA001 research files: 10

All 16714 cumulative indexed files match their recorded
paths, sizes and SHA256 fingerprints.

Missing indexed files: zero.
Migration mappings verified: 13921.
Migration mapping anomalies: zero.

## Historical archive

Archive topic: ftransfer_lsst_2026-11-19_639723

All 10439 files decoded successfully.

Expected detections: 1043458.
Decoded packets: 1043458.
Unique detection identities: 1043458.
Duplicate identities: zero.
Missing historical index identities: zero.
Index identities absent from archive: zero.

Historical SQLite integrity passed.

## Combined scientific holdings

Historical identities: 1043458.
Cumulative identities: 317414.
Shared identities: 296236.
Historical-only identities: 747222.
Cumulative-only identities: 21178.
Combined unique detection identities: 1064636.

The compact historical dataset remains independently indexed.
Indiscriminate merging into the cumulative database is
prohibited pending schema-aware scientific integration.

## Catch-up selections

All 181 selected AVRO files decoded.
All 17230 packets match exact cumulative measurement versions.
No additional ingestion is required for these selected copies.

## PSA001 research data

Ten files contain 721 packets:

- Exact cumulative measurement versions: 5.
- Same epoch, different detection payload: 248.
- Unknown cumulative identity: 468.

All 716 nonexact packet occurrences have corresponding
historical identities.

Unaccounted research identities: zero.

The original research packets and acquisition metadata remain
preserved. The 248 payload differences require separate
scientific interpretation and are not silently normalized
or imported into the cumulative database.

## Architectural decisions

Retain historical, cumulative and experimental research
datasets with their distinct provenance and purposes.

Derived scientific AVRO exports are excluded from acquisition
ingestion.

Historical compact packets must not overwrite richer
cumulative payloads or introduce artificial conflicts.

## Acceptance limitations

This checkpoint establishes retained file reconciliation
and historical packet identity coverage.

It does not establish:

- Field-level equivalence of every historical indexed payload.
- Scientific equivalence of the 248 differing research payloads.
- Continuous observatory coverage.
- Completeness of acquisition during operational outages.
- Completion of retrospective acquisition recovery.

The operational cumulative database remains byte-identical
to the frozen migration checkpoint.

No scientific database ingestion or modification occurred.
Production services remain unauthorized.
