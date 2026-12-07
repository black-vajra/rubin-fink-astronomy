#!/bin/bash
# Verified launcher for the versioned Rubin general collector.

set -euo pipefail
umask 0077

fail() {
    printf 'FAIL: %s\n' "$*" >&2
    exit 1
}

MODE="${1:-}"

if (( $# != 1 )); then
    fail "Usage: $0 --check|--run"
fi

case "$MODE" in
    --check|--run) ;;
    *) fail "Unsupported launcher mode." ;;
esac

REV=bdb578d92c0a2f201948d3fdc4303aea12fbe01d

NATIVE="$HOME/rubin-live"
DEPLOY="$NATIVE/deployments/collector-${REV:0:7}"
PYTHON="$NATIVE/venv/bin/python"

GUARD="$HOME/sablelinux/tools/maintenance/research-storage-guard.sh"

AUTH="$NATIVE/collector-activation.authorized"

STATE=/srv/research/data/rubin/live/state/collector
ALERTS=/srv/research/data/rubin/live/alerts/unattended

verify_hash() {
    local expected="$1"
    local file="$2"
    local actual

    test -f "$file" && test ! -L "$file" ||
        fail "Invalid required file: $file"

    actual=$(sha256sum "$file" | cut -d' ' -f1)

    test "$actual" = "$expected" ||
        fail "Fingerprint mismatch: $file"

    printf 'PASS: Verified %s\n' "$file"
}

printf '\n=== COLLECTOR PREFLIGHT ===\n'

test -d "$DEPLOY" && test ! -L "$DEPLOY" ||
    fail "Versioned deployment unavailable."

test "$(stat -c '%u:%a' "$DEPLOY")" = "$(id -u):700" ||
    fail "Incorrect deployment ownership or permissions."

test -x "$PYTHON" ||
    fail "Native Python unavailable."

test -x "$NATIVE/venv/bin/finkctl" ||
    fail "Native Fink executable unavailable."

verify_hash \
    cb0257493339bab4da8337dc9fbf90f89f91487711d906fc3f439f29a3d5f537 \
    "$DEPLOY/collect.py"

verify_hash \
    d9a9ffbc498962a323a5d7a7ae905caf385339872f8b562ce7d85173e2e09eb9 \
    "$DEPLOY/shared_atomic.py"

verify_hash \
    acd77ec8a9526d03ca4282138cb6a3df67bdba894dde22e35683f5d74123a0c9 \
    "$GUARD"

(
    cd "$DEPLOY"
    sha256sum --strict -c SHA256SUMS
)

"$GUARD" "$STATE"
"$GUARD" "$ALERTS"

printf '\n=== VERIFY NATIVE RUNTIME ===\n'

FINK_VERSION=$(
    "$PYTHON" -I -B -c \
        'import importlib.metadata as m; print(m.version("fink-client"))'
)

test "$FINK_VERSION" = 12.3.0 ||
    fail "Unvalidated Fink client version."

printf 'PASS: Fink Client %s\n' "$FINK_VERSION"

"$PYTHON" --version

printf '\n=== VERIFY PRIVATE CREDENTIALS METADATA ===\n'

CREDS="$HOME/.finkclient/lsst_credentials.yml"

test -d "$HOME/.finkclient" &&
    test ! -L "$HOME/.finkclient" ||
    fail "Invalid credentials directory."

test -f "$CREDS" && test ! -L "$CREDS" ||
    fail "Credentials file unavailable."

test "$(stat -c '%u:%a' "$HOME/.finkclient")" \
    = "$(id -u):700" ||
    fail "Incorrect credentials directory protection."

test "$(stat -c '%u:%a' "$CREDS")" \
    = "$(id -u):600" ||
    fail "Incorrect credentials file protection."

echo "PASS: Credentials metadata verified."

printf '\n=== VERIFY LOCAL APPLICATION IMPORTS ===\n'

"$PYTHON" -I -B - "$DEPLOY" <<'PY'
import importlib.util
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()

sys.path.insert(0, str(root))

spec = importlib.util.spec_from_file_location(
    "live_collector",
    root / "collect.py"
)

collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

import shared_atomic

assert collector.VERSION == "2.0.0-candidate"

assert Path(shared_atomic.__file__).resolve() == (
    root / "shared_atomic.py"
)

assert callable(collector.main)

print("PASS: Collector imports verified.")
PY

printf '\n=== PREFLIGHT COMPLETE ===\n'

if test "$MODE" = --check; then

    echo "PASS: Offline preflight successful."
    echo "PASS: No acquisition initiated."
    exit 0

fi

printf '\n=== VERIFY ACTIVATION AUTHORIZATION ===\n'

test -f "$AUTH" && test ! -L "$AUTH" ||
    fail "Collector activation is not authorized."

test "$(stat -c '%u:%a' "$AUTH")" \
    = "$(id -u):600" ||
    fail "Invalid activation authorization permissions."

test "$(cat "$AUTH")" = "$REV" ||
    fail "Activation authorization revision mismatch."

printf 'PASS: Explicit activation authorization verified.\n'

exec "$PYTHON" -I -B - "$DEPLOY" <<'PY'
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()

sys.path.insert(0, str(root))

import collect

raise SystemExit(collect.main())
PY
