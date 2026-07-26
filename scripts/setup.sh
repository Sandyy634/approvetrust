#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "=== Backend ==="
python3 -m venv "$ROOT/backend/.venv"
source "$ROOT/backend/.venv/bin/activate"
pip install --upgrade pip
pip install -r "$ROOT/backend/requirements.txt"

echo "=== Frontend ==="
(cd "$ROOT/frontend" && npm install)

echo "=== Seeding demo data ==="
(cd "$ROOT/backend" && python seed.py)

echo
echo "Setup complete. Run scripts/run-dev.sh to launch both servers."
