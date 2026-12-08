#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)

FIXTURE=$(mktemp -d "$HOME/.rubin-deployment-test.XXXXXX")
ROOT="$FIXTURE/deployments"

echo "Deployment fixture: $FIXTURE"

release_name() {
    local digest
    digest=$(sha256sum "$1/SHA256SUMS")
    digest=${digest%% *}
    printf 'shared-storage-1.0.0-%s\n' "${digest:0:16}"
}

mkdir "$FIXTURE/legacy"
printf 'Original application\n' > "$FIXTURE/legacy/sentinel"

BASELINE=$(sha256sum "$FIXTURE/legacy/sentinel")

bash "$HERE/stage-deployment.sh" "$ROOT"

A=$(release_name "$HERE")

[[ -d "$ROOT/$A" ]]
[[ ! -e "$ROOT/current" && ! -L "$ROOT/current" ]]

echo "PASS: Installation does not select a release"

bash "$HERE/stage-deployment.sh" "$ROOT"

echo "PASS: Repeat installation"

bash "$HERE/select-deployment.sh" "$ROOT" "$A"

[[ "$(readlink "$ROOT/current")" == "$A" ]]

echo "PASS: Initial release selection"

mkdir "$FIXTURE/release-b"
cp -a "$HERE/." "$FIXTURE/release-b/"

printf '\nSynthetic second release\n' \
    >> "$FIXTURE/release-b/README.md"

(
    cd "$FIXTURE/release-b"

    find . -type f ! -path './SHA256SUMS' -printf '%P\0' |
        sort -z |
        xargs -0 sha256sum > SHA256SUMS
)

B=$(release_name "$FIXTURE/release-b")

[[ "$A" != "$B" ]]

bash "$FIXTURE/release-b/stage-deployment.sh" "$ROOT"

[[ "$(readlink "$ROOT/current")" == "$A" ]]

bash "$HERE/select-deployment.sh" "$ROOT" "$B"

[[ "$(readlink "$ROOT/current")" == "$B" ]]

echo "PASS: Second release selection"

bash "$HERE/select-deployment.sh" "$ROOT" "$A"

[[ "$(readlink "$ROOT/current")" == "$A" ]]

echo "PASS: Rollback to previous release"

printf '\nInjected corruption\n' >> "$ROOT/$B/README.md"

if bash "$HERE/select-deployment.sh" "$ROOT" "$B"; then
    echo "FAIL: Corrupted release selected"
    exit 1
fi

[[ "$(readlink "$ROOT/current")" == "$A" ]]

echo "PASS: Corrupted release rejected"

if bash "$FIXTURE/release-b/stage-deployment.sh" "$ROOT"; then
    echo "FAIL: Corrupted installation accepted"
    exit 1
fi

grep -q 'Injected corruption' "$ROOT/$B/README.md"

echo "PASS: Corrupted installation not overwritten"

if bash "$HERE/select-deployment.sh" "$ROOT" "../legacy"; then
    echo "FAIL: Invalid release name accepted"
    exit 1
fi

[[ "$(readlink "$ROOT/current")" == "$A" ]]

echo "PASS: Invalid release selection rejected"

[[ "$(sha256sum "$FIXTURE/legacy/sentinel")" == "$BASELINE" ]]

echo "PASS: Legacy application preserved"

rm -rf -- "$FIXTURE"

echo "=== DEPLOYMENT TESTS COMPLETE ==="
