# Rubin/Fink identity and SSO-classification patch — 2026-12-03

## What this patch changes

The canonical classifier is `repo/src/shared/rubin_identity.py`.
Identical runtime mirrors are included beside each standalone application.

- Validates Rubin Avro long identifiers as positive signed-64-bit decimal IDs.
  Booleans, floats, negative IDs, zero (for object/SSO IDs), whitespace and
  overflow are not accepted as identity evidence.
- Uses `sid` for an individual detection and `oid` for a Fink object.
- Sets `known_sso` only from a valid `diaSource.ssObjectId`,
  `ssSource.ssObjectId`, or nonblank/non-sentinel `ssSource.designation`.
- Retains the SSO evidence sources, selected ID, all distinct IDs and designation.
- Corrects live Avro counts to four categories:
  `known_sso_with_oid`, `known_sso_without_oid`,
  `non_sso_with_oid`, `non_sso_without_oid`.
- Preserves equal-`timeProcessedMjdTai` SSO enrichment rather than dropping it
  as an unchanged packet.
- Keeps cumulative object-level SSO propagation across all detections sharing
  a valid `oid`.
- Gives every missing/invalid `oid` its own scanner group key; it is never
  grouped with another missing-ID detection.
- Updates the distant-watch Avro log line to report the four categories.
  The operational distant-watch 0.2.3 code is otherwise preserved.

## Patch layout

- `repo/` — copy into the root of `~/rubin-fink-astronomy`.
- `deploy/search/` — operational files for `~/rubin-live/search`.
- `deploy/operations/cumulative/` — operational files for
  `~/rubin-live/operations/cumulative`.

No database, raw Avro file, or existing report is included or modified.

## Apply to the canonical repository

Extract this archive somewhere convenient, then from the extracted patch root:

```bash
cp -a repo/. ~/rubin-fink-astronomy/
cd ~/rubin-fink-astronomy
git status --short
```

Review the changes before committing. Do not commit until the full project
virtual-environment tests pass.

## Validation commands on Pots

Use the project's own environments, not the ChatGPT execution environment:

```bash
cd ~/rubin-fink-astronomy

python3 src/shared/test_rubin_identity.py
python3 tools/test_extragalactic_scan.py

~/rubin-live/venv/bin/python updates/2026-12-01/cumulative/test-cumulative.py
~/rubin-live/venv/bin/python src/distant-watch/test_distant_watch.py
~/rubin-watch/venv/bin/python src/public-watch/test_rubin_public_watch.py
```

The cumulative installer now runs the shared identity and extragalactic scanner
tests before deployment. It also copies `rubin_identity.py` into the operational
cumulative directory. Its distant-watch hash guard was updated for the narrowly
modified 0.2.3 report line.

**Important:** the selected-source upload did not contain
`updates/2026-12-01/cumulative/integration-check.py` or
`updates/2026-12-01/cumulative/rubin-cumulative`, although the existing
installer references them. Confirm those files are present in the full
repository before invoking the installer. Also inspect `integration-check.py`
for any hard-coded old distant-watch hash before running it.

## Operational overlay — do not apply until canonical tests pass

Back up the operational files first. Then, from the extracted patch root:

```bash
mkdir -p ~/Downloads/rubin-classification-predeploy
cp -a ~/rubin-live/search/rw_core.py \
      ~/rubin-live/search/live_avro.py \
      ~/rubin-live/search/rubin-distant-watch.py \
      ~/rubin-live/search/rubin_identity.py \
      ~/Downloads/rubin-classification-predeploy/ 2>/dev/null || true

cp -a ~/rubin-live/operations/cumulative/cumulative.py \
      ~/rubin-live/operations/cumulative/extragalactic_scan.py \
      ~/rubin-live/operations/cumulative/rubin_identity.py \
      ~/Downloads/rubin-classification-predeploy/ 2>/dev/null || true

cp -a deploy/search/. ~/rubin-live/search/
cp -a deploy/operations/cumulative/. ~/rubin-live/operations/cumulative/
```

The operational distant-watch file in `deploy/search/` is the supplied 0.2.3
file with only its Avro log output updated; it is not replaced by canonical
0.2.0.

Include `rubin_identity.py` alongside `rubin-public-watch.py` whenever the
public-watch application is copied or packaged.

## December 2 archive revalidation

The December 2 Avro archive and SQLite database were not part of the uploaded
source bundle, so this patch has **not** been run against the real 2,868
detections. After operational files are installed and before switching any
production workflow, run a fresh import into a temporary database:

```bash
cd ~/rubin-live/search
TMP=$(mktemp -d)

RUBIN_TEST_DB="$TMP/rubin-classification-test.sqlite3" \
RUBIN_AVRO_DIR="$HOME/rubin-live/catchup/2026-12-02/ftransfer_lsst_2026-12-03_130252/raw" \
~/rubin-live/venv/bin/python - <<'PY'
import os
from pathlib import Path
import rw_core
from live_avro import ingest

db = rw_core.connect(Path(os.environ["RUBIN_TEST_DB"]))
result = ingest(db, [Path(os.environ["RUBIN_AVRO_DIR"])])
print(result)
assert result["packets"] == 2868, result
assert result["known_sso"] == 289, result
assert result["non_sso"] == 2579, result
assert result["known_sso_without_oid"] == 289, result
assert result["non_sso_with_oid"] == 2579, result
assert result["known_sso_with_oid"] == 0, result
assert result["non_sso_without_oid"] == 0, result
db.close()
print("December 2 classification regression: PASS")
PY

echo "Temporary validation database: $TMP"
```

These expected category counts are based on the previously reported December 2
normalized measurements. If the raw Avro import differs, stop and investigate;
do not change the production database to force the expected totals.

## Validation performed while preparing this patch

- Python syntax compilation: 24 source/test files — PASS.
- Shared identity regression tests: 6 — PASS.
- Extragalactic scanner tests: 2 — PASS, including two separate missing-`oid`
  detections.
- Direct smoke tests: distant-watch normalization, public-watch normalization,
  Avro four-way counters, equal-timestamp SSO enrichment, cumulative
  object-level SSO propagation — PASS.

The ChatGPT execution environment does not have `astropy` or `fastavro`, so the
full existing scientific test suites were not run here. Run them in the named
Pots virtual environments before deployment.

## Input bundle integrity

The uploaded source bundle SHA-256 matched the checksum supplied by Pots:

`e0a83ff43d41c45904dcba856b6aebda0575d321e52c7b5a71ca072b251fe35b`
