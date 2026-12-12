# AN.23-E.16 — Final Euclid data reconciliation

Date: 2026-12-12 UTC
Host: canonical Z890 SableLinux
Status: PASS
Production service authorization: false

## Preservation and reconciliation

The final Kubuntu operational Euclid dataset was recovered
from a read-only LUKS mapping and ext4 mount without journal
replay. The obsolete Python virtual environment was excluded.

All 940 scientific files were preserved and hash-verified.

Both databases passed SQLite integrity and foreign-key checks.

Comparison of all 13 tables established:

- No shared-only database records.
- No missing shared files.
- No conflicting existing scientific payloads detected.
- 618 original files byte-identical.
- 320 additional files.
- Two changed files: database and latest status report.

All 123 modified queue records passed transition validation:

- Base READY to COMPLETE: 60.
- Supplementary READY to COMPLETE: 59.
- Supplementary READY to RETRY_PENDING: 4.
- Anomalies: zero.

No database merge was required.

## Promotion

Atomic directory exchange completed successfully.

Promoted dataset:
/srv/research/data/euclid

Promoted database SHA256:
1e3d288bbc7cc0bc1c20ddd4944f80bf2e9d3768e09e6d09ca711120586e5d31

Rollback dataset:
/srv/research/staging/.euclid-promotion.WQbrshbX/euclid

Independent preservation copy:
/srv/research/staging/.euclid-final-legacy.VSHQ2qv1/euclid

All 940 promoted files and 620 rollback files verified.

Promoted ownership: UID 1001, GID 3000.
Directory permissions: 2770.
File permissions: 0660.

## Accepted scientific inventory

- Queries: 289
- Catalog sources: 1860
- Catalog matches: 1861
- Image products: 23434
- Supplementary records: 6138
- Acquisition attempts: 334
- Coverage maps: 7

All 289 raw query responses and seven coverage maps
were verified against their recorded fingerprints.

## Rollback restrictions

The earlier dataset is retained and must not be deleted.

A reverse atomic directory exchange is only permissible
after writer quiescence and verification of both datasets.

Once new operational acquisitions occur, reversal requires
additional reconciliation to prevent scientific data loss.

## Remaining requirements

Native Euclid online execution has not yet been accepted.
Historical Rubin raw-alert ingestion completeness remains
unverified. Operational services remain frozen.
Legacy retirement remains unauthorized.
