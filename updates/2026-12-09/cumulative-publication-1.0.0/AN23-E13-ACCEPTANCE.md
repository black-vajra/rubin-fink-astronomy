# AN.23-E.13 versioned deployment acceptance

Date: 2026-12-11 UTC
Host: Z890 Kubuntu (pots)

## Deployment architecture

Three distinct operations:

- deploy-candidate.py reconstructs committed runtime artifacts.
- select-candidate.py selects and authorizes verified revisions.
- launch-candidate.py checks authorization and executes the
  selected application entry point.

Runtime reconstruction uses exact committed Git blobs
and the committed checkpoint manifest.

Publication is atomic and refuses replacement.

Selection and authorization share one atomically
replaced state record protected by an exclusive lock.

Every reselection invalidates previous authorization.

## Accepted application profiles

- general
- quasar
- cumulative
- euclid
- euclid-report

The launcher uses isolated Python execution and
explicit versioned module paths.

All five entry-point import and CLI tests passed.
Unauthorized operational execution was rejected.

## Two-version acceptance

Previous revision:

    60ff5f7955e5dc7447453e999dc68365078385dc

Runtime artifacts: 41.

Current acquisition candidate:

    96a75992562fbeb2422c523accad47c805155782

Runtime artifacts: 45.

Both deployments were reconstructed and independently
verified. Backward and forward selection passed.

Reselection invalidated previous authorization.
Stale authorization and corrupted rollback targets
were rejected.

Both deployment inventories remained unchanged.

The current candidate remained selected and
unauthorized at the end of acceptance.

## Regression replacement

The historical immediate-activation installer test
has been replaced by tests/integration-check.py.

The replacement reconstructs both revisions in a
fresh workspace and exercises reconstruction,
idempotency, selection, entry-point imports and rollback.

It does not rely on previous private test workspaces.

The historical implementation remains available in Git.

## Evidence

    evidence/DEPLOYMENT-ACCEPTANCE.json

## Operational preservation

All 21 Rubin units remain masked.

Operational and frozen scientific database fingerprints
passed verification.

No scientific database rollback was performed.

No production application was activated.

## Limitations

The older revision lacks the general and quasar
collector entry points. It is an engineering rollback
fixture, not a complete operational fallback.

The launcher acceptance establishes imports, CLI
behavior and authorization enforcement. It does not
establish complete operational subprocess execution.

The deployment files are fingerprint-verified and
private, but are not OS-enforced immutable artifacts.

Selection and rollback require quiescent writers.
Revocation alone does not stop running processes.

Native dependency reconstruction, service installation,
configuration migration, complete production-scale
acceptance and operational rollback remain outstanding.

## Next requirement

AN.23-E.14 — Final production-scale acceptance.
