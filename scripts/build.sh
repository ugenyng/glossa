#!/bin/bash
# Builds dist/Glossa.app with the active Python environment.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
"$PYTHON" scripts/licenses.py build/THIRD_PARTY_LICENSES.txt
"$PYTHON" -m PyInstaller --noconfirm --clean --log-level WARN Glossa.spec
rm -rf dist/Glossa  # PyInstaller's intermediate folder
codesign --verify --deep --strict dist/Glossa.app
echo "Built dist/Glossa.app"
