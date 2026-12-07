#!/bin/bash
# Reconstruct a versioned collector deployment from Git.
# This script never starts or enables acquisition services.

set -euo pipefail
umask 077

fail() {
    printf 'FAIL: %s\n' "$*" >&2
    exit 1
}

if (( $# != 2 )); then
    fail "Usage: $0 GIT_REVISION DEPLOYMENT_PARENT"
fi

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)

REV=$(git -C "$REPO" rev-parse --verify "$1^{commit}")

PARENT=$(realpath -e -- "$2")

NATIVE="$HOME/rubin-live"
PYTHON="$NATIVE/venv/bin/python"

GUARD="$HOME/sablelinux/tools/maintenance/research-storage-guard.sh"

DEST="$PARENT/collector-${REV:0:7}"

test -d "$PARENT" ||
    fail "Deployment parent is not a directory."

test -w "$PARENT" ||
    fail "Deployment parent is not writable."

test -x "$PYTHON" ||
    fail "Native Python runtime unavailable."

test -x "$GUARD" ||
    fail "Research storage guard unavailable."

test ! -e "$DEST" && test ! -L "$DEST" ||
    fail "Deployment already exists: $DEST"

"$GUARD" /srv/research/data/rubin/live/state/collector
"$GUARD" /srv/research/data/rubin/live/alerts/unattended

FINK_VERSION=$(
    "$PYTHON" -I -B -c \
        'import importlib.metadata as m; print(m.version("fink-client"))'
)

test "$FINK_VERSION" = 12.3.0 ||
    fail "Unvalidated Fink client version."

TEMP=$(mktemp -d "$PARENT/.collector-deploy.XXXXXXXX")

cleanup() {
    if test -d "$TEMP"; then
        rm -r -- "$TEMP"
    fi
}

trap cleanup EXIT

git -C "$REPO" show \
    "$REV:src/live-collector/collect.py" \
    > "$TEMP/collect.py"

git -C "$REPO" show \
    "$REV:src/shared/shared_atomic.py" \
    > "$TEMP/shared_atomic.py"

chmod 0600 "$TEMP/"*.py

printf '\n=== VERIFY GIT BLOB IDENTITIES ===\n'

for SOURCE in \
    src/live-collector/collect.py \
    src/shared/shared_atomic.py
do
    FILE=$(basename "$SOURCE")

    EXPECTED=$(git -C "$REPO" rev-parse "$REV:$SOURCE")
    ACTUAL=$(git -C "$REPO" hash-object "$TEMP/$FILE")

    test "$EXPECTED" = "$ACTUAL" ||
        fail "Git blob mismatch: $FILE"

    printf 'PASS: %s\n' "$FILE"
done

printf '\n=== VALIDATE APPLICATION IMPORTS ===\n'

VERSION=$(
    "$PYTHON" -I -B - "$TEMP" <<'PY'
import importlib.util
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))

spec = importlib.util.spec_from_file_location(
    "live_collector", root / "collect.py"
)

collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

import shared_atomic

assert Path(shared_atomic.__file__).resolve() == (
    root / "shared_atomic.py"
)

assert callable(collector.main)
assert callable(collector.supervise)
assert callable(collector.mark_seen)

print(collector.VERSION)
PY
)

printf 'PASS: Collector version %s\n' "$VERSION"

{
    printf 'Application: Rubin General Live Collector\n'
    printf 'Version: %s\n' "$VERSION"
    printf 'Git revision: %s\n' "$REV"
    printf 'Deployment UTC: %s\n' "$(date -u +%FT%TZ)"
    printf 'Hostname: %s\n' "$(hostname)"
    printf 'Kernel: %s\n' "$(uname -r)"
    printf 'Deployment path: %s\n' "$DEST"
    printf 'Activation status: NOT AUTHORIZED\n'

    printf '\n=== Python runtime ===\n'
    "$PYTHON" --version

    printf '\n=== Fink package ===\n'
    printf '%s\n' "$FINK_VERSION"

    printf '\n=== Application fingerprints ===\n'
    (
        cd "$TEMP"
        sha256sum collect.py shared_atomic.py
    )

    printf '\n=== Storage guard fingerprint ===\n'
    sha256sum "$GUARD"

    printf '\n=== Deployment script fingerprint ===\n'
    sha256sum "${BASH_SOURCE[0]}"

} > "$TEMP/DEPLOYMENT-MANIFEST.txt"

(
    cd "$TEMP"

    sha256sum \
        collect.py \
        shared_atomic.py \
        DEPLOYMENT-MANIFEST.txt \
        > SHA256SUMS

    sha256sum -c SHA256SUMS
)

printf '\n=== PUBLISH VERSIONED DEPLOYMENT ===\n'

mv --no-clobber --no-target-directory \
    "$TEMP" "$DEST"

test ! -e "$TEMP" ||
    fail "Deployment publication refused."

trap - EXIT

printf 'PASS: Deployment reconstructed at %s\n' "$DEST"
printf 'PASS: No acquisition services activated.\n'
