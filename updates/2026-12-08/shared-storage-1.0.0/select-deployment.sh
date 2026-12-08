#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C

[[ $# -eq 2 ]] || {
    echo "Usage: $0 DEPLOYMENT_ROOT RELEASE_NAME" >&2
    exit 2
}

[[ "$EUID" -ne 0 ]]

ROOT=$(realpath -e -- "$1")
HOME_REAL=$(realpath -e -- "$HOME")
NAME=$2

[[ "$ROOT" == "$HOME_REAL/"* ]]
[[ "$ROOT" != /srv/research/* ]]
[[ -d "$ROOT" && -O "$ROOT" ]]

MODE=$(stat -c '%a' "$ROOT")
(( (8#$MODE & 0022) == 0 ))

[[ "$NAME" =~ ^shared-storage-1\.0\.0-[a-f0-9]{16}$ ]]

exec 9>"$ROOT/.deployment.lock"
flock -x 9

DEST="$ROOT/$NAME"

[[ -d "$DEST" && ! -L "$DEST" ]]

(
    cd "$DEST"

    [[ -z "$(find . ! -type d ! -type f -print -quit)" ]]

    cmp SHA256SUMS <(
        find . -type f ! -path './SHA256SUMS' -printf '%P\0' |
            sort -z |
            xargs -0 sha256sum
    )
)

DIGEST=$(sha256sum "$DEST/SHA256SUMS")
DIGEST=${DIGEST%% *}

[[ "$NAME" == "shared-storage-1.0.0-${DIGEST:0:16}" ]]

CURRENT="$ROOT/current"
PREVIOUS=none

if [[ -L "$CURRENT" ]]; then
    PREVIOUS=$(readlink -- "$CURRENT")

    [[ "$PREVIOUS" =~ ^shared-storage-1\.0\.0-[a-f0-9]{16}$ ]]

elif [[ -e "$CURRENT" ]]; then
    echo "FAIL: current is not a symbolic link" >&2
    exit 1
fi

if [[ "$PREVIOUS" == "$NAME" ]]; then
    echo "PASS: Release already selected: $NAME"
    exit 0
fi

TEMP=$(mktemp -d "$ROOT/.selection.XXXXXX")

trap 'rm -rf -- "$TEMP"' EXIT

ln -s -- "$NAME" "$TEMP/current"

mv -Tf -- "$TEMP/current" "$CURRENT"

[[ "$(readlink -- "$CURRENT")" == "$NAME" ]]
[[ "$(realpath -e -- "$CURRENT")" == "$DEST" ]]

echo "Previous release: $PREVIOUS"
echo "Selected release: $NAME"
echo "PASS: Atomic release selection"
echo "No services started or restarted."
