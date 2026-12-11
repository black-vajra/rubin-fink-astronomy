# AN.23-E.7 and E.8 acceptance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)
Candidate: cumulative-publication-1.0.0

## E.7 Analytical configuration consistency

Accepted:

- Capture exact field configuration bytes before ingestion.
- Calculate configuration fingerprint from captured bytes.
- Construct a private read-only field snapshot.
- Coordinator and distant backend consume the same snapshot.
- Persistent configuration changes prevent publication.
- Temporary original-source changes do not alter analysis.
- Previous authoritative generation survives rejection.
- Durable recovery obligation remains pending.
- Recovery restores normal publication and idempotency.

Configuration mutation integration: PASS.

Scoped consolidated regression:
118 candidate unit tests, 10 cumulative scientific tests,
11 snapshot tests and 76 shared-storage tests.

Total: 215 passing tests.

Limitations:

The field snapshot is temporary. Its original path,
byte count and fingerprint are recorded, but its exact
bytes are not retained permanently in the publication.

Protection is against ordinary configuration changes,
not malicious modification by the same effective user.

Immutable application deployment remains a separate
existing release requirement.

## E.8 Retained watchlist artifacts

Accepted:

- Four configured targets enforced.
- Exact retrieval manifest retained.
- Original retrieval metadata and response retained.
- Retrieval pointer and fingerprint independently verified.
- Photometry reconstructed from original response.
- Quality exclusions and same-band summaries reconciled.
- Original retrieval epoch preserved.
- Successful empty retrievals accepted.
- Uninitialized offline caches represented correctly.
- Failed retrievals rejected by publication validation.
- Twelve artifact corruption scenarios rejected.
- Four target inventory mutation scenarios rejected.
- Historical publication independently verifiable without
  the mutable operational retrieval cache.
- Nonempty publication idempotency verified.

Historical response accounting:

170653056044630027: 5 rows
171141216913588260: 8 rows
313774266976305153: 9 rows
313862200773574662: 433 rows

Total: 455 rows.

Accepted test generation:
20261211T015528967274Z

Generation manifest SHA256:
ce8f65d8125348276aaa607ecedcd5f8dbf5101fd4c72b27eda0a4d409f66b69

Validated scientific artifacts: 38
Validated databases: 2
Validated local links: 7

Final E.8 regression:
118 candidate unit tests and 10 cumulative scientific
tests passed.

The upstream snapshot and storage suites were last
rerun during E.7 acceptance.

## Fixture-selection correction

The original E.8C attempt used a historical checksum
manifest against the restored operational legacy cache.

Six of eight fingerprints no longer matched.

The guard stopped testing before any scientific
acceptance execution.

E.8C.1 recovered the original historical responses from
the independently preserved production fixture.

E.8C.2 verified those retrievals and reconstructed
private acceptance inputs without operational writes.

No historical checksum was replaced to conceal
the discrepancy.

## Evidence

Versioned receipt:
evidence/WATCHLIST-PUBLICATION-ACCEPTANCE.json

Receipt SHA256:
daaf7b3eabcdac589f0ac30f17fe75a8007efd6691116d64b07f3f362a351246

Private operational evidence:
~/rubin-freeze-20261210T203921Z

Private configuration acceptance:
~/.rubin-AN23E7C.ibNuaZtx

Private watchlist acceptance:
~/.rubin-AN23E8C.VM061T1D

## Operational preservation

All 21 Rubin units remain masked.

Operational database fingerprints: PASS.
Frozen acceptance database fingerprint: PASS.

No production services activated.
No live network retrievals required for acceptance.
No production deployment authorized by this checkpoint.

## Compatibility and remaining work

Historical generations constructed before E.8 do not
contain the newly required embedded retrieval proofs.

They remain valid historical evidence under their
original validation contract, but are not compliant
with the strengthened E.8 publication contract.

Production-scale acceptance of the revised candidate
remains outstanding.

Next existing requirement:
AN.23-E.9 — Durable failure receipts.
