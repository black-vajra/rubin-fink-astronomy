# 2026-12-29 — Morning reporting execution budget and observatory health

## Engineering checkpoint

RUB-MOR-001 through RUB-MOR-009 recovery sequence.

## Incident

The scheduled morning briefing commenced at 09:30:08 EST
and was terminated by systemd at 09:35:08 EST.

- Service result: timeout.
- Process exit status: 15 (SIGTERM).
- Original execution allowance: 300 seconds.
- Direct Rubin acquisition returned HTTP 404 at 09:30:11 EST.
- Existing orchestration caught the acquisition failure and continued
  into local scientific reporting.

The unavailable external metadata was not established as the cause
of the subsequent service timeout.

## Successfully preserved scientific evidence

The interrupted execution preserved population evidence with:

- Canonical detections: 1,662,539.
- Active detections: 1,662,493.
- Conflicting detections: 46.
- Population accounting: PASS.
- Candidate unique objects: 1,714.
- Candidate object/filter groups: 1,986.
- Historical reconciliation: no additions, removals or changes
  within the compared historical window.

The population snapshot read ran from approximately 09:30:39 EST
until 09:34:53 EST, leaving approximately fifteen seconds before
the service execution deadline.

This establishes significant execution-budget pressure as the
scientific collection grows.

## Corrective action

Installed an independent morning-instance systemd drop-in:

    rubin-native-daily-briefing@morning.service.d/99-execution-budget.conf

Configuration:

    [Service]
    TimeoutStartSec=1800

The reproducible configuration is preserved under:

    updates/2026-12-29/reporting-execution-budget/

The morning service execution allowance is now thirty minutes.
Afternoon, evening and sky service limits remain five minutes.

No scientific acceptance criteria, acquisition scripts, databases
or continuous collectors were modified.

## Production acceptance

- Recovery commenced: 11:02:55 EST.
- Recovery completed: 11:07:22 EST.
- Execution duration: 267 seconds.
- Service result: success.
- Process exit status: 0.
- Continuous general, quasar and solar-system collectors: active.

The recovery duration would have fallen only thirty-three seconds
below the original service timeout.

The thirty-minute allowance is provisional and should be reviewed
against measured execution durations and future database growth.

Successful service completion does not independently establish
complete scientific validation of every report component.

## Independent meteorological evidence

Morning meteorological reporting completed successfully.
All 41 astronomical-darkness satellite comparison bins indicated
clear or probably clear local conditions.

The weather report and population evidence remained available
independently of the interrupted integrated briefing.

## Coordinated radio observatory health

The Pavilion radio astronomy system was independently checked.

- Orville metadata acquisition: successful.
- ASKAP metadata acquisition: successful.
- ASKAP release monitoring: successful.
- Unattended service persistence: verified.
- Bidirectional LAN SSH authentication: verified.
- Z890-to-Pavilion WireGuard SSH authentication: verified.
- RAD-RUBIN-003 evidence directories: present.

These checks establish operational execution and communication,
not independent validation of newly acquired external observations.

## Reporting engineering requirements

Future reporting and operational diagnostics should distinguish:

1. External evidence unavailable.
2. Acquisition execution failure.
3. Local processing timeout.
4. Successfully preserved partial scientific evidence.
5. Scientific integrity validation failure.
6. Successfully completed but scientifically qualified reports.

Missing metadata must not be interpreted as data corruption,
telescope inactivity or astronomical novelty.

Preserve independent component evidence and report execution
durations as the scientific archive grows.

Continue monitoring afternoon and evening runtime budgets.
Do not alter scientific acceptance criteria or expand restricted
campaigns merely to obtain completed reports.
