#!/usr/bin/env bash
# Build the desktop app on macOS / Linux.
set -euo pipefail
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-desktop.txt
.venv/bin/pyinstaller kinetic.spec --noconfirm
echo "Done: dist/Kinetic/"
