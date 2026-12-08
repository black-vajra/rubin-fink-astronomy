# Rubin shared-storage application candidate 1.0.0

Status: candidate; not authorized for production deployment.

Baseline:
updates/2026-12-03/classification

## Purpose

Preserve scientific behavior while supporting interoperable
application output on encrypted shared research storage.

## Validation

Run:

    bash validate.sh

Requires the research storage guard, mounted research volume,
research group membership and the Rubin scientific Python runtime.

D.34-X through D.34-Z2 established:

- Seven atomic-write infrastructure tests passed.
- Ten SQLite infrastructure tests passed.
- Eleven output-policy tests passed.
- Ten scientific unit regression tests passed.
- Local and shared scientific integration tests passed.
- Forty-two shared files and seventeen directories validated.
- Five SQLite database integrity checks passed.
- Candidate source checksums remained unchanged.

The scientific integration harness uses synthetic observations.

## Outstanding requirements

- Versioned installation and rollback validation.
- Explicit production storage mapping enforcement.
- Native SableLinux application validation.
- Remaining dataset reconciliation and migration.
- Controlled service reactivation.

Shared SQLite initialization requires application-level writer
serialization. Do not initialize an existing database while
another connection to that database is active in the same process.

The validation runner exercises offline application behavior;
it does not provide network isolation.

The historical December 3 release remains unchanged.
