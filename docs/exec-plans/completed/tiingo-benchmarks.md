# Tiingo daily benchmark integration

Status: Completed
Started: 2026-07-14
Completed: 2026-07-14
Archived: 2026-07-19

## Outcome

Use a server-side Tiingo API key to attach one explicitly configured daily total-return
benchmark to every complete reviewed portfolio return series. Cache normalized adjusted
closes locally, align the benchmark to the portfolio valuation calendar, expose benchmark
lineage beside the Performance tear sheet, and enable the benchmark-relative metrics whose
inputs and minimum-history gates are satisfied.

The default configured benchmark is `SPY`, labeled as an S&P 500 ETF proxy. Operators can
change the symbol and label through backend environment variables without exposing the API
key or provider requests to browser code.

## Non-goals

- Treating an ETF proxy as the exact return of an index or as the uniquely correct benchmark
  for every portfolio
- Selecting a benchmark dynamically from current holdings
- Supporting multiple simultaneous comparison series in V1
- Reconstructing portfolio returns from benchmark or holdings prices
- Upgrading Modified Dietz portfolio intervals to verified TWR
- Building Fama-French factors, ETF factor proxies, or a sourced risk-free series
- Replacing the fixed 4.00% risk-free assumption in Sharpe, alpha, or Treynor calculations
- Fetching provider data from the browser or placing `TIINGO_API_KEY` in a `VITE_` variable
- Making dashboard reads depend on a live third-party request

## Evidence and constraints

- The authoritative portfolio input remains the persisted cash-flow-reviewed
  `DailyReturnSeries`. Benchmark data can compare with that series but cannot improve its
  evidence status.
- Tiingo end-of-day `adjClose` incorporates split and dividend adjustments. The resulting
  series is labeled an adjusted-close total-return proxy, not an index return.
- The API key lives only in the ignored repository-root `.env` file and is loaded by backend
  harness commands. It is sent in an authorization header and never logged or returned.
- Raw Tiingo responses are parsed at the service boundary and discarded. Only normalized
  date, symbol, provider, adjusted close, and fetch timestamp fields are stored in SQLite.
- Analytics remains independent of HTTP, Tiingo, FastAPI, and SQLite. It receives typed
  benchmark price or return inputs and performs deterministic alignment and calculations.
- Benchmark synchronization runs at API startup, after a successful reviewed import, or by
  an explicit refresh command/endpoint. Dashboard GET requests are cache-only.
- Alignment uses the latest benchmark close on or before each portfolio valuation date,
  rejects observations more than four calendar days old, and never looks forward.
- Provider failures, missing credentials, stale prices, or incomplete date coverage leave
  benchmark-dependent metrics unavailable without blocking portfolio imports or the rest of
  the dashboard.
- The application is local-first and Tiingo's individual plans are for internal use. Public
  hosting or redistribution still requires market-data licensing review.

## Milestones

- [x] Add typed benchmark price, aligned return, summary, and dashboard contracts.
- [x] Add a strict Tiingo adjusted-close provider with privacy-safe error handling.
- [x] Add SQLite benchmark-price caching and cache metadata queries.
- [x] Add startup, post-import, explicit API, and `make benchmark-sync` refresh paths.
- [x] Add deterministic no-lookahead calendar alignment with stale-observation blocking.
- [x] Enable benchmark return, active return, alpha, beta, correlation, R-squared,
  information ratio, Treynor ratio, and rolling beta with explicit history gates.
- [x] Add a benchmark overlay and lineage/coverage disclosures to the Performance tear sheet.
- [x] Update product, architecture, reliability, security, quality, and active V1 plan docs.
- [x] Add provider, cache, alignment, metric, API, and frontend tests.
- [x] Run `make check` and a privacy-safe live Tiingo synchronization probe.

## Acceptance criteria

- `TIINGO_API_KEY` is read only by backend processes and never appears in API responses,
  browser bundles, logs, test snapshots, committed files, or command output.
- `.env` is ignored by Git and owner-readable/writable only.
- The default `SPY` adjusted-close series can be fetched from Tiingo using the configured
  key, normalized, and cached without persisting the raw response.
