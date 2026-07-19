SHELL := /bin/bash

.PHONY: setup dev api web daily-returns codex-import benchmark-sync historical-demo-sync demo-data-export security-history-sync publication-check test lint check build browser-install browser-smoke crap clean

setup:
	uv sync --extra dev
	pnpm --dir apps/web install

dev:
	./scripts/dev.sh

api:
	@set -a; test ! -f .env || . ./.env; set +a; \
		uv run uvicorn app.main:app --app-dir services/api --reload --host 127.0.0.1 --port 8000

web:
	pnpm --dir apps/web dev

daily-returns:
	@test -n "$(BALANCE_CSV)" || (echo "BALANCE_CSV is required" && exit 2)
	@test -n "$(CASH_FLOW_CSV)" || (echo "CASH_FLOW_CSV is required" && exit 2)
	@test -n "$(OUTPUT)" || (echo "OUTPUT is required" && exit 2)
	@test "$(FLOW_REVIEW_COMPLETE)" = "1" || \
		(echo "Set FLOW_REVIEW_COMPLETE=1 only after resolving every candidate" && exit 2)
	@uv run python scripts/build_daily_return_history.py \
		"$(BALANCE_CSV)" "$(CASH_FLOW_CSV)" --output "$(OUTPUT)" \
		--confirm-flow-review-complete \
		--default-flow-weight "$(or $(FLOW_WEIGHT),0.5)" \
		--max-calendar-gap-days "$(or $(MAX_CALENDAR_GAP_DAYS),4)" \
		$(if $(filter 1,$(OVERWRITE)),--overwrite,)

codex-import:
	@test -n "$(POSITIONS_CSV)" || (echo "POSITIONS_CSV is required" && exit 2)
	@test -n "$(BALANCE_CSV)" || (echo "BALANCE_CSV is required" && exit 2)
	@test -n "$(CASH_FLOW_CSV)" || (echo "CASH_FLOW_CSV is required" && exit 2)
	@test -n "$(ACCOUNT_NAME)" || (echo "ACCOUNT_NAME is required" && exit 2)
	@test "$(FLOW_REVIEW_COMPLETE)" = "1" || \
		(echo "Set FLOW_REVIEW_COMPLETE=1 only after resolving every candidate" && exit 2)
	@uv run python scripts/import_codex_fidelity_account.py \
		"$(POSITIONS_CSV)" "$(BALANCE_CSV)" "$(CASH_FLOW_CSV)" \
		--name "$(ACCOUNT_NAME)" \
		--api-base "$(or $(API_BASE),http://127.0.0.1:8000)" \
		--confirm-flow-review-complete \
		--default-flow-weight "$(or $(FLOW_WEIGHT),0.5)" \
		--max-calendar-gap-days "$(or $(MAX_CALENDAR_GAP_DAYS),4)"

benchmark-sync:
	@set -a; test ! -f .env || . ./.env; set +a; \
		uv run python scripts/sync_benchmark.py

historical-demo-sync:
	@uv run python scripts/sync_historical_demo.py

demo-data-export:
	@test -n "$(DEMO_SOURCE_DB)" || (echo "DEMO_SOURCE_DB is required" && exit 2)
	@test "$(ACKNOWLEDGE_TIINGO_REDISTRIBUTION)" = "1" || \
		(echo "Set ACKNOWLEDGE_TIINGO_REDISTRIBUTION=1 only after review" && exit 2)
	@uv run python scripts/export_bundled_demo_data.py "$(DEMO_SOURCE_DB)" \
		--acknowledge-tiingo-redistribution $(if $(filter 1,$(OVERWRITE)),--overwrite,)

security-history-sync:
	@test -n "$(PORTFOLIO_ID)" || (echo "PORTFOLIO_ID is required" && exit 2)
	@set -a; test ! -f .env || . ./.env; set +a; \
		uv run python scripts/sync_security_history.py "$(PORTFOLIO_ID)" \
		$(if $(filter 1,$(FORCE)),--force,)

publication-check:
	uv run python scripts/check_publication_safety.py

test:
	uv run pytest
	uv run python .agents/skills/fidelity-balance-history/scripts/test_parse_balance_history.py
	uv run python .agents/skills/fidelity-cash-flow-history/scripts/test_normalize_activity_cash_flows.py
	uv run python .agents/skills/fidelity-positions-export/scripts/test_validate_positions_export.py
	pnpm --dir apps/web test -- --run

lint:
	uv run ruff check packages services tests scripts
	uv run ruff format --check packages services tests scripts
	uv run mypy --follow-imports=skip \
		services/api/app/stored_payloads.py services/api/app/return_view_handoffs.py \
		packages/analytics/portfolio_analyst/ingest/fidelity.py \
		packages/analytics/portfolio_analyst/ingest/history.py
	pnpm --dir apps/web lint
	uv run python scripts/check_docs.py
	uv run python scripts/check_architecture.py
	uv run python scripts/check_api_contract.py
	uv run python scripts/check_frontend_styles.py
	$(MAKE) publication-check

build:
	pnpm --dir apps/web build

browser-install:
	@temp_dir="$$(mktemp -d)"; \
		trap 'rm -rf "$$temp_dir"' EXIT; \
		cd "$$temp_dir"; \
		"$(CURDIR)/scripts/playwright_cli.sh" install-browser chromium --with-deps

browser-smoke:
	./scripts/browser_smoke.sh

crap:
	uv run python scripts/crap_report.py $(CRAP_ARGS)

check: lint test build browser-smoke

clean:
	rm -rf .crap .pytest_cache .ruff_cache apps/web/dist apps/web/coverage
