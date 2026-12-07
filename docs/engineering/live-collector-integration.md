# Live Collector End-to-End Integration

## Z890-MIG-004D.27

Date: 2026-12-07
Host: SableLinux Z890
Kernel: 6.16.1-sable-portable-test1
Python: 3.13.7
Fink Client: 12.3.0
Collector: 2.0.0-candidate

Collector revision:
bdb578d92c0a2f201948d3fdc4303aea12fbe01d

## Result

PASS: Isolated synthetic end-to-end collector lifecycle.

## Validated capabilities

- Remote encrypted research storage activation.
- Remote systemd user manager access.
- Exact deployment artifact verification.
- Private mount and network namespaces.
- Synthetic research filesystem substitution.
- Production filesystem UUID validation.
- Unprivileged execution as UID 1001.
- Research group membership GID 3000.
- Native Python runtime verification.
- Explicit synthetic activation authorization.
- Successful collector startup.
- Initial heartbeat creation.
- Periodic heartbeat advancement.
- Shared heartbeat permissions.
- Duplicate collector rejection.
- Graceful supervisor termination.
- SIGINT delivery to synthetic Fink child.
- Exclusive lock release.
- Synthetic authorization removal.
- Production mount preservation.
- Production heartbeat preservation.
- Production authorization remains absent.

## Retained fixture

/srv/research/staging/collector-d27.kjDB1afa

Synthetic lifecycle execution began at:
2026-12-07T20:55:43Z

Production heartbeat SHA256:
f5e2104bb548634fdf56520ab73c2b5356a2f2de51215674a8976f7bb758b700

## Service candidate

deployment/systemd/user/rubin-collector.service

The service definition remains a deployment candidate.
It has not been installed, enabled or activated.

## Limitations

The synthetic executable simulated acquisition.
No external Fink broker was contacted.
No genuine astronomical observations were acquired.
Kafka consumer offset continuity remains unverified.
Avro overwrite and interruption risks remain open.
The service launcher deployment must be finalized.
The integration harness still requires repository packaging.

## Next engineering checkpoint

Z890-MIG-004D.28:
Reconcile Kubuntu observations accumulated since the
initial preservation snapshot.

Production acquisition authority has not yet transferred.
