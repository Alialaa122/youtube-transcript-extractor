#!/usr/bin/env bash
# Create a virtual environment and install the extractor's dependencies.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "Python 3 was not found. Install Python 3.10+ and try again." >&2
    exit 1
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Python 3.10 or newer is required." >&2
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "Creating a virtual environment in .venv ..."
    "$PYTHON" -m venv .venv
fi

echo "Installing the required packages ..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if ! .venv/bin/python -c "import tkinter" >/dev/null 2>&1; then
    echo
    echo "Note: Tkinter is missing, so the desktop app cannot start."
    echo "  Debian/Ubuntu: sudo apt install python3-tk"
    echo "  Fedora:        sudo dnf install python3-tkinter"
    echo "  macOS/Homebrew: brew install python-tk"
    echo "The command-line extractor still works without it."
fi

echo
echo "Installation complete."
echo
echo "  Start the desktop app:   ./run-gui.sh"
echo "  Use the command line:    .venv/bin/python extract.py <url>"
