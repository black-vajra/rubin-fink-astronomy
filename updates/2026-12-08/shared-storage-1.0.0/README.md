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

## Versioned deployment staging

The cumulative coordinator resolves its scientific backend
relative to its own release, not the legacy home-directory
application tree.

The staging installer verifies the complete release manifest,
copies the release into a checksum-identified directory, and
validates the installed contents.

It refuses an existing deployment with mismatched contents.

Staging does not replace legacy applications, change data
mappings, select an active release, or modify systemd units.

Activation and rollback of active-release selection are
separate engineering operations.

## Release selection and rollback

Stage a release using stage-deployment.sh.

Select a verified installed release using:

    bash select-deployment.sh DEPLOYMENT_ROOT RELEASE_NAME

Rollback uses the same command with the previous release name.

Selection replaces the relative current symbolic link atomically.
The selected release must match its complete content manifest
and manifest-derived directory identifier.

Selection must occur while application services are quiescent.
The selector does not start, stop, or restart services.

Rollback selects application code only. It does not reverse
database migrations or restore scientific data.

Run the isolated deployment regression suite using:

    bash tests/test-deployment.sh
