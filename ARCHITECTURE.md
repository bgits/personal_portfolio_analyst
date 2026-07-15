# Architecture

## System shape

Portfolio Analyst is a local-first, upload-driven web application. The browser
talks to a FastAPI service. The service parses Fidelity exports at a typed
boundary, stores normalized records in SQLite, calls a deterministic analytics
package, and returns a dashboard projection.

```mermaid
flowchart LR
    CHROME["Signed-in Fidelity tab"] --> CODEX["Codex Fidelity skills"]
    CODEX --> CSV["Private positions CSV"]
    CODEX --> DAILY["Private daily account values"]
    CODEX --> FLOWS["Reviewed external-flow candidates"]
    MANUAL["Manual BalanceHistory, positions, and raw Activity/reviewed flows"] --> INGEST
    CSV --> INGEST["Typed ingestion boundary"]
    HISTORY["Optional monthly history CSV"] --> INGEST
    DAILY --> INGEST
    FLOWS --> INGEST
    TIINGO["Tiingo EOD API"] --> PROVIDER["Server-side adjusted-close adapters"]
    PROVIDER --> MARKET["Normalized benchmark and security-price caches"]
    INGEST --> QUALITY["Validation and capability gates"]
    QUALITY --> SQLITE["SQLite normalized state"]
    SQLITE --> ANALYTICS["Deterministic analytics"]
    MARKET --> ANALYTICS
    ANALYTICS --> API["FastAPI dashboard projection"]
    API --> UI["React working surface"]
    QUALITY --> UI
```

## Dependency rules

The enforced dependency direction is:

1. `types`: stable domain shapes and enums
2. `ingest`: untrusted file parsing and normalization
3. `analysis`: pure calculations over validated types
4. `service`: persistence, HTTP, and application orchestration
5. `UI`: rendering and user interaction

`packages/analytics` cannot import service or UI modules. Cross-cutting concerns
such as market data will enter analysis through explicit provider interfaces.
The structural rule is checked by `scripts/check_architecture.py`.

## Storage

- SQLite is the V1 system of record for normalized portfolios and analysis inputs.
- Raw uploads are parsed in memory and discarded.
- Raw Fidelity Activity exports may be previewed through the local API for conservative
  candidate classification. The preview and submitted resolution map are ephemeral and are
  not stored as source evidence.
- Validated daily return summaries and points, including their normalized account values,
  may be stored after the complete import passes; raw positions, pasted BalanceHistory
  responses, and activity exports are not stored.
- V1 market caches store only normalized portfolio/provider symbols, provider, price date,
  adjusted close, request status, and timestamps in SQLite. Raw provider responses and API
  credentials are never persisted there.
- Large future market histories belong in partitioned Parquet files, queried by
  the analytics layer through a provider adapter.
- Database access is centralized in the API process and uses short transactions.
- The schema stays portable so a later PostgreSQL migration does not reshape the
  domain model.

## Analytical trust boundary

Every dashboard metric belongs to a capability tier:

- Snapshot: allocation, valuation, and concentration
- Historical risk: eligible non-cash holdings use exact shared-date Tiingo adjusted-close
  returns and Ledoit-Wolf covariance; ineligible assets are disclosed and a complete proxy
  model is used when fewer than two assets pass. The dashboard receives a typed top-capital
  matrix projection from analytics rather than rebuilding covariance in service or browser;
  an on-demand portfolio endpoint projects the same complete ordered matrix for the
  virtualized full-universe inspector
- Deterministic stress: instantaneous current-snapshot shocks over normalized modeled
  holdings, with unsupported value retained in the full-portfolio denominator and no
  probability, forecast, VaR, or trade contract
- Performance estimate: Modified Dietz results from statement-period inputs
- Daily return history: cash-flow-reviewed daily valuation returns, with daily
  Modified Dietz estimates on date-only external-flow intervals
- Benchmark-relative analysis: a configured adjusted-close ETF proxy aligned without
  look-ahead to the complete daily portfolio calendar
- Verified performance: reserved for provider-calculated returns or sufficient
  valuation and external-flow evidence

The UI renders unavailable capabilities as unavailable. It does not manufacture
fallback numbers.

## Runtime

- Development: Vite on port 5173 proxies API requests to FastAPI on port 8000.
- Production: the built web bundle can be served by FastAPI from `apps/web/dist`.
- Health: `GET /api/health`
- Benchmark refresh: API startup, successful reviewed import, `make benchmark-sync`, or
  `POST /api/benchmarks/refresh`; dashboard GET requests are cache-only.
- Security-history refresh: API startup for one portfolio, successful import,
  `make security-history-sync PORTFOLIO_ID=...`, or
  `POST /api/portfolios/{id}/security-history/refresh`; dashboard GET requests are cache-only.
- Full risk matrix: `GET /api/portfolios/{id}/risk-matrix` computes the complete typed
  presentation projection on demand; the normal dashboard response remains capped at the
  top-20 display projection.
- API contract: FastAPI OpenAPI document at `/docs` in development.
