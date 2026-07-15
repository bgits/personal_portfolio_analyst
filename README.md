# Portfolio Analyst

An upload-first Fidelity portfolio analysis dashboard with explicit data-quality
gates, deterministic risk analytics, SQLite persistence, and print-ready reports.

The current V1 accepts a Fidelity-style positions CSV and an optional normalized
monthly-history CSV. It always provides allocation and concentration analysis.
Proxy risk, risk contribution, and risk-first rebalance comparisons are clearly
labeled as modeled results. Historical performance remains unavailable unless the
uploaded evidence supports it. Style-factor analysis can be generated through a
configured governed provider or attached as reviewed normalized evidence; neither
path is presented as licensed Barra output.

## Quick start

```bash
make setup
make dev
```

Open `http://127.0.0.1:5173`. The app creates an illustrative portfolio on first
run so the complete interface can be inspected before importing private data.

For the configured daily benchmark, copy `.env.example` to the ignored root `.env`, set
`TIINGO_API_KEY`, and keep the file mode `0600`. `make dev` loads the key only into backend
processes. The default benchmark is the `SPY` ETF proxy; change
`PORTFOLIO_BENCHMARK_SYMBOL` and `PORTFOLIO_BENCHMARK_NAME` to use another reviewed Tiingo
symbol.

Refresh the normalized benchmark cache without restarting the app with:

```bash
make benchmark-sync
```

### Automated factor evidence

The Factors page starts a durable compilation only when the user chooses **Generate
factor analysis**. Configure its backend-only provider in `.env`:

```bash
PORTFOLIO_FACTOR_PROVIDER_URL=https://provider.example/v1/compile
PORTFOLIO_FACTOR_PROVIDER_TOKEN=replace-with-a-backend-token
```

The URL must use HTTPS, except for an explicit loopback development service, and
must not contain credentials or query parameters. The browser never receives the
token. The provider receives only symbol, display name, current brokerage security
type, and snapshot date; portfolio values, weights, quantities, cost basis, and
transactions remain local.

`TIINGO_API_KEY` alone does not enable factor compilation. The existing Tiingo
adapter supplies end-of-day benchmark prices, not the complete point-in-time
fundamentals, reference-universe normalization, or fund evidence required for all
ten style factors. Without a governed factor provider, generation ends in a visible
blocked state and does not replace any prior valid model.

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
