SHELL := /bin/bash

.PHONY: setup dev api web test lint check build clean

setup:
	uv sync --extra dev
	pnpm --dir apps/web install

dev:
	./scripts/dev.sh

api:
	uv run uvicorn app.main:app --app-dir services/api --reload --host 127.0.0.1 --port 8000

web:
	pnpm --dir apps/web dev

test:
	uv run pytest
	pnpm --dir apps/web test -- --run

lint:
	uv run ruff check packages services tests scripts
	uv run ruff format --check packages services tests scripts
	pnpm --dir apps/web lint
	uv run python scripts/check_docs.py
	uv run python scripts/check_architecture.py

build:
	pnpm --dir apps/web build

check: lint test build

clean:
	rm -rf .pytest_cache .ruff_cache apps/web/dist apps/web/coverage
