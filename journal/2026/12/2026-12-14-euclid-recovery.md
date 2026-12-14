# Euclid acquisition recovery and native scheduling

Date: 2026-12-14
Host: Z890 / Kubuntu / pots
Checkpoints: RUB-EUC-001 through RUB-EUC-010B

## Failure investigation

The daily acquisition cycle started on 2026-12-13
at 00:11:40 UTC and failed at 00:32:49 UTC.

Registration, coverage evaluation and base queue
processing succeeded.

One of fifteen supplementary batches failed during
the DR1 wide-survey spectroscopic line-feature
records request with an HTTP read timeout.

The remaining fourteen batches completed.

No automatic acquisition retry was scheduled.

## Storage and integrity

Authoritative storage:

    /srv/research/data/euclid

The local rubin-euclid runtime uses symbolic links
to shared scientific storage.

Database quick_check: PASS.
Foreign-key violations: 0.

## Controlled recovery

Recovery used the authorized deployment:

    7611de29b81ba315993d121f4bd2ed25490d05d4

Supplementary batch size: 10.
HTTP request budget: 30.

All fifteen batches and thirty HTTP requests
completed successfully.

Process exit status: 0.
Database integrity and foreign keys: PASS.

Queue populations before and after:

| State | Before | After |
|---|---:|---:|
| COMPLETE | 2184 | 2334 |
| READY | 14411 | 14261 |
| RETRY_PENDING | 100 | 100 |
| Total | 16695 | 16695 |

Returned catalogue rows: 136.
Zero-row batches: 6.

Both DR1 spectroscopic line-feature catalogues
responded successfully with zero-row results.

Successful retrieval of larger spectroscopic
responses remains unverified.

## Outstanding issues

- 100 eligible retry entries remain.
- 50 belong to the DR1 deep line-feature catalogue.
- 50 belong to the DR1 wide line-feature catalogue.
- Existing queue ordering prioritizes fewer attempts.
- 213 unsupported deep-mode MER associations remain.
- Partial batch failure produces a failed cycle status.

No scientific acquisition criteria, queue entries,
retry limits or production acquisition source code
were manually modified.

## Native scheduling

Four portable systemd user unit definitions prepared:

- rubin-native-euclid.service
- rubin-native-euclid.timer
- rubin-native-euclid-report.service
- rubin-native-euclid-report.timer

Acquisition: 19:00 UTC / 14:00 fixed EST.
Reporting: 23:00 UTC / 18:00 fixed EST.

Both timers use persistent calendar scheduling.

Definitions retain the authorized native launcher,
original daily acquisition parameters and shared
storage availability checks.

Systemd static validation: PASS.
Calendar expression validation: PASS.

Installation and runtime acceptance remain pending.

Legacy Euclid units remain masked.

## Transition requirements

Before enabling native timers on SableLinux:

- Verify shared storage and operational authority.
- Verify authorized deployment selection.
- Verify native Python environment.
- Verify shared-group permissions.
- Validate reporting and acquisition execution.
- Prevent concurrent acquisition across environments.

The launcher applies umask 0077 internally.
Cross-platform evidence permissions require validation.

No production scheduling changes were made on Kubuntu.
