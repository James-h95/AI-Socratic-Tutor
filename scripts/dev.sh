#!/usr/bin/env bash
# Local development with auto-reload: Django (uvicorn --reload) on :8000 and
# the Vite dev server on :5173, which proxies /api to Django.
# Open http://localhost:5173. Ctrl+C stops both.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [ ! -x "$ROOT/backend/.venv/bin/uvicorn" ]; then
  echo "Backend venv missing. Run: cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt" >&2
  exit 1
fi
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  echo "Frontend deps missing. Run: cd frontend && npm install" >&2
  exit 1
fi

# Ctrl+C stops both servers (kill 0 = every process in this script's group).
trap 'kill 0' EXIT

(cd "$ROOT/backend" && .venv/bin/uvicorn config.asgi:application --reload --port 8000) &
(cd "$ROOT/frontend" && npm run dev) &

wait
