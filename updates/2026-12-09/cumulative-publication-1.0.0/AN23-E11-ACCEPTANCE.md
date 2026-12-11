# AN.23-E.11 Euclid runtime and cycle provenance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)
Candidate: cumulative-publication-1.0.0

## Runtime assembly

The six supporting Euclid Python modules and schema.sql
were imported byte-for-byte from the committed src/euclid
implementation.

The candidate coordinator now records:

- Selected cumulative generation identity.
- Selected generation manifest fingerprint.
- Shortlist SHA256.
- Shortlist group count.
- Unique object count.

The original standalone shortlist selection interface
remains available.

Observed Python dependency versions are preserved in
deploy/euclid/requirements-observed.txt.

## Offline acceptance

A private copy of the operational Euclid archive and
a consistent SQLite backup were used.

The actual coordinator and subprocesses executed within
an isolated network namespace containing only loopback.

Completed stages:

1. Registration.
2. Cached footprint coverage processing.
3. Base acquisition queue planning.
4. Supplementary acquisition queue planning.

All four subprocesses returned zero.

Nine existing Euclid unit tests passed.

Accepted cumulative input:

    Generation: 20261210T012921835093Z
    Manifest SHA256:
    9f4514731e03741223bd73efefc9091e3ee1a6dd82338f2bcae0025a29fa183a

Shortlist groups: 540.
Unique shortlist objects: 475.

Accepted offline cycle:

    20261211T024420306830Z

Cycle status: COMPLETE.

## Scientific inventory

Targets: 485
Queries: 289
Catalog sources: 1860
Catalog matches: 1861
Image products: 23434
Coverage maps: 7
Supplementary records: 6138
Supplementary occurrences: 6164
Acquisition attempts: 334
Shortlist registrations: 3268

Base queue:

    COMPLETE: 183
    READY: 225
    RETRY_PENDING: 21

Supplementary queue:

    COMPLETE: 1484
    READY: 9124
    RETRY_PENDING: 50

Existing acquisition and scientific record counts
were preserved by the offline cycle.

SQLite integrity and foreign-key validation passed.

## Supplementary failure investigation

The December 10 production cycle encountered two
spectroscopic line-feature retrieval read timeouts.

Thirteen of fifteen selected batches completed.

Fifty supplementary queue entries remained retry pending.

The existing retry mechanism was inspected and retained.
No network timeout or retry policy changes were made.

## Interpreter boundary correction

The initial acceptance harness attempted to import the
Rubin scientific validator using the Euclid interpreter.

That import failed because fastavro is not installed
in the Euclid environment.

The corrected acceptance used the Rubin interpreter for
cumulative input verification and the Euclid interpreter
for Euclid runtime operations.

No additional package installation was necessary.

## Evidence

Versioned receipt:

    evidence/EUCLID-OFFLINE-ACCEPTANCE.json

Private acceptance workspace:

    ~/.rubin-AN23E11C.hMvE673x

Acceptance log:

    ~/rubin-freeze-20261210T203921Z/
    AN23-E11C1-offline.tdbXuVJU.log

## Operational preservation

Operational Euclid archive and database fingerprints
remained unchanged.

Operational Rubin database fingerprints remained unchanged.

All 21 Rubin units remain masked.

## Limitations

This acceptance establishes offline orchestration and
provenance, not live Euclid network acquisition success.

The cumulative fixture predates the strengthened
watchlist artifact contract.

Observed dependency versions do not constitute a hashed
native SableLinux runtime lock.

The test established preservation of scientific table
counts, not complete row-by-row database equivalence.

The recorded shortlist fingerprint identifies the
validated input. The registration subprocess still
reads the original generation path. Immutable deployed
generation handling remains a release requirement.

Native runtime reconstruction and final consolidated
acceptance remain outstanding.

## Next requirement

AN.23-E.12 — Atomic raw alert acquisition integrity.
