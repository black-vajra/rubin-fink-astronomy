#!/usr/bin/env bash
set -euo pipefail
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec "$HOME/rubin-live/venv/bin/python" "$bundle/install.py" "$@"
