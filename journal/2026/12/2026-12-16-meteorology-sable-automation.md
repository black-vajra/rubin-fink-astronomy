# SableLinux meteorology automation — 2026-12-16

## Validated implementation

- Dedicated pinned meteorology Python environment.
- Immutable hourly GOES-19 inventories and resumable acquisition.
- ACMF, ACHAF, CODF and ACTPF acquisition.
- DMC Chile integration.
- Automated weather comparison with provenance-verified Rubin detections.
- Morning report scheduled at 08:45 Eastern, retry at 09:05.
- Full-night regional archival scheduled after 14:00 UTC.
- Persistent systemd user timers.

## Scientific acceptance

December 15–16 replay:
- 84 scans per satellite product.
- 54 DMC observations.
- 173 provenance-verified Rubin detections.
- Zero provenance exclusions.
- Successful consolidated report publication.

## Pending

- First complete unattended nightly cycle.
- Automated regional archive-based report reconstruction.
- Validated deletion of redundant original satellite datasets.
- Cloud-motion analysis and statistical observability calibration.

No observatory inactivity is inferred solely from collector silence.
