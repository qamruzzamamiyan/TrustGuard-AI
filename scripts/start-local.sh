#!/usr/bin/env bash
# Local demo only. Both servers bind loopback.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/python ]; then
  echo "Create the Python virtual environment and install requirements-bridge.txt first."
  exit 1
fi
if ! command -v pnpm >/dev/null; then echo "Install pnpm first."; exit 1; fi
if [ ! -d node_modules ]; then echo "Run pnpm install --frozen-lockfile first."; exit 1; fi
export NEXT_TELEMETRY_DISABLED=1
export PYTHONPATH="$PWD/backend:$PWD"
export AI_ENGINE_MODE=local_fixture
export APP_ENV=development
mkdir -p .local-data
export DATABASE_URL="sqlite:///$PWD/.local-data/trustguard.db"
export UPLOAD_DIR="$PWD/.local-data/uploads"
export NEXT_PUBLIC_TRUSTGUARD_MODE=local
export NEXT_PUBLIC_TRUSTGUARD_API_URL=
export TRUSTGUARD_ENGINE_URL=http://127.0.0.1:8000
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
bridge=$!
cleanup() { kill "$bridge" 2>/dev/null || true; }
trap cleanup EXIT
trap 'exit 130' INT TERM
for attempt in $(seq 1 30); do
  if ! kill -0 "$bridge" 2>/dev/null; then echo "Backend failed to start."; exit 1; fi
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
curl -fsS http://127.0.0.1:8000/api/health >/dev/null || { echo "Backend unavailable."; exit 1; }
echo "Open http://localhost:3000 for the local TrustGuard demo."
pnpm dev --hostname 127.0.0.1 --port 3000
