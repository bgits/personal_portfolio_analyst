#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "$ROOT/.env" ]]; then
  set -a
  source "$ROOT/.env"
  set +a
fi

cleanup() {
  kill "${API_PID:-}" "${WEB_PID:-}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

uv run uvicorn app.main:app --app-dir services/api --reload --host 127.0.0.1 --port 8000 &
API_PID=$!
pnpm --dir apps/web dev --host 127.0.0.1 &
WEB_PID=$!

wait "$API_PID" "$WEB_PID"
