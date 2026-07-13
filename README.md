# Portfolio Analyst

An upload-first Fidelity portfolio analysis dashboard with explicit data-quality
gates, deterministic risk analytics, SQLite persistence, and print-ready reports.

The current V1 accepts a Fidelity-style positions CSV and an optional normalized
monthly-history CSV. It always provides allocation and concentration analysis.
Proxy risk, risk contribution, and risk-first rebalance comparisons are clearly
labeled as modeled results. Historical performance remains unavailable unless the
uploaded evidence supports it.

## Quick start

```bash
make setup
make dev
```

Open `http://127.0.0.1:5173`. The app creates an illustrative portfolio on first
run so the complete interface can be inspected before importing private data.

## Validation

```bash
make check
```

The check command runs unit tests, boundary tests, frontend tests, type checking,
linting, a production build, documentation checks, and architecture checks.

## Import formats

- Example Fidelity positions export: `fixtures/fidelity_positions_sample.csv`
- Optional monthly history template: `fixtures/monthly_history_sample.csv`

Files are parsed in memory. The V1 stores only normalized records in
`data/app.sqlite3`.

## Repository knowledge

`AGENTS.md` is the map. Product, architecture, design, quality, security,
reliability, and execution decisions live under `docs/` and in
`ARCHITECTURE.md`.
