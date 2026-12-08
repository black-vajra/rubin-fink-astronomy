#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C

[[ $# -eq 1 ]] || {
    echo "Usage: $0 DEPLOYMENT_ROOT" >&2
    exit 2
}

[[ "$EUID" -ne 0 ]]

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
ROOT=$(realpath -m -- "$1")
HOME_REAL=$(realpath -e -- "$HOME")

# Executable deployments belong to the OS-local user installation.
[[ "$ROOT" == "$HOME_REAL/"* ]]
[[ "$ROOT" != /srv/research ]]
[[ "$ROOT" != /srv/research/* ]]

verify_release() (
    cd -- "$1"

    [[ -z "$(find . ! -type d ! -type f -print -quit)" ]]

    sha256sum --strict -c --quiet SHA256SUMS

    cmp SHA256SUMS <(
        find . -type f ! -path './SHA256SUMS' -printf '%P\0' |
            sort -z |
            xargs -0 sha256sum
    )
)

verify_release "$HERE"

DIGEST=$(sha256sum "$HERE/SHA256SUMS")
DIGEST=${DIGEST%% *}

NAME="shared-storage-1.0.0-${DIGEST:0:16}"

mkdir -p -- "$ROOT"

[[ -O "$ROOT" ]]
MODE=$(stat -c '%a' "$ROOT")
(( (8#$MODE & 0022) == 0 ))

exec 9>"$ROOT/.deployment.lock"
flock -x 9

DEST="$ROOT/$NAME"

if [[ -e "$DEST" || -L "$DEST" ]]; then
    [[ -d "$DEST" && ! -L "$DEST" ]]

    cmp "$HERE/SHA256SUMS" "$DEST/SHA256SUMS"
    verify_release "$DEST"

    echo "PASS: Existing deployment verified: $DEST"
    exit 0
fi

TEMP=$(mktemp -d "$ROOT/.staging.XXXXXX")

trap 'rm -rf -- "$TEMP"' EXIT

cp -a "$HERE/." "$TEMP/"
chmod 700 "$TEMP"

verify_release "$TEMP"

mv -T --no-clobber "$TEMP" "$DEST"

[[ ! -e "$TEMP" ]]

trap - EXIT

verify_release "$DEST"

echo "PASS: Staged deployment: $DEST"
echo "Manifest SHA256: $DIGEST"
echo "No services activated."
