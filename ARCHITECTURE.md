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
    INGEST --> QUALITY["Validation and capability gates"]
    QUALITY --> SQLITE["SQLite normalized state"]
    SQLITE --> ANALYTICS["Deterministic analytics"]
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
- Large future market histories belong in partitioned Parquet files, queried by
  the analytics layer through a provider adapter.
- Database access is centralized in the API process and uses short transactions.
- The schema stays portable so a later PostgreSQL migration does not reshape the
  domain model.

## Analytical trust boundary

Every dashboard metric belongs to a capability tier:

- Snapshot: allocation, valuation, and concentration
- Proxy risk: modeled covariance, risk contribution, and risk-first transitions
- Performance estimate: Modified Dietz results from statement-period inputs
- Daily return history: cash-flow-reviewed daily valuation returns, with daily
  Modified Dietz estimates on date-only external-flow intervals
- Verified performance: reserved for provider-calculated returns or sufficient
  valuation and external-flow evidence

The UI renders unavailable capabilities as unavailable. It does not manufacture
fallback numbers.

## Runtime

- Development: Vite on port 5173 proxies API requests to FastAPI on port 8000.
- Production: the built web bundle can be served by FastAPI from `apps/web/dist`.
- Health: `GET /api/health`
- API contract: FastAPI OpenAPI document at `/docs` in development.
