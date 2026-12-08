# Z890 native Rubin acquisition validation

Date: 2026-12-08
Checkpoints: Z890-MIG-004D.29 through D.30-E
Status: Native general acquisition validated.
Complete cross-platform migration remains pending.

## Engineering baseline

- Host: SableLinux Z890.
- Native Python: 3.13.7.
- Fink Client: 12.3.0.
- Collector deployment revision:
  bdb578d92c0a2f201948d3fdc4303aea12fbe01d.
- Integration checkpoint: 061851f.
- Cross-platform acquisition policy: 4629b97.
- Original Fink consumer identity retained.
- No intentional Kafka offset resets performed.
- Shared encrypted scientific storage operational.

## Acquisition trial

Activated: 2026-12-08T01:01:26Z.
Overnight assessment: 2026-12-08T15:17:35Z.

The collector supervisor remained active throughout
the observed interval with zero systemd restarts.

| Measurement | Result |
|---|---:|
| Original raw Avro files | 10824 |
| Original files preserved | 10824 |
| Additional Avro files | 2489 |
| Validated additional files | 2489 |
| Unique new detection IDs | 2489 |
| Additional validated bytes | 617644800 |
| Final raw file inventory | 13313 |
| Avro validation errors | 0 |
| Systemd restarts | 0 |

Original dataset preservation was verified by
file-level checksum comparison.

Directory timestamp differences were expected
following acquisition and excluded from the
corrected preservation comparison.

## Scientific observation window

Earliest MJD TAI: 61382.10711981663.
Latest MJD TAI: 61382.34237883502.

Earliest UTC: 2026-12-08T02:33:38.152.
Latest UTC: 2026-12-08T08:12:24.531.

| Filter | Detections |
|---|---:|
| u | 92 |
| g | 122 |
| r | 589 |
| i | 977 |
| z | 709 |
| Total | 2489 |

All validated writer schemas contained diaSource,
ssSource and xm, together with historical observation,
classification, image cutout and orbital structures.

Schema presence does not establish that every
supplemental value is populated.

## Kafka offset reconciliation

| Measurement | Result |
|---|---:|
| Brokers | 3 |
| Scientific topics | 2 |
| Partitions checked | 20 |
| Valid partitions | 20 |
| Invalid partitions | 0 |
| Extragalactic topic offset advancement | 231 |
| Uniform sample topic offset advancement | 2259 |
| Total committed offset advancement | 2490 |
| Remaining offset lag | 0 |
| Difference from unique new detections | 1 |

Overlap between subscribed topics is a plausible
explanation for the single-offset discrepancy.

The exact explanation has not been established.
Neither packet loss nor confirmed duplication
is inferred from this discrepancy alone.

## Network interruption

Kafka reported session, heartbeat, fetch and
connection failures around 06:45-06:46 UTC.

The collector supervisor survived without restarting.

The final broker audit established valid committed
offsets and zero backlog across all twenty partitions.

The interruption's cause and exact recovery timing
remain unverified. Observation timestamps and file
arrival timestamps require separate interpretation.

## Controlled shutdown

Checkpoint D.30-D completed successfully.

- Collector service inactive.
- Production authorization withdrawn.
- Exclusive collector lock released.
- No residual user Fink streaming process.
- Previously validated packet checksums unchanged.
- Final raw inventory reconciled.

Checkpoint D.30-E independently queried broker
offsets without subscription or offset modification.

## Evidence

Original evidence logs and packet checksum inventory
remain on the SableLinux host.

New packet checksum inventory:

D30-C2-new-alerts.sha256

SHA256:

b3f13ad718deed112cfed9dc715a17ec722362a6351f74747f8c74e099832639

The migration evidence fingerprint manifest is:

data/manifests/2026-12-08-z890-migration.sha256

Fingerprints identify the local evidence files.
They do not constitute an independent data backup.

## Project ownership

Scientific migration, acquisition and processing
documentation belongs to the Rubin/Fink repository.

The canonical SableLinux distribution repository
does not own independent scientific workloads.

No SableLinux release inclusion is implied by
successful execution on its canonical build host.

## Remaining acceptance gates

- Safe Kubuntu boot and legacy collector exclusion.
- Native Kubuntu shared-storage integration.
- Cross-platform acquisition handoff validation.
- Historical provenance-path reconciliation.
- Canonical cumulative database population validation.
- Migration of remaining scientific services.
- Independent backup and restoration verification.
- Continuous-stream schema monitoring.
- Raw packet overwrite and offset durability improvements.

The existing scientific acquisition architecture
remains unchanged in its essential semantics.

No comprehensive observing completeness or
astronomical discovery is established by this trial.
