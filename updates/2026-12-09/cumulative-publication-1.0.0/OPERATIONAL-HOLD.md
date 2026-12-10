# Temporary operational restoration

Date: 2026-12-10 UTC
Host: Z890 Kubuntu (pots)
Engineering checkpoint: AN.23-E.6D
Restoration checkpoint: AN.23-HOLD.2

## Acquisition

Original general and quasar acquisition services restored.
No experimental publication implementation deployed.

Both collectors started at 2026-12-10 01:38:25 UTC.

Initial verification:
- General collector: active, PID 45786, zero restarts.
- Quasar collector: active, PID 45793, zero restarts.
- General archive: 13464 Avro files, 151 newly received.
- Quasar archive: 172 Avro files, 21 newly received.
- Effective quasar collection window: 17:00–13:00 Eastern.

Actual acquisition confirmed on both collectors.

## Operational restrictions

Sixteen analytical service and timer masks remain in place.

Acquisition services and scheduling timers were started
manually. Automatic boot activation links were removed
during unmasking and have not been restored.

Original protected systemd backups remain preserved.

The cumulative publication candidate remains undeployed.
No operational cumulative database migration was performed.

## Development continuation

Resume from AN.23-E.7A, immutable analytical configuration
audit, following verification of current repository,
storage, acquisition and service state.

Previously recorded operational raw observation inventories
are historical evidence and must be refreshed.

Native SableLinux validation remains a mandatory release gate.
Bidirectional Kubuntu/SableLinux operational continuity has
not yet been fully demonstrated.
