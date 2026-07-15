# Architecture

## System shape

Portfolio Analyst is a local-first, upload-driven web application. The browser
talks to a FastAPI service. The service parses Fidelity and normalized factor
evidence at typed boundaries, can request governed factor evidence through a
backend-only compiler, stores normalized records in SQLite, calls a deterministic
analytics package, and returns a dashboard projection.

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
    FACTORCSV["Normalized style-factor CSV plus lineage"] --> FACTORINGEST["Typed factor-profile boundary"]
    USER["Explicit generate action"] --> FACTORJOB["Durable factor compilation"]
    FACTORJOB --> PROVIDERFACTOR["Configured governed factor provider"]
    PROVIDERFACTOR --> FACTORINGEST
    FACTORJOB --> FACTORSTATUS["Persisted stage, progress, and issues"]
    FACTORINGEST --> QUALITY
    TIINGO["Tiingo EOD API"] --> PROVIDER["Server-side benchmark adapter"]
    PROVIDER --> MARKET["Normalized benchmark cache"]
    INGEST --> QUALITY["Validation and capability gates"]
    QUALITY --> SQLITE["SQLite normalized state"]
    FACTORSTATUS --> SQLITE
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
- The V1 benchmark cache stores only normalized Tiingo symbol, provider, price date,
  adjusted close, and fetch timestamp fields in SQLite. Raw provider responses and API
  credentials are never persisted there.
- A factor attachment is parsed and portfolio-validated before storage. Only evidence that
  passes lineage, long-only, complete-coverage, freshness, and sleeve-governance gates
  atomically replaces the normalized model ID, source, date, benchmark, score convention,
  classifications, and security or completion-sleeve vectors in SQLite. The source CSV is
  discarded.
- Automated factor compilations persist only their lifecycle, sanitized issues, provider and
  formula lineage, readiness, progress, and a one-way holdings-snapshot fingerprint. Provider
  requests contain symbol, display name, current brokerage security type, and snapshot date;
  quantities, weights, values, cost basis, account identity, and transactions stay local. Raw
  provider responses are discarded after validation.
- Generated evidence requires a canonical instrument kind for every holding profile. A failed,
  incomplete, stale, or mismatched compilation never partially replaces a prior valid model.
- Manual and automated factor-model replacements share a serialized SQLite mutation boundary.
  Status responses derive whether a completed compilation still owns the attached model, so a
  later advanced-evidence replacement is visible as superseding rather than rewriting history.
- Large future market histories belong in partitioned Parquet files, queried by
  the analytics layer through a provider adapter.
- Database access is centralized in the API process and uses short transactions.
- The schema stays portable so a later PostgreSQL migration does not reshape the
  domain model.

## Analytical trust boundary

Every dashboard metric belongs to a capability tier:

- Snapshot: allocation, valuation, and concentration
- Proxy risk: modeled covariance, risk contribution, and risk-first transitions
- Weighted factor exposure: current capital weights applied to a fresh, complete,
  versioned security-level style-factor profile
- Factor guardrail transition: a post-validated least-change target over covered current
  holdings and supplied completion sleeves
- Factor-risk attribution: reserved for a future factor covariance matrix and
  security-specific risk forecasts
- Performance estimate: Modified Dietz results from statement-period inputs
- Daily return history: cash-flow-reviewed daily valuation returns, with daily
  Modified Dietz estimates on date-only external-flow intervals
- Benchmark-relative analysis: a configured adjusted-close ETF proxy aligned without
  look-ahead to the complete daily portfolio calendar
- Verified performance: reserved for provider-calculated returns or sufficient
  valuation and external-flow evidence

The UI renders unavailable capabilities as unavailable. It does not manufacture
fallback numbers.

The style-factor contract is deliberately separate from the Tiingo benchmark contract and
from any future governed factor-return source. It provides cross-sectional exposure inputs,
not historical factor returns, expected returns, or a provider risk model. A service-layer
compiler may acquire normalized evidence, but analytics receives only typed factor evidence
and policy inputs and remains independent of CSV, HTTP, FastAPI, and SQLite concerns.

Factor acquisition is an explicit mutation, never a dashboard-read side effect. The service
persists `queued`, `running`, `ready`, `blocked`, or `failed` state and binds each run to the
requesting holdings fingerprint. Analysis readiness requires a valid current-holding model;
rebalance readiness additionally requires a governed completion sleeve.

Active compilation rows use expiring leases and conditional legal transitions. This permits
multiple local API processes to share SQLite without treating another process's live work as
abandoned, and prevents a late provider response from reviving a terminal job.

## Runtime

- Development: Vite on port 5173 proxies API requests to FastAPI on port 8000.
- Production: the built web bundle can be served by FastAPI from `apps/web/dist`.
- Health: `GET /api/health`
- Benchmark refresh: API startup, successful reviewed import, `make benchmark-sync`, or
  `POST /api/benchmarks/refresh`; dashboard GET requests are cache-only.
- Factor evidence attachment: `POST /api/portfolios/{portfolio_id}/factor-model`
- Automated factor compilation: `POST /api/portfolios/{portfolio_id}/factor-compilations`
- Latest compilation state: `GET /api/portfolios/{portfolio_id}/factor-compilations/latest`
- Compilation detail: `GET /api/factor-compilations/{compilation_id}`
- Factor guardrail scenario: `POST /api/portfolios/{portfolio_id}/factor-rebalance`
- Governed provider configuration: backend-only `PORTFOLIO_FACTOR_PROVIDER_URL` and
  `PORTFOLIO_FACTOR_PROVIDER_TOKEN`; HTTPS is required except for loopback development.
- API contract: FastAPI OpenAPI document at `/docs` in development.
