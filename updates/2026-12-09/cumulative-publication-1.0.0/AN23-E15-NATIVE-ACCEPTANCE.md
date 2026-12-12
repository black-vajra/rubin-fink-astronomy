# AN.23-E.15 Native SableLinux acceptance

Date: 2026-12-12 UTC
Host: canonical Z890 SableLinux

Accepted runtime revision:
7611de29b81ba315993d121f4bd2ed25490d05d4

Status: native offline application acceptance PASS.
Production authorization: false.
Complete scientific migration: NOT YET ACCEPTED.

## Accepted engineering results

- Native runtime reconstruction and dependency validation.
- Network namespace isolation with privilege removal.
- Consolidated regression: 164 tests, zero failures or skips.
- Versioned deployment: 45 exact committed runtime artifacts.
- Full cumulative execution: 121.035 seconds.
- Unchanged-input replay: 0.314 seconds.
- All 45 deployment files unchanged after execution and replay.
- Zero generated Python bytecode files.
- All 18 selected stable scientific artifacts match Kubuntu.
- All 40 publication artifacts validated.
- Five scientific database tables logically equivalent.
- Durable publication state complete and reconciled.
- Euclid shortlist: 547 rows, 481 unique objects.
- Missing and corrupted authoritative selections rejected.
- Review archive: 35 scientific products and eight directories.
- Euclid offline cycle: four successful subprocesses.
- All 620 shared Euclid source files preserved.

The cumulative and Euclid offline deployment bytecode defect
is resolved without relaxing deployment integrity enforcement.

See NATIVE-DEPLOYMENT-IMMUTABILITY.md.

## Scientific publication

Generation: 20261211T234915982494Z

The exact publication manifest and artifact fingerprints are
recorded in the native acceptance receipts.

Bidirectional SQL content comparisons passed for:

- current: 317414
- files: 16714
- migration_source_paths: 13921
- origins: 335492
- versions: 326341

Scientific validation confirmed 12090 distant-field export
rows, 263198 extragalactic index rows, 38 validated scientific
artifacts, two derived databases, seven local links, four
watchlist objects, four retained retrievals and 463 photometry
rows.

## Scientific qualification

The native analytical snapshot physical fingerprint differs
from the Kubuntu baseline. The precise cause remains unverified.
Byte-identical analytical snapshot equivalence is not claimed.

The native and Kubuntu fingerprints remain available in their
respective scientific acceptance receipts.

## Euclid migration discrepancy

The shared operational Euclid database is byte-identical to
the earlier reconciliation candidate but has a smaller
scientific population than the later Kubuntu acceptance fixture.

Shared versus later Kubuntu fixture:

- queries: 195 versus 289
- catalog_sources: 1147 versus 1860
- catalog_matches: 1148 versus 1861
- image_products: 15222 versus 23434
- supplementary_records: 3362 versus 6138
- acquisition_attempts: 208 versus 334
- coverage_maps: 7 versus 7

Later Kubuntu operational records must be located, preserved
and reconciled. The later fixture is not assumed to represent
the complete final operational dataset.

## Remaining migration gates

1. Preserve and reconcile later Kubuntu Euclid records.
2. Verify acquisition credentials and collector runtime inputs.
3. Verify historical raw-alert ingestion completeness.
4. Reconcile archive and catch-up acquisition evidence.
5. Prepare native operational reporting and service definitions.
6. Verify final deployment selection, rollback and authorization.
7. Perform controlled operational activation.
8. Complete retrospective acquisition recovery.
9. Verify recovery and rollback before legacy retirement.

Offline software acceptance does not establish online broker
connectivity, API availability, operational reporting readiness
or complete historical ingestion.

Production remains unauthorized.

## Evidence

Thirteen verified native acceptance artifacts are retained in:

evidence/native-2026-12-12/

The accepted runtime implementation is unchanged by this
documentation-only checkpoint.
