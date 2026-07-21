#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PWCLI="$ROOT/scripts/playwright_cli.sh"
PORT="${PORTFOLIO_PERFORMANCE_DOCS_PORT:-8766}"
SESSION="performance-docs-$$"
OUTPUT_DIR="${PERFORMANCE_DOCS_OUTPUT_DIR:-$ROOT/output/playwright/performance-docs}"
DEMO_NAME="Demo High Return Low Sharpe"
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

[[ -x "$PWCLI" ]] || {
  echo "Playwright CLI wrapper was not found at $PWCLI" >&2
  exit 1
}
[[ -f "$ROOT/apps/web/dist/index.html" ]] || {
  echo "Build the web application before capturing documentation media." >&2
  exit 1
}

mkdir -p "$OUTPUT_DIR"

env \
  -u TIINGO_API_KEY \
  -u TIINGO_BASE_URL \
  -u PORTFOLIO_FACTOR_PROVIDER_URL \
  -u PORTFOLIO_FACTOR_PROVIDER_TOKEN \
  PORTFOLIO_DATABASE_PATH="$TEMP_DIR/performance-docs.sqlite3" \
  uv run uvicorn app.main:app \
    --app-dir "$ROOT/services/api" --host 127.0.0.1 --port "$PORT" \
    >"$API_LOG" 2>&1 &
API_PID=$!

for _ in {1..480}; do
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
  echo "Performance documentation API did not become healthy." >&2
  cat "$API_LOG" >&2
  exit 1
fi

portfolio_id="$({ curl --fail --silent "http://127.0.0.1:$PORT/api/portfolios"; } | \
  DEMO_NAME="$DEMO_NAME" uv run python -c '
import json
import os
import sys

items = json.load(sys.stdin)
name = os.environ["DEMO_NAME"]
target = next((item for item in items if item.get("name") == name), None)
if target is None:
    raise SystemExit(f"Could not find synthetic demo: {name}")
print(target["id"])
')"
encoded_portfolio_id="$(PORTFOLIO_ID="$portfolio_id" uv run python -c '
import os
from urllib.parse import quote

print(quote(os.environ["PORTFOLIO_ID"], safe=""))
')"
performance_url="http://127.0.0.1:$PORT/portfolios/$encoded_portfolio_id/performance?range=all"

pwcli --session "$SESSION" open "$performance_url" >/dev/null
pwcli --session "$SESSION" resize 1600 1000 >/dev/null
pwcli --session "$SESSION" run-code "async (page) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.reload();
  await page.getByRole('heading', { name: 'Performance details' }).waitFor({ state: 'visible' });
  await page.locator('#tear-sheet-methodology').waitFor({ state: 'attached' });
  await page.evaluate(async () => { await document.fonts.ready; });
  await page.waitForFunction(() => document.querySelectorAll('.recharts-wrapper').length >= 8);
}" >/dev/null

capture_viewport() {
  local selector="$1"
  local filename="$2"
  pwcli --session "$SESSION" run-code "async (page) => {
    const target = page.locator('$selector').first();
    await target.waitFor({ state: 'visible' });
    await target.evaluate((element) => {
      const top = element.getBoundingClientRect().top + window.scrollY;
      window.scrollTo({ top: Math.max(0, top - 152), behavior: 'instant' });
    });
    await page.waitForTimeout(250);
  }" >/dev/null
  pwcli --session "$SESSION" screenshot \
    --filename "$OUTPUT_DIR/$filename" >/dev/null
}

capture_viewport ".page-heading--performance" "performance-overview.png"
capture_viewport "#tear-sheet-replica" "passive-replica.png"
capture_viewport ".tear-sheet-report-grid" "growth-and-key-statistics.png"
capture_viewport "#tear-sheet-growth > article:nth-of-type(3)" "volatility-matched-growth.png"
capture_viewport "#tear-sheet-calendar" "calendar-behavior.png"
capture_viewport "#tear-sheet-diagnostics" "rolling-diagnostics.png"
capture_viewport "#tear-sheet-drawdowns" "drawdowns.png"
capture_viewport "#tear-sheet-distribution" "return-distribution.png"
capture_viewport "#tear-sheet-methodology" "methodology-and-gates.png"

if ! console_errors="$(pwcli --session "$SESSION" console error)"; then
  echo "Could not inspect the browser console after capture." >&2
  cat "$API_LOG" >&2
  exit 1
fi
if grep -Eiq "uncaught|unhandled|typeerror|referenceerror" <<<"$console_errors"; then
  echo "$console_errors" >&2
  exit 1
fi

{
  echo "scenario=$DEMO_NAME"
  echo "route=/portfolios/$portfolio_id/performance?range=all"
  echo "viewport=1600x1000"
  echo "reduced_motion=true"
  echo "external_providers=disabled"
  echo "source_commit=$(git -C "$ROOT" rev-parse HEAD)"
  echo "captured_at_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  for image in "$OUTPUT_DIR"/*.png; do
    shasum -a 256 "$image"
  done
} >"$OUTPUT_DIR/manifest.txt"

echo "Performance documentation screenshots written to $OUTPUT_DIR"
