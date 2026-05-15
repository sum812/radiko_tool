#!/bin/bash
# Launch Radiko Tool GUI (Linux / macOS)

set -e
cd "$(dirname "$0")"

if [ -d ".venv" ]; then
    # shellcheck disable=SC1091
    source .venv/bin/activate
fi

exec python3 gui.py "$@"
