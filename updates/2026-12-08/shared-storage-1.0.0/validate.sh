#!/usr/bin/env bash
set -euo pipefail
umask 007

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
PYTHON="${RUBIN_PYTHON:-$HOME/rubin-live/venv/bin/python}"
GUARD="$HOME/sablelinux/tools/maintenance/research-storage-guard.sh"

echo "=== SHARED-STORAGE CANDIDATE VALIDATION ==="

bash "$GUARD" /srv/research/staging

STAGE=$(mktemp -d "$HOME/.rubin-validation.XXXXXX")
SHARED=$(mktemp -d /srv/research/staging/science-validation.XXXXXX)

chmod 2770 "$SHARED"

echo "Local fixture: $STAGE"
echo "Shared fixture: $SHARED"

cp -a "$HERE/deploy" "$STAGE/rubin-live"

HARNESS="$STAGE/rubin-live/operations/cumulative"
BACKEND="$STAGE/rubin-live/search"

cp "$HERE/tests/test-cumulative.py" "$HARNESS/"
cp "$HERE/tests/integration-check.py" "$HARNESS/"

export PYTHONDONTWRITEBYTECODE=1
export MPLBACKEND=Agg
export MPLCONFIGDIR="$STAGE/matplotlib"

mkdir "$MPLCONFIGDIR"

echo "=== OUTPUT POLICY TESTS ==="

"$PYTHON" -B "$HERE/tests/test_output_policy.py"

echo "=== SCIENTIFIC UNIT TESTS ==="

"$PYTHON" -B - "$HARNESS" <<'PY'
import importlib.util
import sys
import unittest
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(root))

spec = importlib.util.spec_from_file_location(
    "scientific_tests", root / "test-cumulative.py"
)

module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

suite = unittest.TestSuite(
    test for test in
    unittest.defaultTestLoader.loadTestsFromTestCase(module.Checks)
    if test._testMethodName !=
       "test_install_and_rollback_preserve_legacy_jobs"
)

assert suite.countTestCases() == 10

result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
PY

echo "=== LOCAL SCIENTIFIC INTEGRATION ==="

env -u RUBIN_TEST_SHARED \
    "$PYTHON" -B "$HARNESS/integration-check.py" \
    --backend-dir "$BACKEND"

echo "=== SHARED SCIENTIFIC INTEGRATION ==="

RUBIN_TEST_SHARED="$SHARED" \
    "$PYTHON" -B "$HARNESS/integration-check.py" \
    --backend-dir "$BACKEND"

echo "=== DATABASE AND PERMISSION VALIDATION ==="

"$PYTHON" -B - "$SHARED" <<'PY'
import sqlite3
import stat
import sys
from pathlib import Path

root = Path(sys.argv[1])
databases = sorted(root.rglob("*.sqlite3"))

assert len(databases) >= 3

for path in databases:
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)

    try:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    finally:
        db.close()

    print("PASS:", path.relative_to(root), "quick_check")

files = directories = 0

for path in [root, *root.rglob("*")]:
    info = path.lstat()

    assert info.st_gid == 3000, path

    if stat.S_ISDIR(info.st_mode):
        assert stat.S_IMODE(info.st_mode) == 0o2770, path
        directories += 1
    else:
        assert stat.S_ISREG(info.st_mode), path
        assert stat.S_IMODE(info.st_mode) == 0o660, path
        files += 1

print("PASS: Databases:", len(databases))
print("PASS: Files:", files)
print("PASS: Directories:", directories)
PY

echo "=== CLEAN UP VALIDATED FIXTURES ==="

bash "$GUARD" "$SHARED"

rm -rf -- "$STAGE" "$SHARED"

echo "=== VALIDATION COMPLETE ==="
