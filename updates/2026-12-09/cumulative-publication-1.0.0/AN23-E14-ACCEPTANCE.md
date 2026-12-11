# AN.23-E.14 final production-scale acceptance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)

## Tested application revision

    c556d84a2feb59d0f4d25d513b5d994a3653b445

45 committed runtime artifacts reconstructed and verified.
109 engineering checkpoint artifacts verified.

## Frozen baseline

Scientific database SHA256:

    504483a6c5a2280401b6d827e8f3aa136e45efaccc560715d7831997d9ca0902

Database bytes: 2965405696.

Scientific population:

- Current measurements: 317414
- Files: 16714
- Migration source paths: 13921
- Origins: 335492
- Versions: 326341
- Tied conflicts: 46
- Active measurements: 317368

All 13768 frozen general and quasar alert files passed
complete fingerprint and inventory verification.

Verified raw alert bytes: 2095183324.

Four retained watchlist retrievals containing 463
photometry rows were migrated into the isolated fixture.

## Consolidated regression

- Candidate tests: 152 PASS
- Network-isolated acknowledgement tests: 13 PASS
- Coordinator tests: 10 PASS

The additional acknowledgement tests repeat coverage
from the consolidated suite under network isolation.

## Full scientific publication

Generation:

    20261211T122632662628Z

Manifest SHA256:

    9630a6604fb46f4dbce7977d0df5f111dfb26828600e3024b66c52b8460daf3d

Elapsed execution: 142.71 seconds.
Maximum resident memory: 143860 KiB.
Swap operations: zero.
Exit status: zero.

Published files: 40.
Published bytes: 56361371.

Both scientific child processes completed successfully.

Scientific validation accepted 38 artifacts,
two databases, seven local report links,
and four retained retrievals with 463 photometry rows.

All five scientific and provenance tables were
equivalent to the frozen baseline by bidirectional
distinct-row comparison and population counts.

Publication state was complete and agreed with
the authoritative selected generation.

## Scientific outputs

- Distant-object input: 12090
- Distant-object linkage proposals: 0
- Extragalactic index: 263198
- Scored groups: 2312
- Shortlisted object/filter groups: 547
- Unique shortlisted objects: 481

Shortlist entries are analytical candidates,
not confirmed astronomical discoveries.

## Unchanged-input replay

Elapsed execution: 0.26 seconds.
Exit status: zero.

A new durable attempt completed without creating
a new scientific generation.

All 40 scientific artifacts and the authoritative
selection remained byte-identical.

Scientific database tables remained equivalent.
The durable state row changed as designed.

## Euclid consumer

Actual deployed module imported under network isolation.

Verified authoritative shortlist:
547 groups representing 481 unique objects.

Missing selection, corrupted shortlist, incorrect
manifest digest and unselected generation tests passed.

No external acquisition was performed.

## Review export

The existing fail-closed regression passed.

An additional independent verifier initially assumed
that each declared product was a regular file.

The export contract deliberately includes both files
and directory trees. The application was not defective.

The corrected recursive inventory validator verifies
the exact declared subset, all 35 scientific files,
the original source manifest and private permissions.

Review archive bytes: 580998.

Review archive SHA256:

    156bc2cbfec3891528d2c4d0a8aa87d61c68f4fbacac95c045a64d79d8304535

No application modification was required.

## Execution evidence recovery

The original E.14D publication completed successfully.

A subsequent invocation correctly refused the already
modified acceptance database.

Investigation established that the physical database
change was attributable to publication state and SQLite
format metadata, with scientific tables preserved.

The original successful execution log was recovered.

Original log SHA256:

    ec95ac9ef9eb3d1788d86bf407948968a7b40ac4333cf0ba94d94238273687aa

## Operational preservation

All 21 Rubin units remain masked.

Operational database fingerprints and frozen database
fingerprint passed preservation checks.

No production service was activated.
No operational scientific dataset was modified.

## Remaining requirements

- Native SableLinux runtime and application acceptance.
- Complete authorized service execution.
- Operational configuration and service installation.
- Controlled production cutover and rollback.
- Retrospective acquisition recovery and reconciliation.

This offline production-scale rehearsal used the frozen
scientific database without attaching raw acquisition inputs.

Retained archive integrity does not establish historical
archive completeness or complete broker recovery.

## Status

AN.23-E.14: ACCEPTED.

Next milestone: native SableLinux acceptance.
