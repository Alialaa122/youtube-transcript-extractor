#!/usr/bin/env bash
# Launch the desktop app.
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
    exec .venv/bin/python gui.py "$@"
fi

exec python3 gui.py "$@"
