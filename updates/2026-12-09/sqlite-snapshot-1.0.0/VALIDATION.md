# SQLite Snapshot 1.0.0 - Validation Evidence

## AN.23-D.1

UTC: 2026-12-09 22:33:03
Host: pots
Result: PASS

- Snapshot regression suite: 11/11.
- Publication infrastructure regression suite: 76/76.
- Existing infrastructure manifest: 17/17.
- Tracked sources unchanged.

## AN.23-D.2

UTC: 2026-12-09 22:51:40
Host: pots
Result: PASS

Filesystem UUID:

    294a83a5-a19a-48d3-806b-a8f640e8a8f9

Retained fixture:

    /srv/research/staging/sqlite-snapshot-AN23D2.2c069Tjd

Results:

- Snapshot regression suite repeated on shared ext4: 11/11.
- Committed source WAL: 24752 bytes.
- First generation published and selected.
- Second generation published and selected.
- First generation preserved.
- Foreign key violation rejected.
- Selected generation preserved after failure.
- Source database remained independent and writable.
- Published directories: GID 3000, mode 2770.
- Published files: GID 3000, mode 0660.
- All 21 Rubin units masked; no active Rubin units.
- Tracked sources unchanged.

Selected generation:

    generation-002

Selected manifest SHA256:

    a0f145f85e301cead861b3967b56aca2262be07c21a6221e689c290a46f520ae

Validation program:

    validation/shared_snapshot.py

Host-local execution logs:

    ~/D34-AN23D1-sqlite-snapshot.log
    ~/D34-AN23D2-shared-snapshot.log

## Scope

Validation used synthetic scientific measurement databases.

Actual shared filesystem behavior was exercised, including
private staging, group ownership, publication modes,
successive selection and failed-generation rejection.

This evidence does not establish production-scale performance,
native SableLinux compatibility, or physical power-loss
durability.

Application integration remains pending.
