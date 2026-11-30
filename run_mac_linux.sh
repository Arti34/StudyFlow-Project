#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v npm >/dev/null; then echo 'Install Node.js 22 and npm first.'; exit 1; fi
if [ ! -d .venv ]; then python3 -m venv .venv; fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m backend.backup_db
(cd frontend && npm install)
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
API_PID=$!
trap 'kill "$API_PID" 2>/dev/null || true' EXIT
echo 'Open http://127.0.0.1:5173'
(cd frontend && npm run dev)
