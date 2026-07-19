#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PWCLI="$ROOT/apps/web/node_modules/.bin/playwright-cli"

if [[ ! -x "$PWCLI" ]]; then
  echo "Error: Playwright CLI is not installed. Run 'make setup' first." >&2
  exit 1
fi

exec "$PWCLI" "$@"
