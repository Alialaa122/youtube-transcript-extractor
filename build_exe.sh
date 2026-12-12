#!/usr/bin/env bash
# Build a standalone app for the current operating system.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
    echo "Run ./install.sh first to create the environment."
    exit 1
fi

.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python build_exe.py

echo
echo "The standalone app is in the dist/ folder."