- A dashboard GET performs no external network request and remains available when Tiingo is
  unavailable.
- The aligned benchmark has exactly one point per portfolio valuation point, uses no future
  prices, carries the prior close only within the documented four-calendar-day limit, and
  keeps all relative metrics unavailable if complete alignment fails.
- Benchmark cumulative return is compounded from aligned adjusted-close returns and appears
  as a clearly labeled proxy overlay without changing the portfolio return methodology.
- Benchmark return and geometric active return are available for any complete aligned
  series. Alpha, beta, correlation, R-squared, information ratio, and Treynor require at
  least 20 aligned return observations. Latest rolling beta requires 252.
- Alpha and Treynor continue to disclose the fixed 4.00% annual effective risk-free
  assumption; no sourced-risk-free claim is introduced.
- Provider authentication, quota, transport, malformed-payload, missing-coverage, and stale
  data failures use stable privacy-safe states and do not reveal response bodies or secrets.
- Only synthetic market and portfolio data appear in committed tests.
- `make check` passes.

## Decision log

- 2026-07-14: Use one configured primary benchmark in V1, defaulting to `SPY`, rather than
  inferring suitability from holdings or adding a multi-benchmark selector prematurely.
- 2026-07-14: Cache normalized adjusted closes in SQLite. The current history volume is
  small and local; partitioned Parquet remains the future boundary for broad asset universes.
- 2026-07-14: Refresh at lifecycle mutation points and through an explicit command/endpoint.
  Dashboard reads remain deterministic and cache-only.
- 2026-07-14: Align with backward as-of prices and a four-calendar-day staleness ceiling so
  weekends and market holidays do not manufacture gaps, while future data is impossible.
- 2026-07-14: Treat `adjClose` as a dividend- and split-adjusted ETF total-return proxy.
  Preserve the provider, symbol, price-date lineage, and proxy label throughout the API/UI.
- 2026-07-14: Use conventional daily relative statistics over the identical aligned return
  intervals. Annualized alpha is arithmetic Jensen alpha using 252 periods; active return is
  the geometric wealth ratio; information ratio uses arithmetic active daily returns.

## Progress log

- 2026-07-14: Reviewed product, architecture, design, security, reliability, current V1,
  strategy tear-sheet, types, analytics, API, persistence, UI, and test seams.
- 2026-07-14: Confirmed the ignored `.env` contains `TIINGO_API_KEY` without reading or
  printing its value, and tightened its permissions from `0644` to `0600`.
- 2026-07-14: Created this execution plan before behavior changes.
- 2026-07-14: Implemented the typed provider boundary, normalized SQLite cache, lifecycle
  and explicit synchronization paths, deterministic no-lookahead alignment, relative
  metrics, API contracts, and benchmark-aware dashboard presentation.
- 2026-07-14: Live synchronization cached 764 `SPY` adjusted-close observations from
  2023-06-23 through 2026-07-10. The synthetic demo aligned all 790 valuation observations
  from 2023-07-03 through 2026-07-10 and enabled beta plus rolling beta without exposing the
  key or provider payload.
- 2026-07-14: Browser-validated the Overview, Performance, and Data & Methodology evidence
  surfaces against the live local cache. The Performance page showed the benchmark overlay,
  lineage, relative metrics, and fixed-risk-free disclosure with zero console errors.
- 2026-07-14: `make check` passed: Ruff, TypeScript, ESLint, documentation and architecture
  checks, 61 Python tests, 15 frontend tests, and the production web build.

## Validation commands

```bash
uv run pytest tests/test_benchmarks.py tests/test_tear_sheet.py tests/test_api.py
pnpm --dir apps/web test -- --run
make benchmark-sync
make check
make dev
```

## Remaining external inputs

- A user decision if `SPY` is not the intended primary benchmark for this account
- An aligned sourced risk-free series to replace the fixed 4.00% assumption
- A governed factor-return history contract for attribution; tiered loading analysis is owned
  by `tiered-factor-evidence.md`
- Market-data licensing review before any public hosting or redistribution
