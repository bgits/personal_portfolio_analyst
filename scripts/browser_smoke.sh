#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PWCLI="${CODEX_HOME:-$HOME/.codex}/skills/playwright/scripts/playwright_cli.sh"
PORT="${PORTFOLIO_BROWSER_SMOKE_PORT:-8765}"
SESSION="portfolio-smoke-$$"
TEMP_DIR="$(mktemp -d)"
API_LOG="$TEMP_DIR/api.log"

cleanup() {
  pwcli --session "$SESSION" close >/dev/null 2>&1 || true
  if [[ -n "${API_PID:-}" ]]; then
    kill "$API_PID" >/dev/null 2>&1 || true
    wait "$API_PID" >/dev/null 2>&1 || true
  fi
  rm -rf "$TEMP_DIR"
}
trap cleanup EXIT

pwcli() {
  (cd "$TEMP_DIR" && bash "$PWCLI" "$@")
}

command -v npx >/dev/null 2>&1 || {
  echo "npx is required for the browser smoke check" >&2
  exit 1
}
[[ -f "$PWCLI" ]] || {
  echo "Playwright CLI wrapper was not found at $PWCLI" >&2
  exit 1
}
[[ -f "$ROOT/apps/web/dist/index.html" ]] || {
  echo "Build the web application before running the browser smoke check" >&2
  exit 1
}

PORTFOLIO_DATABASE_PATH="$TEMP_DIR/smoke.sqlite3" \
  uv run uvicorn app.main:app \
    --app-dir "$ROOT/services/api" --host 127.0.0.1 --port "$PORT" \
    >"$API_LOG" 2>&1 &
API_PID=$!

for _ in {1..60}; do
  if curl --fail --silent "http://127.0.0.1:$PORT/api/health" >/dev/null; then
    break
  fi
  if ! kill -0 "$API_PID" 2>/dev/null; then
    cat "$API_LOG" >&2
    exit 1
  fi
  sleep 0.25
done
if ! curl --fail --silent "http://127.0.0.1:$PORT/api/health" >/dev/null; then
  echo "Browser smoke API did not become healthy." >&2
  cat "$API_LOG" >&2
  exit 1
fi

pwcli --session "$SESSION" open "http://127.0.0.1:$PORT" >/dev/null
snapshot=""
loaded=0
for _ in {1..60}; do
  snapshot="$(pwcli --session "$SESSION" snapshot)"
  if grep -q "Portfolio Analyst" <<<"$snapshot" && \
    grep -Eq "Performance|Overview|Decision summary" <<<"$snapshot"; then
    loaded=1
    break
  fi
  sleep 0.25
done
if [[ "$loaded" != "1" ]]; then
  echo "Browser smoke dashboard did not finish loading." >&2
  echo "$snapshot" >&2
  cat "$API_LOG" >&2
  exit 1
fi

if ! console_errors="$(pwcli --session "$SESSION" console error)"; then
  echo "Browser smoke could not inspect the browser console." >&2
  cat "$API_LOG" >&2
  exit 1
fi
if grep -Eiq "uncaught|unhandled|typeerror|referenceerror" <<<"$console_errors"; then
  echo "$console_errors" >&2
  exit 1
fi

echo "Real-browser dashboard smoke check passed."
