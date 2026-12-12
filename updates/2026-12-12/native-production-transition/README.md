# Native SableLinux Production Transition

Date: 2026-12-12 UTC
Host: Z890 SableLinux
Status: OPERATIONAL — FINAL ACCEPTANCE PENDING

## Accepted deployment

Revision: 7611de29b81ba315993d121f4bd2ed25490d05d4
Selection: aea2cd3d63afc70c5980d2dea6c1fbd1
Authorization: true

## Completed milestones

- Production watchlist migration: four targets, 463 rows.
- Initial offline production publication accepted.
- Five scientific and acquisition tables verified against
  the independent frozen database.
- All 21 systemd units installed and checksum verified.
- General collector activated at 02:54:43 UTC.
- Quasar collector activated at 02:57:31 UTC.
- Both collectors established four broker TCP connections.
- Authorized cumulative service execution successful.
- All ten operational timers restored.
- User lingering enabled.
- Zero failed systemd units at checkpoint.

## Scientific database

| Table | Frozen | Production |
|---|---:|---:|
| files | 16714 | 17033 |
| current | 317414 | 348408 |
| versions | 326341 | 357335 |
| origins | 335492 | 366789 |
| Conflicting detections | 46 | 46 |

## Retrospective recovery

Topic: ftransfer_lsst_2026-12-12_488363

Requested interval:
2026-12-08T22:00:00Z through 2026-12-11T14:00:00Z.

Received and verified:
- 319 AVRO files.
- 31297 distinct source identities.
- 30994 previously absent source identities.
- 303 overlapping source identities.
- Zero ingestion errors or pending files.

Actual observation interval:
2026-12-09T07:19:35.303Z through 07:56:12.993Z.

Unique screening candidate objects increased from 481 to 730.
These are not confirmed discoveries.

Accepted production generation:
20261212T034132096533Z

Manifest SHA256:
4f14eb2dfd6c5faa3c96d9b35df7fde1ca5b2a95c5486b5de93a2e72ed5dcbb1

## Rollback preservation

Frozen database:
 /srv/research/backups/native-migration-20261212/measurements-freeze.sqlite3

SHA256:
504483a6c5a2280401b6d827e8f3aa136e45efaccc560715d7831997d9ca0902

Original native systemd units:
 /home/sable/.rubin-unit-rollback.FDTxLV67

The database backup is independent of the legacy Kubuntu
filesystem, but not of the physical research storage device.

## Outstanding acceptance requirements

- Confirm durable acquisition and acknowledgement of new live packets.
- Verify actual scheduled reporting and Euclid execution.
- Confirm final upstream archive transfer packet count.
- Complete remaining retrospective temporal coverage.
- Preserve remaining legacy rollback resources before retirement.
- Validate encrypted storage startup and service recovery.

## Known limitations

The catch-up reporting utility evaluates a single-night window
even when supplied with a multi-night archive configuration.
Independent AVRO verification established correct coverage of
the submitted configuration. No runtime modification was made.

SableLinux performed only one overnight acquisition session
before migration. Kubuntu performed the bulk of historical
operational collection. Native heartbeat gaps must not be
interpreted as consolidated scientific acquisition gaps.

Encrypted research storage requires operator opening after reboot.
Legacy Kubuntu remains preserved and has not been retired.
