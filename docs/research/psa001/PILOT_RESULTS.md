# PSA-001 Historical Recovery and Enrichment Pilot

Date: 2026-12-05
Host: Pots (Z890)
Fink batch: 684
Topic: ftransfer_lsst_2026-12-05_385911

## Historical acquisition

- Downloaded unique detections: 721
- Original recovery targets: 248
- Matched original targets: 248
- Additional non-target detections: 473
- Missing original detections: 0
- Duplicate identifiers: 0
- Verified Avro files: 10
- File errors: 0

Requested structures:

- diaSource
- ssSource
- xm
- mpc_orbits
- diaObject

## Schema compatibility

All 248 processing timestamps agreed exactly.

Initial strict source equality failed for all targets.
Differences were confined to seven fields:

- mixedInstruments
- pixelFlags_spike
- templateInstrument
- templateMjdMax
- templateMjdMean
- templateMjdMin
- templateVersion

All 248 observations passed null-compatible comparison.
No non-null normalized source differences were found.
No SSO identity conflicts were detected.

A restrictive seven-field compatibility policy was
subsequently implemented and passed ten unit tests.

## Independent enrichment database

Runtime database:
~/rubin-live/enrichment/enrichment.sqlite3

Schema version: 1

Initial import verified:

- Distinct enriched detections: 248
- ssSource records: 17
- xm records: 248
- Total supplemental records: 265
- Registered acquisition files: 10
- Conflicts: 0
- Unambiguous records: 265
- SQLite integrity check: ok

Repeat-import validation:

- Existing records recognized: 265
- Additional records inserted: 0
- Status: PASS

The canonical measurements database was accessed
read-only by the importer.

## Architectural principles

Original scientific observations remain preserved.

Supplemental metadata is stored independently and
linked to the exact canonical observation version,
processing timestamp, payload fingerprint and
recovered acquisition provenance.

Original raw Avro packets remain authoritative.

## Limitations and remaining work

- Pilot success does not establish universal
  historical archive availability.
- Cross-match metadata presence is not proof of
  successful astronomical association.
- Compatibility applies to normalized source fields.
- Additional non-target observations remain unreconciled.
- Negative transaction and rollback tests remain pending.
- Read-time canonical fingerprint verification is
  required before scientific use of enrichment.
- Bulk historical reacquisition is deferred.
- mpc_orbits and diaObject remain preserved in raw Avro.


## Final operational reader validation

Timestamp: 2026-12-05T22:59:12Z

Status: PASS

- Target detections: 248
- Readable observations: 248
- Accessible ssSource records: 17
- Accessible xm records: 248
- Excluded enrichment: 0
- Unavailable observations: 0
- Database write access: false

The historical acquisition, compatibility validation,
supplemental storage and version-aware retrieval
pipeline has been demonstrated end to end.

The production acquisition and scientific scanner
integration phases remain separate engineering tasks.
