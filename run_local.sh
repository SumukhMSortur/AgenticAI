#!/bin/sh
set -eu

cd "$(dirname "$0")"
if command -v python3 >/dev/null 2>&1; then
    exec python3 run_local.py
fi
echo "Install Python 3 and add it to PATH, then run this launcher again." >&2
exit 1
