#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export APPROVETRUST_HTTPS=1

(cd "$ROOT/backend" && source .venv/bin/activate && APPROVETRUST_HTTPS=1 python wsgi.py) &
BACK_PID=$!

(cd "$ROOT/frontend" && VITE_API_TARGET=https://127.0.0.1:5443 npm run dev) &
FRONT_PID=$!

trap "kill $BACK_PID $FRONT_PID 2>/dev/null || true" INT TERM EXIT
wait
