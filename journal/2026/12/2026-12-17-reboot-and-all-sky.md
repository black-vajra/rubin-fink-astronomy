# December 17, 2026 • Z890 reboot and Rubin summit camera pilot

Source evidence comes from operator-supplied RUBIN-BOOT-001 through 006, RUBIN-LIVE-WEATHER-001 and RUB-MET-006A/B terminal output and screenshots. Local times are EST (UTC−05). The observing night spans December 17–18 in Chile.

## Reboot recovery passed on this boot

| EST | Evidence |
| --- | --- |
| 21:53:27 | Z890 booted SableLinux 6.16.1-sable-portable-test1. |
| 21:53:32 | Shared research ext4 filesystem mounted read-write. General collector storage guard returned zero before launch. |
| 21:53:33 | SSO, quasar and general processes started 281.912, 282.315 and 282.899 ms after mount activation respectively. All reported zero systemd restarts. |
| 21:53:36–37 | All three logged DNS failures. DHCP completed at 21:53:37. |
| 21:59:23 | Each collector had four established Kafka connections without manual intervention. |
| 22:08:34–37 | Cumulative reconciliation exited zero. Database modification time advanced to 22:08. |
| 22:10:21–22:11:57 | Meteorology acquisition exited zero. |
| 22:17:45 | Twelve connections remained established. No new Avro files found in the searched research data tree since boot. |

Six native timers were active and no failed system or user units were reported at inspection. The startup order was observed once. Verify fresh packet arrival and canonical ingestion separately. Neither socket counts nor database timestamps establish new observations. The observed gap cannot establish telescope inactivity. No transfer of deployment authority.

## Satellite evidence

For December 18, 02:00–02:50 UTC, all six GOES-19 ACTPF central samples indicated ice with DQF 0. CODF fell from 2.686 to 0.259, but all six central values were degraded (DQF 133). Clearing remains a hypothesis. Confirm sampling coordinates, cloud mask and heights before interpretation.

## RUB-MET-006 • First summit image

The [Rubin live status page](https://rubinobservatory.org/for-scientists/rubin-101/live-status) links to a [mutable JPEG](https://storage.googleapis.com/epo_rubintv_data/all_sky_current/all_sky_current.jpg). The operator preserved one pilot frame with headers, EXIF, retrieval times, source URL and SHA-256 manifest. The earlier preflight sampled a different object.

- EXIF original time 2026-12-18 03:29:00 UTC, explicit offset +00:00.
- Last-Modified 03:30:25 UTC, HTTP Date 03:30:36 UTC. Object generation `1797564624957737`.
- Canon EOS 5D Mark IV, 2970 × 2970 JPEG, 9 mm fisheye, 30 s, f/4, ISO 400.
- Stars and diffuse bands visible, strong western glare. No quantitative cloud fraction inferred. The last satellite scan listed above began roughly 39 minutes earlier.

## December 18 follow-up

1. Measure update cadence and stale frames. Test five-minute sampling during astronomical darkness. Preserve capture, publication and retrieval times separately. Deduplicate by fingerprint and track missing intervals.
2. Prototype permanent structured records for star counts, sector cloud estimates, brightness, glare, exposure, quality flags, uncertainty, provenance and algorithm version. Validate against representative images before using trends.
3. Compare time-matched GOES-19 and station measurements with summit images. Evaluate public weather, dome, schedule, alert dashboard and nightly reports for access and freshness. Compare predictions with recorded observations and downstream Fink activity in the morning report.
4. Keep camera originals for a few nights. A proposed 72-hour window at five-minute intervals and 12 hours per night needs about 450 MiB at the sampled size. Protect failed analyses and selected calibration or exceptional frames. Require verified database persistence, dry-run review and explicit authorization before cleanup. Existing GOES and scientific archive retention stays unchanged.

No recurring camera acquisition, database change or deletion was deployed.
