# AN.23-E.9 durable failure receipt acceptance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)
Candidate: cumulative-publication-1.0.0

## Architecture

Failure evidence is published independently of successful
scientific generations using the existing atomic generation
and integrity manifest infrastructure.

Receipt location:

    cumulative/failure-receipts/failure-<uuid>/

Each receipt generation contains:

    MANIFEST.json
    receipt.json

Failure receipts never establish a LATEST.json selection.

Receipts record component, failure stage, exception type,
UTC timestamp, publication attempt identity, object identity
where applicable, previous selection and last success epoch.

Unrestricted exception messages are excluded from receipts
to reduce the risk of retaining sensitive diagnostic data.

## Accepted behavior

- Four transport failure receipts verified.
- Four malformed response receipts verified.
- Four duplicate source failure receipts verified.
- One local retrieval publication failure receipt verified.
- One local report writing failure receipt verified.
- Six coordinator acceptance receipts verified.
- Two shared-storage acceptance receipts verified.
- Publication failure correlated with pending attempt.
- Four watchlist receipts and one coordinator receipt
  correlated with the same failed publication attempt.
- Previous authoritative generation preserved.
- Receipts survive analytical workspace cleanup.
- Recovery preserves historical receipt fingerprints.
- Normal idempotency creates no failure receipts.
- Receipt storage failure propagates.
- Pending recovery obligation survives receipt storage failure.
- Recovery succeeds after receipt storage failure.
- Corrupted receipt rejected by integrity verification.
- Shared directory permissions 2770.
- Shared file permissions 0660.
- Shared group ownership GID 3000.

## Acceptance harness correction

The original E.9C harness expected the error message:

    Watchlist API failure present

The validator correctly rejected the unsuccessful cumulative
status at its earlier validation gate.

Inspection of the original failed workspace independently
confirmed six durable receipts, correct attempt correlation,
preserved selection and pending recovery state.

Only the test expectation was corrected. No application
validation policy was relaxed.

E.9C.1 completed successfully.

## Regression

118 candidate unit tests: PASS.
10 cumulative scientific tests: PASS.
Configuration mutation integration: PASS.

## Private evidence

Initial watchlist acceptance:

    ~/.rubin-AN23E9B-tests.lEu47C30

Original coordinator acceptance:

    ~/.rubin-AN23E9C.ZkdMAVSo

Corrected coordinator acceptance:

    ~/.rubin-AN23E9C1.qPTrMZHR

Shared acceptance:

    /srv/research/staging/.failure-receipts-wwOd4gAe

Operational evidence:

    ~/rubin-freeze-20261210T203921Z/

Logs:

    AN23-E9B-failure-receipts.5Z5U476g.log
    AN23-E9C1-acceptance.Ytxz5COb.log

## Limitations

Failure receipts require available writable storage.

Receipt creation failure propagates without falsely claiming
durable preservation.

Abrupt process termination is covered by pending-publication
reconciliation, not guaranteed exception receipts.

Failures before database initialization remain outside the
coordinator receipt boundary.

Failure receipts are integrity-verified historical records,
not immutable storage against a malicious authorized writer.

Native SableLinux and cross-OS acceptance remain outstanding.

## Operational preservation

Operational database fingerprints: PASS.
Frozen database fingerprint: PASS.
All 21 Rubin units remain masked.

No production activation or deployment authorized.

## Next requirement

AN.23-E.10 — Production watchlist migration utility.
