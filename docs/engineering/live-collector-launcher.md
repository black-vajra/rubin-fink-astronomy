# Guarded Rubin Live Collector Launcher

Established December 7, 2026 UTC.

Status: Offline-validated launcher.
Production acquisition remains unauthorized.

## Implementation

    tools/deployment/launch-live-collector.sh

Supported modes:

    --check
    --run

The check mode validates the deployment without
initiating astronomical acquisition.

The run mode additionally requires explicit
revision-specific activation authorization.

## Validated application revision

    bdb578d92c0a2f201948d3fdc4303aea12fbe01d

Application version:

    2.0.0-candidate

## Startup safeguards

- Versioned deployment availability.
- Deployment directory ownership and permissions.
- Native Python runtime availability.
- Native Fink executable availability.
- Pinned collector SHA256 fingerprint.
- Pinned shared atomic module fingerprint.
- Pinned storage guard fingerprint.
- Deployment manifest checksum verification.
- Shared research storage validation.
- Fink Client 12.3.0 version verification.
- Private credentials directory protection.
- Private credentials file protection.
- Symbolic credential file rejection.
- Local application import verification.
- Explicit activation authorization.

Failed preflight conditions prevent acquisition
through this launcher.

## Activation interlock

Native authorization file:

    ~/rubin-live/collector-activation.authorized

Requirements:

- Regular file, not a symbolic link.
- Owned by the executing user.
- Mode 0600.
- Contents match the authorized application revision.

Authorization must be established separately
following operational cutover approval.

Deployment and successful offline preflight
do not constitute activation authorization.

The interlock is an operational safeguard,
not a security boundary against the owning
user or root.

Removing authorization prevents subsequent
launcher starts but does not stop an already
running collector.

## Administrative preflight

From the Rubin repository:

    tools/deployment/launch-live-collector.sh --check

This operation does not initiate acquisition.

## Validation evidence

Z890-MIG-004D.20:

Guarded launcher implemented and syntax validated.

Z890-MIG-004D.21:

Five scheduled acceptance and rejection tests passed:

- Complete native offline preflight.
- Unauthorized acquisition rejection.
- Unsupported mode rejection.
- Missing argument rejection.
- Extra argument rejection.

Historical heartbeat and deployment remained
unchanged. No production lock was created.

Z890-MIG-004D.22:

Eleven isolated failure-injection tests passed:

1. Damaged collector source.
2. Damaged shared atomic module.
3. Damaged storage guard.
4. Incorrect deployment permissions.
5. Exposed credential permissions.
6. Missing credentials.
7. Symbolic credential file.
8. Incorrect authorization revision.
9. Incorrect authorization permissions.
10. Symbolic authorization file.
11. Damaged deployment manifest.

Each failure was rejected for the expected reason.

The isolated environment was restored and
successfully passed normal preflight.

Failure injection used synthetic credentials
and disposable application copies.

No valid activation authorization was created.

The disposable test environment was removed.
The production deployment remained unchanged.

## Outstanding requirements

- Authorized execution using synthetic acquisition.
- Production systemd service integration.
- Production restart behavior validation.
- Legacy collector exclusion.
- Broker consumer-group and offset continuity.
- Unattended operation policy.
- Native Kubuntu validation.
- Scientific backup and recovery.
- Permanent launcher regression-test packaging.

The failure-injection environment was not a
complete filesystem sandbox.

The launcher verifies storage and application
integrity at startup, not continuously.

Native runtime version verification is not
equivalent to complete runtime integrity verification.

Pinned application and storage guard fingerprints
must be reviewed when those components change.

No production scientific acquisition was
activated during launcher validation.
