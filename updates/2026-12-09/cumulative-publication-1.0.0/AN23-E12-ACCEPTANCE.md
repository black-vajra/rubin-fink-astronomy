# AN.23-E.12 atomic acquisition acceptance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)
Candidate: cumulative-publication-1.0.0

## Architecture

The existing Fink 12.3.0 scientific decoding,
authentication and subscription infrastructure is retained.

The durable acquisition adapter controls scientific
persistence and Kafka offset acknowledgement.

Automatic Kafka commits and automatic offset storage
are disabled.

Processing order:

1. Receive original Kafka message.
2. Decode with upstream Fink implementation.
3. Validate scientific identity.
4. Serialize and synchronize staged Avro.
5. Publish with renameat2 RENAME_NOREPLACE.
6. Synchronize destination directory.
7. Commit the message offset synchronously.
8. Verify the commit response.

Failures propagate and terminate the acquisition loop.

## Scientific persistence

- Complete Avro publication without replacement.
- Original scientific evidence retained.
- Equivalent Avro map ordering normalized for comparison.
- Random container synchronization markers excluded
  from duplicate comparison.
- Identical records deduplicated.
- Distinct payload revisions retained separately.
- Invalid identities rejected.
- Corrupted existing artifacts rejected.
- Symbolic link destinations rejected.
- Storage synchronization failures propagated.

Private storage and shared research storage were tested.

Shared directory mode: 2770.
Shared file mode: 0660.
Shared group: GID 3000.

Eight concurrent writers produced one original publication
and seven duplicate outcomes.

Actual historical Rubin alert compatibility passed.

The initial hard-link implementation was replaced with
the existing no-replacement rename primitive.

## Acknowledgement acceptance

Thirteen acknowledgement regression tests passed.

Verified behavior:

- Persistence precedes acknowledgement.
- Poll timeout does not acknowledge.
- Decoding failure does not acknowledge.
- Storage failure does not acknowledge.
- Directory synchronization failure does not acknowledge.
- Commit failure preserves scientific evidence.
- Invalid commit responses rejected.
- Identical replay preserves existing evidence.

Tests used actual Avro decoding and filesystem
persistence with simulated Kafka acknowledgement.

No production broker offsets were modified.

## Collector integration

A common supervisor supports separate general and
quasar acquisition profiles.

Each profile retains separate:

- Credential HOME.
- Alert destination.
- Heartbeat location.
- Exclusive collector lock.

The existing general collector supervisor provides
the heartbeat and bounded shutdown implementation.

The acquisition child receives its credential HOME
before importing the Fink client.

The production scheduling overrides remain unchanged.

## Acceptance harness corrections

E.12H:
Private temporary heartbeat fixtures did not satisfy
the research group ownership requirement.

E.12H.1:
The unprivileged user namespace did not map GID 3000.

E.12H.2:
Seven configuration tests passed in network isolation.
Two lifecycle tests passed in the native user namespace.

The consolidated regression exposed process umask
leakage from collector profile testing.

E.12H.3:
The leakage was independently reproduced:
initial umask 077, post-test umask 007.

The test harness now restores the original process
umask through unittest cleanup.

All 152 consolidated candidate tests passed.

No application storage policy was weakened.

## Accepted test accounting

Atomic persistence tests: 12 PASS.
Acknowledgement tests: 13 PASS.
Collector integration tests: 9 PASS.

These 34 tests are included in the 152-test consolidated
candidate regression.

Independent product relocation regression: 15 PASS.

Extended persistence acceptance:
map ordering, revision preservation, concurrency,
historical Rubin compatibility and shared permissions.

## Private evidence

~/rubin-freeze-20261210T203921Z/

Logs:

AN23-E12C-atomic-writer.iqQVYwQt.log
AN23-E12D-persistence-boundary.rJffPSrS.log
AN23-E12E-writer-acceptance.hkGZwIrG.log
AN23-E12F-acknowledgement.fsnYN1Nr.log
AN23-E12G-collector-integration.dyHcishE.log
AN23-E12H3-isolation.uVdOvhNh.log

## Operational preservation

All 21 Rubin units remain masked.

Both operational collector implementations remain unchanged.

Operational and frozen scientific database fingerprints
passed verification.

Frozen general and quasar alert manifest fingerprints
passed verification.

## Deployment requirements

- Provision separate shared collector state directories.
- Preserve existing heartbeat history.
- Provision and verify native credentials privately.
- Preserve operational scheduling overrides.
- Verify complete deployed supervisor locking and shutdown.
- Verify exact supported Fink implementation fingerprints.
- Validate native runtime and real broker behavior.

## Limitations

This checkpoint establishes offline acquisition acceptance,
not production acquisition continuity.

Synchronous acknowledgement throughput remains unmeasured.

Historical broker retention and recovery completeness
remain unverified.

Dictionary normalization does not collapse arbitrary
schema revisions or scientifically equivalent but
distinct broker payloads.

Abrupt termination before publication can leave hidden
temporary artifacts requiring inspection.

Heartbeat timestamps establish process liveness,
not successful scientific acquisition.

Full archive verification, live broker acceptance,
native runtime acceptance and controlled deployment
remain outstanding.

## Next requirement

AN.23-E.13 — Versioned deployment and rollback.
