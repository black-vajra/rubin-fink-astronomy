# Reproducible Rubin Live Collector Deployment

Established December 7, 2026 UTC.

## Deployment utility

    tools/deployment/deploy-live-collector.sh

Usage:

    tools/deployment/deploy-live-collector.sh \
        GIT_REVISION DEPLOYMENT_PARENT

The deployment parent must already exist.

The utility reconstructs the application from
committed Git objects rather than copying files
from a previously installed application.

Deployment does not authorize or initiate
scientific acquisition.

## Validated application revision

    bdb578d92c0a2f201948d3fdc4303aea12fbe01d

Application version:

    2.0.0-candidate

## Native requirements

- Native Rubin Python virtual environment.
- Fink Client 12.3.0.
- SableLinux research-storage guard.
- Mounted shared research filesystem.
- Accessible collector state and alert directories.
- Trusted local Git repository and revision.

## Deployment layout

    ~/rubin-live/deployments/
        collector-bdb578d/
            collect.py
            shared_atomic.py
            DEPLOYMENT-MANIFEST.txt
            SHA256SUMS

Application dependencies are local to each
versioned deployment directory.

The deployment directory has mode 0700.
Deployment files have mode 0600.

The historical collector remains unchanged.

## Deployment safeguards

- Existing deployments are never overwritten.
- Application source is extracted from Git objects.
- Extracted source is checked against Git blob identities.
- Native Python dependency resolution is validated.
- Reconstruction takes place in a temporary directory.
- Failed reconstruction invokes temporary cleanup.
- Publication uses no-clobber directory movement.
- SHA256 checksums are generated and verified.
- Acquisition services are never started or enabled.

## Provenance metadata

The deployment manifest records:

- Application version.
- Source Git revision.
- Deployment timestamp.
- Hostname and kernel version.
- Deployment location.
- Python runtime version.
- Fink package version.
- Application SHA256 fingerprints.
- Storage guard fingerprint.
- Deployment script fingerprint.

Deployment-specific metadata may legitimately differ
between independently reconstructed installations.

Application content must remain byte-identical.

## Validation evidence

Z890-MIG-004D.16:

Initial versioned native deployment completed.
Application fingerprints and local imports verified.

Z890-MIG-004D.17:

Reusable deployment utility implemented.

Z890-MIG-004D.18:

Automated independent reconstruction passed.

- Git blob identities verified.
- Native application imports verified.
- Application files matched original byte-for-byte.
- Deployment checksums passed.
- Native private permissions verified.
- Existing deployment overwrite rejected.
- Existing deployment remained unchanged.
- Invalid Git revision rejected.
- No unexpected deployment artifacts remained.
- Disposable reconstruction removed.
- Original deployment remained intact.
- Historical collector remained unchanged.
- Rubin acquisition services remained inactive.

## Administrative verification

    cd ~/rubin-live/deployments/collector-bdb578d
    sha256sum -c SHA256SUMS

## Outstanding validation

- Native Kubuntu reconstruction.
- Concurrent deployment publication.
- Injected mid-reconstruction failures.
- Production service launcher integration.
- Runtime environment provenance verification.
- Production restart behavior.
- Controlled acquisition authorization.

Python isolated mode excludes the application
directory from normal import resolution.

The service launcher must explicitly establish
the versioned local application import path.

Deployment manifests and checksums provide
integrity and provenance evidence, not an
independent cryptographic trust anchor.

No production acquisition was activated during
deployment validation.
