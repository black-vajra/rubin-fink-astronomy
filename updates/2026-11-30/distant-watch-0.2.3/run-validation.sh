#!/usr/bin/env bash
set -euo pipefail
bundle_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
input_dir="$HOME/rubin-live/archive-validation-input/20261130T162724675018Z"
if [[ ! -f "$input_dir/COMPLETE" ]]; then
    printf '%s\n' "Missing completed archive selection: $input_dir"
    exit 1
fi
"$HOME/rubin-live/venv/bin/python" "$HOME/rubin-live/search/rubin-distant-watch.py" \
    --data-dir "$HOME/rubin-live/distant-archive-validation" \
    --fields "$HOME/rubin-live/search/pots-smoke-field.json" \
    --points 4000 --seeds 10000 --input-kind archive-selection \
    --avro "$input_dir/packets"
"$HOME/rubin-live/venv/bin/python" "$bundle_dir/check-review-catalog.py"
