# Rubin/Fink engineering freeze

Date: 2026-12-10
Host: Z890 Kubuntu (pots)
Checkpoint: Z890-MIG-004D.34-AN.23-FREEZE.2

## Executive decision

Temporarily suspend production acquisition and analysis
to complete the existing migration and release candidate.

Proceed with controlled engineering freeze followed by
controlled production changeover.

Target engineering window: 24–48 hours.
Acceptance criteria remain mandatory.

No new architectural features or unrelated development.

## Final operational checkpoint

The 13:00 Eastern science report completed successfully
at 13:00:48 EST.

Scientific result: AWAITING DATA.

No observations were present within the target
collection window.

Latest reported observation:
2026-12-09T07:56:12.993Z.

The final cumulative service execution before the
freeze completed successfully at 15:30:55 EST.

## Acquisition accounting

General archive: 13596 Avro files.
Quasar archive: 172 Avro files.

Since acquisition restoration on December 10 UTC:
- General: 283 additional files.
- Quasar: 21 additional files.

These file counts are not equivalent to unique
astronomical object counts.

## Suspension boundary

All timestamps UTC:

Acquisition stop requested:
2026-12-10T20:41:11.634885504Z

Acquisition stopped:
2026-12-10T20:41:12.728632956Z

Complete operational quiescence:
2026-12-10T20:41:13.312807786Z

All 21 Rubin units persistently masked.
All ten timers stopped.
No remaining user Fink client processes.

Original systemd definitions, drop-ins and activation
link inventory preserved.

## Scientific database preservation

Independent SQLite backup:
2965405696 bytes.

SHA256:
504483a6c5a2280401b6d827e8f3aa136e45efaccc560715d7831997d9ca0902

Database accounting:
- Files: 16714
- Versions: 326341
- Origins: 335492
- Current: 317414
- Conflicting measurements: 46
- Nonconflicting measurements: 317368
- Publication state records: 0

SQLite quick_check: PASS.
Foreign-key check: PASS.

Original operational database SHA256:
59beb73bcf6b9e3f5dcb917976f26ec4901a555bc1d15ab7a3b3883f0a1f757d

## Raw archive fingerprint manifests

General archive manifest SHA256:
8590cab388ee857faf707c1b3bdd1bc8cadce5c12bb703124fac6d81a0af246e

Quasar archive manifest SHA256:
046e5e3f19275414b7728f39d61cde27114a6a481478679536df25efdc20d408

## Existing operational failure

Euclid scheduled acquisition failed during the
supplementary stage on December 10 at 14:20:57 EST.

Registration, acquisition and queue stages returned zero.
Supplementary stage returned one.

The root cause has not been established.

Preserve failure evidence for the existing complete
Euclid runtime acceptance requirement.

Do not introduce unrelated architecture changes.

## Recovery obligations

Kafka committed offsets were not independently captured.

Use overlapping retrospective observation windows and
validate recovered packet accounting, timestamp coverage,
provenance and deduplication.

Completeness of retrospective recovery is not guaranteed.

The engineering freeze boundary is not evidence of
complete scientific observation coverage before shutdown.

## Local evidence

Private evidence directory:

~/rubin-freeze-20261210T203921Z

Contains systemd originals, raw archive manifests,
operational logs, database receipts and database backup.

Raw observations, private logs and database binaries
are not committed to Git.

## Development continuation

Previous candidate checkpoint:
af03b30b55fb9588c0a805f4fac346ebea58c5b3

Resume AN.23-E.7A:
Immutable analytical configuration audit.

Preserve yesterday's validated production fixtures.

Use the new 317414-measurement frozen baseline for
subsequent final acceptance testing.

Complete existing release requirements, mandatory native
SableLinux acceptance, deployment and rollback validation,
and controlled production changeover.
