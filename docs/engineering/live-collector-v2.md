# Rubin General Live Collector v2

Established December 7, 2026 UTC.

Status: Offline-validated candidate.
Production deployment and acquisition remain pending.

## Maintained implementation

    src/live-collector/collect.py

Version: 2.0.0-candidate

Historical source remains unchanged under archive/hosts.

## Architecture

The collector uses:

- Native per-host Python virtual environment.
- Native Fink Client 12.3.0.
- Mandatory shared-storage startup verification.
- Shared research group GID 3000.
- Atomic heartbeat replacement with mode 0660.
- Exclusive advisory filesystem locking.
- Explicit subprocess lifecycle management.
- SIGINT shutdown followed by SIGKILL escalation.
- Twenty-second child termination timeout.

The Fink acquisition command and survey selection
are preserved from the historical implementation.

## Shared operational locations

Research root:

    /srv/research/data/rubin/live

Acquisition output:

    alerts/unattended/

Collector state:

    state/collector/

Process-liveness heartbeat:

    state/collector/last-collector-seen

Persistent advisory lock:

    state/collector/collector.lock

Lock files must not be routinely deleted.
The kernel manages actual lock ownership.

The heartbeat represents supervisor process liveness,
not confirmed astronomical alert acquisition,
broker connectivity or observation freshness.

## Permanent regression tests

- tests/test_shared_atomic.py
- tests/test_live_collector.py
- tests/test_collector_termination.py
- tests/test_collector_entrypoint.py

Twenty-five automated tests passed.

## Cross-UID integration validation

Z890-MIG-004D.08:

- Duplicate SableLinux identity rejected.
- Competing Kubuntu identity rejected.
- Lock recovery after SIGTERM verified.
- Duplicate Kubuntu identity rejected.
- Lock recovery after SIGKILL verified.
- Shared lock permissions verified.

Numeric identities were simulated under SableLinux.

## Native Fink writer validation

Z890-MIG-004D.10 and D.11:

Fink Client 12.3.0 was inspected and exercised
using synthetic Avro observations.

Initial creation and streaming-style overwrite
maintained mode 0660 and GID 3000.

Synthetic Avro content was decoded and verified.

The Kubuntu numeric identity successfully accessed
the generated alert.

No third-party package modifications were required.

Existing acquisition storage contained 7803 files,
all with mode 0660 and GID 3000 at inspection.

## Systemd process containment

Z890-MIG-004D.13 and D.14:

Native systemd 257.8 with unified cgroup v2
and delegated user-manager control groups.

Two synthetic three-generation process hierarchies
were tested using transient user services.

Validated settings:

    Type=exec
    KillMode=mixed
    KillSignal=SIGTERM
    SendSIGKILL=yes
    TimeoutStopSec=3s
    Restart=no
    UMask=0007

Both controlled service stop and forced supervisor
SIGKILL resulted in complete tested cgroup cleanup.

Final MainPID was zero following forced termination.

The three-second timeout and disabled restart
were specific to containment testing.

Proposed production settings retain a thirty-second
stop timeout and thirty-second restart delay.

## Scientific data-integrity consideration

Fink's native streaming writer uses direct binary
file writes with overwrite enabled.

Concurrent readers could encounter incomplete Avro
records, and interrupted overwrites could damage
previously stored alert content.

Cumulative scanner handling of incomplete records
and acquisition recovery require separate validation.

No upstream Fink changes have been introduced.

## Outstanding deployment requirements

- Reproducible native application deployment.
- Shared module import-path configuration.
- Production service definition validation.
- Production restart behavior validation.
- Legacy collector exclusion.
- Broker consumer-group and offset continuity.
- Native Kubuntu integration.
- Reporting application path adaptation.
- Independent scientific data backups.
- Unattended operation policy.
- Packaging of privileged integration tests.

Native SableLinux user lingering was disabled
at the time of inspection.

No production acquisition services were activated
during candidate validation.

The storage guard is a startup safeguard,
not continuous runtime enforcement.

The advisory lock protects cooperating collectors
only. Legacy implementations can bypass it.

The current collector candidate is not yet
authorized for production acquisition.
