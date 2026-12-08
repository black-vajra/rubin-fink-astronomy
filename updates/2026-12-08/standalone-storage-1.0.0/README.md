# Standalone shared-storage integration

Date: 2026-12-08

Status: verified operational baseline; adaptation pending.

## Migration checkpoint

- D34-Z7: versioned live deployment staged without activation.
- D34-AE: distant-unattended and Euclid datasets reconciled.
- D34-AH: final daily reports and quasar state reconciled.
- D34-AI: fourteen permanent shared-data mappings established.
- D34-AJ: mixed application/data roots inspected.
- D34-AK: standalone implementation differences identified.
- D34-AL2: exact operational sources preserved and tested.

All seven scientific database pairs have been reconciled.
The additional 2489 SableLinux alerts remain preserved.

## Scientific regression baseline

Runtime: Kubuntu Python 3.12.3.

- Public watch: 10 passed.
- Distant watch: 12 passed.
- Failures: 0.
- Errors: 0.
- Skipped: 0.

The tests used disposable local workspaces and Python audit
restrictions against network operations, subprocess execution
and database connections outside the test workspace.

These restrictions are not a complete operating-system sandbox.

## Source preservation

The baseline directory contains ten exact operational source
files captured from Kubuntu pots.

The standalone distant-watch implementation and rw_core.py
did not previously have exact tracked source matches.

Their scientific behavior must not be silently replaced by
the newer live distant-watch implementation.

Baseline manifest SHA256:

ed2cd63f3bbbcffe1ed69b86e847834ca1ca7b126552c7f82e736bce145723bb

## Recovery evidence

Dataset reconciliation workspace:

/srv/research/staging/reconciliation-D34AD.u7LFmQ

Dataset manifest SHA256:

e14bbdf1048c7e11bcc4d0aa387e2fe9104a9cbfc13f9bd1c35f944f2fefb26e

Report reconciliation workspace:

/srv/research/staging/reports-D34AH.3igcky

Report manifest SHA256:

5c4eb0fd79af27e6808ea431f1793768aa9ecf37bb67936c051fd292aed05070

Kubuntu original directory preservation workspace:

/home/pepper/rubin-migration-hold-D34AI._fwwikpk

These recovery artifacts remain outside Git.

## Outstanding work

- Adapt standalone watch applications to shared-storage policy.
- Repeat scientific regression tests after adaptation.
- Validate shared SQLite, locking and report generation.
- Configure historical and Euclid data roots.
- Complete production launch safeguards.
- Validate both native operating environments.
- Refresh Kubuntu systemd user manager group membership.
- Perform controlled service reactivation.

All 21 Rubin units remain masked and inactive.
No deployment activation is authorized by this checkpoint.
