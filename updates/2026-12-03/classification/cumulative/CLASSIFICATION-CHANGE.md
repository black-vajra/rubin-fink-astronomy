# Shared identity/classification update

This patch introduces `src/shared/rubin_identity.py` as the canonical
implementation and ships byte-identical runtime mirrors beside standalone
applications.

Changes:
- Shared positive signed-64-bit identifier validation; booleans, floats,
  whitespace, negative values, zero (for object/SSO IDs), and overflow are
  rejected as identity evidence.
- `known_sso` recognizes valid `diaSource.ssObjectId`,
  `ssSource.ssObjectId`, and nonblank `ssSource.designation`.
- Normalized records retain the selected SSO ID, all distinct SSO IDs,
  designation, and evidence-source labels.
- Live Avro ingestion reports four disjoint classes:
  `known_sso_with_oid`, `known_sso_without_oid`, `non_sso_with_oid`,
  `non_sso_without_oid`. The misleading `unassociated` counter is removed.
- Extragalactic scanning gives every missing/invalid object ID its own
  non-object key and excludes it from object-level scoring.

No historical database or raw Avro archive is modified by these source
changes. Deployment and archive revalidation remain separate operations.
