# AN.23-E.10 production watchlist migration acceptance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)
Candidate: cumulative-publication-1.0.0

## Accepted utility

    deploy/shared/migrate_watchlist.py

Verification-only operation is the default.

Arguments:

    --source
    --destination-parent
    --source-checksums
    --apply

The destination is watchlist-cache-v2 beneath the
specified destination parent.

All four source retrievals must pass strict scientific
validation before publication.

A complete destination cache is constructed privately
and published atomically without replacing an existing
destination.

Existing destinations are accepted only when verified
against the original migration inputs and provenance.

## Production input accounting

Frozen legacy cache:

    170653056044630027: 5 rows
    171141216913588260: 8 rows
    313774266976305153: 14 rows
    313862200773574662: 436 rows

Total: 463 rows across four configured targets.

Historical December 7 fixture: 455 rows.
Current frozen December 10 cache: 463 rows.

Original response bytes, retrieval epochs, metadata
values and comparison accounting are preserved.

Original metadata byte fingerprints are recorded in
migration provenance. Destination metadata JSON is
serialized according to the accepted storage format.

No metadata normalization was required.

## Acceptance

- Verification-only operation: PASS.
- Complete local migration: PASS.
- Local idempotent replay: PASS.
- Complete shared migration: PASS.
- Shared idempotent replay: PASS.
- All 463 scientific records preserved.
- All 16 published file fingerprints preserved on replay.
- Nine shared directories with mode 2770.
- Sixteen shared files with mode 0660.
- All shared artifacts owned by research GID 3000.

Eight rejected failure scenarios:

1. Changed frozen response.
2. Scientifically inconsistent retrieval.
3. Missing source metadata.
4. Unexpected source artifact.
5. Symbolic link source.
6. Incompatible existing destination.
7. Corrupted existing destination.
8. Interrupted partial migration.

Successful retry after interrupted migration: PASS.

## Shared-storage correction

The initial shared migration attempt mixed local and
shared storage policies within the staged cache.

The outer atomic publisher rejected inconsistent group
ownership and removed the unpublished staging tree.

E.10C.1 corrected nested retrieval publication to use
the destination's storage policy and preserve setgid
inheritance.

All eight failure scenarios were rerun successfully.

No underlying storage policy was weakened.

## Evidence

Versioned receipt:

    evidence/WATCHLIST-MIGRATION-ACCEPTANCE.json

Private acceptance workspace:

    ~/.rubin-AN23E10C1.5K2RZC1p

Shared acceptance workspace:

    /srv/research/staging/.watchlist-migration-xZAxrv9W

Frozen source manifest:

    ~/rubin-freeze-20261210T203921Z/
    watchlist-legacy-frozen.x6Ai43UB.sha256

Acceptance log:

    AN23-E10C1-acceptance.x3txjt9q.log

## Operational preservation

All 21 Rubin units remain masked.

Legacy cache fingerprints: PASS.
Operational database fingerprints: PASS.
Frozen database fingerprint: PASS.

The production versioned cache has not been created.

## Limitations

Migration requires quiescent acquisition and
cumulative writers.

The utility is not a cache merge or downgrade tool.

Abrupt process termination may leave an unpublished
staging directory requiring inspection.

Actual production migration and native SableLinux
acceptance remain pending controlled deployment.

## Next requirement

AN.23-E.11 — Euclid runtime and cycle provenance.
