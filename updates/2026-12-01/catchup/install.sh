#!/usr/bin/env bash
set -euo pipefail
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
python="$HOME/rubin-live/venv/bin/python"
"$python" -c 'import astropy, fastavro, yaml'
"$python" "$bundle/test-catchup.py"
destination="$HOME/rubin-live/operations"
mkdir -p "$destination"
if [[ -f "$destination/rubin-catchup.py" ]]; then
    backup=$(mktemp -d "$HOME/Downloads/rubin-catchup-backup-XXXXXXXX")
    cp -p "$destination/rubin-catchup.py" "$backup/"
    if [[ -f "$destination/rubin-catchup" ]]; then cp -p "$destination/rubin-catchup" "$backup/"; fi
    printf 'Previous launcher backed up: %s\n' "$backup"
fi
install -m 0644 "$bundle/rubin-catchup.py" "$destination/rubin-catchup.py"
install -m 0755 "$bundle/rubin-catchup" "$destination/rubin-catchup"
printf 'Installed. Prepare a request with:\n%s plan --open\n' "$destination/rubin-catchup"
