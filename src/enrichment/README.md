# Rubin Historical Scientific Enrichment

## Purpose

Recover and access supplemental astronomical metadata
without overwriting canonical scientific observations.

Developed under PSA-001 on 2026-12-05.

## Components

- schema-v1.sql
  Independent SQLite enrichment database schema.

- compatibility.py
  Restrictive seven-field null-versus-absent policy.

- import_pilot.py
  Checksum-verified transactional pilot importer.
  Defaults to dry-run. Explicit --apply required.

- enriched_reader.py
  Read-only, version-aware scientific access.

- test_compatibility.py
  Source compatibility tests.

- test_database.py
  In-memory conflict, integrity and rollback tests.

- test_reader.py
  Read-time enrichment resolution tests.

## Operational databases

Canonical observations:
~/rubin-live/cumulative/measurements.sqlite3

Supplemental metadata:
~/rubin-live/enrichment/enrichment.sqlite3

## Verified pilot results

Fink topic: ftransfer_lsst_2026-12-05_385911

- Downloaded unique detections: 721
- Matched original detections: 248
- Compatible source measurements: 248
- Imported ssSource records: 17
- Imported xm records: 248
- Total enrichment records: 265
- Registered acquisition files: 10
- Conflicts: 0
- Repeat-import insertions: 0
- Operational reader validation: PASS
- Readable enriched detections: 248
- Excluded enrichment: 0
- Unavailable observations: 0

## Scientific integrity policy

Original observations and raw acquisition evidence
must remain preserved.

Enrichment is associated with an exact observation
identifier, processing timestamp and canonical
payload SHA256 fingerprint.

Stale, corrupted or conflicting enrichment must not
be silently incorporated into scientific analysis.

Catalog metadata availability does not establish
a confirmed astronomical association.

## Current limitations

The importer is specific to the PSA-001 pilot.

Production scanners do not yet consume enrichment.

Comprehensive importer failure-injection tests
remain outstanding.

The reader uses independent database read snapshots.

Bulk historical reacquisition is deferred.

Raw mpc_orbits and diaObject structures remain
preserved but are not yet indexed by this layer.

Future acquisition schema safeguards remain pending.
