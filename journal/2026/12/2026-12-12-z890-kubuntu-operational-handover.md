# Z890 Kubuntu operational handover checkpoint

Date: 2026-12-12 EST / 2026-12-13 UTC
Evidence cutoff: HANDOVER-018, 2026-12-13T00:17:56Z
Status: overnight operational configuration established; final scientific acceptance pending.

## Release and storage

- Host: pepper@pots, Z890 Kubuntu.
- Authorized runtime: 7611de29b81ba315993d121f4bd2ed25490d05d4.
- Selection: 07bf6db92eb8fe3e319530771633ac47.
- Shared storage: /srv/research, ext4 UUID 294a83a5-a19a-48d3-806b-a8f640e8a8f9, read-write; guards passed.
- Initial Rubin database inventory: files 17033, current 348408, versions 357335, origins 366789.
- Euclid scientific paths and locks point to /srv/research/data/euclid; native Kubuntu venv retained. Previous local data preserved at /home/pepper/rubin-euclid-legacy-l4RietVA.
- All 21 legacy units masked; zero active legacy units at HANDOVER-016. Mask count reconfirmed at HANDOVER-018.

## Operational evidence

- rubin-native-general.service and rubin-native-quasar.service started 2026-12-13T00:02:27Z. Four established broker connections each; shared heartbeats updating; zero restarts at HANDOVER-016. Liveness interruption approximately 35 minutes. Zero new AVRO files at HANDOVER-016; durable new packet receipt not yet demonstrated.
- rubin-native-euclid.service launched 2026-12-13T00:11:40Z. Registration and coverage evaluation completed; queue processing ongoing at cutoff. Queries increased 341 to 353, attempts 402 to 415, image product records 28603 to 30606 at HANDOVER-016. Full cycle completion pending.
- First Kubuntu cumulative cycle exited zero and reported LOCAL REPORTS COMPLETE at 2026-12-13T00:15:16Z; generation 20261213T001243874537Z. 16714 input files inspected, 6.4G peak memory, no swap. Independent generation manifest/pointer verification remains outstanding.
- rubin-native-cumulative-periodic.timer created and listed at HANDOVER-018. Initial delay 15 minutes; subsequent interval 15 minutes after service inactivity. First scheduled execution not yet observed.
- CHIME on HP Pavilion operational by operator confirmation; no changes made.

## Operational limitations

Transient user services and timer are not reboot-persistent. No permanent handover automation or legacy retirement authorized. Morning reporting timers remain masked; reporting must be restored or executed manually. Euclid cycle completion, periodic cumulative execution, and durable Fink receipt remain to be verified. No claim of complete overnight scientific coverage is made.

## Deferred research

Meteorology objectives committed as d9a2a09371ab8f9df97a636142209a726a5ec65f and synchronized locally. No meteorology collection or scheduling activated. Weather conditions for the observing night remain unverified.

## Next session

Verify overnight acquisition counts, broker health, Euclid final report and inventory, cumulative timer executions and authoritative generation integrity. Restore or manually execute reporting using validated new-release procedures; keep legacy units masked. Record any coverage gaps and archive recovery requirements before scientific interpretation.
