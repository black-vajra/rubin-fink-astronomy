# December 3 Classification Release Validation

Host: Pots, Z890 Kubuntu
Date: 2026-12-03

## Regression Tests

- Shared identity: 6/6 PASS
- Extragalactic scanner: 2/2 PASS
- Cumulative coordinator: 11/11 PASS
- Distant-object watch: 15/15 PASS
- Public watch: 11/11 PASS

Total: 45/45 PASS before release relocation.

## December 2 Real-data Regression

- Avro files: 32
- Unique detections: 2868
- Known SSO without oid: 289
- Non-SSO with oid: 2579
- Known SSO with oid: 0
- Non-SSO without oid: 0
- Distinct Fink objects: 1912
- Objects in both visits: 667
- Ingestion errors: 0

## Integration Validation

PASS: cumulative eight-day baseline, real motion backend,
extragalactic triage, idempotency, withdrawal-aware rebuild.

## Production Deployment

Seven operational Python modules deployed.
Shared classifier copies identical.
Python import checks passed.
Existing collection streams retained.
Existing systemd schedules retained.

Rollback archive:
rubin-classification-predeploy-20261203T093431Z

SHA256:
1896eac23c117b48bf68cb33d37660e57c89bc887ea92c05378d2548adbfee39

## Production Cumulative Report

Run: 20261203T093855253681Z

- Unique sources: 313825
- Active measurements: 313779
- Conflicting sources: 46
- Inventoried files: 13124
- Ingestion errors: 0
- Pending files: 0
- Extragalactic indexed rows: 260213
- Unique shortlisted objects: 460
- Accepted distant-object proposals: 0
- Incomplete motion hypotheses: 1
- Watchlist API requests: 4/4 successful

Status: LOCAL REPORTS COMPLETE

## Outstanding Limitations

- Full-archive four-way SSO accounting remains pending.
- Overall archive completeness remains unverified.
- i-band motion seed budget reached.
- The 50 AU trial hypothesis remains unvalidated.
- Positive signed-64-bit identifier policy requires
  continued verification against source specifications.
- Public-watch production rollout on other hosts pending.
- Historical normalized databases may require replay.
- December 3 release installer is not independently
  validated merely by successful operational overlay.
