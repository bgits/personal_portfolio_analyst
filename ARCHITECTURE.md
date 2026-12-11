# Architecture

## System shape

Portfolio Analyst is a local-first, upload-driven web application. The browser
talks to a FastAPI service. The service parses Fidelity and normalized factor
evidence at typed boundaries, can request governed factor evidence through a
backend-only compiler, stores normalized records in SQLite, calls a deterministic
analytics package, and returns a dashboard projection.

```mermaid
flowchart LR
    FILES["User-supplied inputs already possessed"] --> CSV["Positions CSV collection"]
    FILES --> DAILY["Pasted BalanceHistory response JSON"]
    FILES --> FLOWS["Activity or reviewed cash-flow CSV collection"]
    CSV --> INGEST["Typed ingestion boundary"]
    HISTORY["Optional monthly history CSV"] --> INGEST
    DAILY --> INGEST
    FLOWS --> INGEST
    TIINGO["Tiingo EOD API"] --> PROVIDER["Server-side adjusted-close adapters"]
    PROVIDER --> MARKET["Normalized benchmark and security-price caches"]
    DEMOBUNDLE["Versioned observed demo return snapshots"] --> DEMOCACHE["Isolated tiingo_demo_snapshot cache"]
    DEMOBUNDLE --> REPLICAJOB
    DEMOCACHE --> ANALYTICS
    FACTORCSV["Normalized style-factor CSV plus lineage"] --> FACTORINGEST["Typed factor-profile boundary"]
    INGEST --> PREPARATION["Automatic analysis preparation"]
    USER["Explicit refresh action"] --> FACTORJOB["Durable factor compilation"]
    PREPARATION --> FACTORJOB
    FACTORJOB --> PROVIDERFACTOR["Configured normalized factor provider"]
    FACTORJOB --> PUBLICCOMPILER["Public-source compiler"]
    TIINGOFACTOR["Tiingo EOD characteristics"] --> PUBLICCOMPILER
    FRENCH["French FF5 plus momentum"] --> PUBLICCOMPILER
    PUBLICCOMPILER --> FACTORINGEST
    PROVIDERFACTOR --> FACTORINGEST
    FACTORJOB --> FACTORSTATUS["Persisted stage, progress, and issues"]
    FACTORINGEST --> QUALITY
    USER --> REPLICAJOB["Durable passive-replica run"]
    PREPARATION --> REPLICAJOB
    REPLICAJOB --> MARKET
    FRENCH --> REPLICAJOB
    REPLICAJOB --> REPLICASTATE["Frozen weights, full path, holdout diagnostics, and status"]
    INGEST --> QUALITY["Validation and capability gates"]
    QUALITY --> SQLITE["SQLite normalized state"]
    FACTORSTATUS --> SQLITE
    REPLICASTATE --> SQLITE
    SQLITE --> ANALYTICS["Deterministic analytics"]
    MARKET --> ANALYTICS
    ANALYTICS --> API["FastAPI dashboard projection"]
    API --> UI["React working surface"]
    API --> EXPORTS["Typed CSV and revision package serializers"]
    QUALITY --> UI
```

Fidelity account setup is manual and file-only. The application and repository tooling do not
access an authenticated Fidelity session or assist with obtaining files from one. Any future
automated Fidelity integration requires Fidelity's written authorization or an approved Fidelity
Access integration.

At the typed ingestion boundary, supported Fidelity and normalized return-evidence fields are
resolved by canonical meaning rather than source position. Presentation-only differences in case,
common separators, camel case, currency suffixes, BOMs, preambles, and additive unknown columns
are normalized before parsing. The resolver rejects duplicate normalized headers and multiple
aliases for one canonical financial field, so schema flexibility cannot silently choose an
arbitrary value. Unknown semantic renames remain explicit schema failures until a reviewed alias
is added.

## Dependency rules

The enforced dependency direction is:

1. `contracts` / `types`: context-owned domain shapes and compatibility re-exports
2. `ingest`: untrusted file parsing and normalization
3. `analysis`: pure calculations over validated types
4. `service`: persistence, HTTP, and application orchestration
5. `UI`: rendering and user interaction

`packages/analytics` cannot import service or UI modules. Cross-cutting concerns
such as market data will enter analysis through explicit provider interfaces.
Factor and passive-replica orchestration depend on consumer-owned storage protocols rather than
the concrete SQLite repository. The structural rule, including service and frontend boundary
checks, is enforced by `scripts/check_architecture.py`.

The FastAPI module exposes a production `app` for ASGI compatibility and a `create_app`
composition root for isolated runtimes. `ApplicationDependencies` owns the repository, temporary
handoff store, providers, seeding, startup synchronization, and background-work settings. Tests
construct applications with temporary state instead of importing or mutating the configured
local database.

`services/api/app/exports` is the service-owned portability boundary. It serializes
`DashboardData` and, for a current transactional snapshot, approved normalized model evidence into
stable CSVs. It does not import provider adapters, parse raw inputs, query SQLite, or recalculate
analytics. A complete export is a fixed-member ZIP of focused rectangular CSVs plus a manifest;
different row grains are never coerced into one sparse table.

## Storage

- SQLite is the V1 system of record for normalized portfolios and analysis inputs.
- Browser storage is a versioned, schema-validated workspace profile, not an analytical system
  of record. It may retain the last portfolio and route, presentation preferences, selected
  table columns, metric-view keys, and portfolio-scoped factor-policy drafts. It must never
  contain raw inputs, account values, return series, solver outputs, target weights, modeled
  dollar changes, provider payloads, or credentials. Invalid or obsolete entries fail closed.
- Raw uploads are parsed in memory and discarded.
- Uploaded filenames are transport metadata only. Stored portfolio lineage uses a stable,
  generic source label and never persists a client filename.
- Return-view CSV import follows that in-memory boundary. An explicit Codex return-view handoff
  may instead create one owner-readable temporary worksheet plus metadata outside SQLite for no
  more than two hours. The metadata stores a token digest rather than the completion token;
  staging and final publication are atomic, and startup plus periodic expiry removes stale,
  incomplete, or malformed directories fail closed.
- Raw Fidelity Activity exports may be previewed through the local API for conservative
  candidate classification. The preview and raw submitted map are ephemeral. SQLite may retain
  only a description-free exact candidate fingerprint and its reviewed resolution so a later
  revision can safely reuse the same decision.
- Validated daily return summaries and points, including their normalized account values,
  may be stored after the complete import passes; raw positions, uploaded account-value CSVs,
  and activity exports are not stored. New reviewed imports write the portfolio and
  reusable exact cash-flow resolutions in one transaction.
- Dashboard composition reads the portfolio, holdings, history, issues, market returns, factor
  evidence, passive-replica result, and latest durable-job states through one SQLite transaction,
  so a response cannot mix revisions.
- Current export composition reuses that transactionally loaded input snapshot. Archived export
  composition reads the exact immutable dashboard envelope and does not add current-only factor
  profiles or other evidence from a later revision. Export responses are generated in memory and
  are not persisted by the service.
- A portfolio ID is stable across accepted updates. The current normalized inputs remain in the
  existing projection tables; before replacement, the prior normalized dashboard is serialized
  into an immutable `(portfolio_id, revision_number)` row. Apply uses one `BEGIN IMMEDIATE`
  transaction to check the expected revision, archive the prior dashboard, replace inputs,
  advance the revision, retain exact reviewed-decision fingerprints, and remove stale
  snapshot-bound factor, passive-replica, and security-history jobs.
- V1 market caches store only normalized portfolio/provider symbols, provider, price date,
  adjusted close, request status, and timestamps in SQLite. Raw provider responses and API
  credentials are never persisted there.
- Illustrative demos use a fixed, versioned scenario registry keyed by canonical portfolio name.
  Startup reconstructs normalized price indices from the narrow Tiingo-derived daily adjusted-
  return snapshot and loads them into an isolated `tiingo_demo_snapshot` cache. Pure analytics
  derives a quarterly-rebalanced hypothetical daily-value path and ending model holdings from that
  exact observed-return matrix. The same matrix feeds benchmark alignment, risk, Rebalance,
  Black-Litterman, benchmark stress, and passive-proxy histories; Rebalance refits it over the
  same dates only when the investor adds candidate assets. Bundled Kenneth R. French FF5
  plus momentum returns complete the passive replica locally. Dashboard reads perform no
  acquisition or write. If any required row is absent, that demo's price-derived surfaces remain
  unavailable as one unit rather than mixing evidence.
- Validated public-factor price fields use a separate normalized SQLite cache for close,
  adjusted close, volume, dividend cash, split factor, and fetch time. Its adjusted closes also
  seed the shared range-aware adjusted-close cache used by benchmark, replica, and historical-
  risk acquisition, so a compatible provider/symbol/date range is not downloaded again. Raw
  Tiingo rows remain outside the persistence boundary.
- Tiingo request coordination stores only provider name, Eastern hourly/daily window starts,
  request counts, a sanitized cooldown, and update time. An atomic request reservation is shared
  by API lifecycle refreshes, explicit harnesses, factor prices, and passive-replica prices, so
  restarts and concurrent local API processes do not reset the application's quota accounting.
- The normalized adjusted-close cache is shared by the configured benchmark and the governed
  passive-replica catalog. Historical-risk acquisition first copies compatible ranges from that
  cache into its provider-symbol projection. Its snapshot-bound durable child stores symbol
  checkpoints, cache/fetch/failure counts, issue, retry time, and worker lease; a quota response
  pauses the same child and the resume loop claims it after the persisted reset, including after
  restart. Analytical risk eligibility is evaluated only after acquisition completes.
  Replica acquisition is sequential and cache-first; its durable run
  record stores only provider/catalog lineage, a daily-series fingerprint, lifecycle state,
  completed public proxy symbols, aggregate cache/fetch progress, a retry time, and a sanitized
  issue. A ready result atomically stores selected proxy weights, historical
  factor loadings, train/holdout dates, full-history and holdout diagnostics, the explicit
  daily-rebalanced return convention, and cumulative comparison paths.
  A failed refresh never deletes the prior ready result.
- A factor attachment is parsed and portfolio-validated before storage. Only evidence that
  passes lineage, long-only, complete-coverage, freshness, and sleeve-governance gates
  atomically replaces the normalized model ID, source, date, benchmark, score convention,
  classifications, and security or completion-sleeve vectors in SQLite. The source CSV is
  discarded.
- Automated factor compilations persist their lifecycle, scoped sanitized issues, per-factor
  evidence coverage, source/formula lineage, readiness, progress, and a one-way holdings-
  snapshot fingerprint. Tiingo receives one symbol and date interval; the public factor-return
  source receives no portfolio data. Remote normalized-provider requests contain symbol,
  display name, brokerage security type, and snapshot date. Quantities, weights, values, cost
  basis, account identity, and transactions stay local. Raw source responses are discarded.
- Generated evidence stores one typed direct, returns-based, or unavailable estimate per
  holding and factor. Partial evidence may replace the current generated analysis atomically
  only when at least one factor is usable; failed or mismatched runs preserve the prior model.
  Unknown instrument kinds remain analysis-only and cannot route rebalance constraints. The
  dashboard projection includes the persisted source manifest so source versions and effective
  dates remain visible without another upstream read.
- Manual and automated factor-model replacements share a serialized SQLite mutation boundary.
  Status responses derive whether a completed compilation still owns the attached model, so a
  later advanced-evidence replacement is visible as superseding rather than rewriting history.
- Large future market histories belong in partitioned Parquet files, queried by
  the analytics layer through a provider adapter.
- Database access is centralized in the API process and uses short transactions.
- Numbered schema migrations run transactionally and are recorded in `schema_migrations` plus
  SQLite `user_version`. Stored dashboard archives and passive-replica results use versioned JSON
  envelopes with explicit legacy upcasters and fail closed on unsupported future versions.
- The schema stays portable so a later PostgreSQL migration does not reshape the domain model.

## Analytical trust boundary

Every dashboard metric belongs to a capability tier:

- Snapshot: allocation, valuation, and concentration
- Historical risk: eligible non-cash holdings use exact shared-date Tiingo adjusted-close
  returns and Ledoit-Wolf covariance. The highest-value qualifying pair, with shared-date count
  and symbol order as deterministic tie-breakers, establishes the 757-price standard core;
  a holding below that standard may join only through the typed material near-history exception
  when it is at least 10% of portfolio value, has at least 90% of the standard observations, and
  retains at least 85% of the core's shared dates. Exceptions and ineligible assets are disclosed,
  and a complete proxy model is used when fewer than two core assets pass. The dashboard receives a typed top-capital
  matrix projection from analytics rather than rebuilding covariance in service or browser;
  an on-demand portfolio endpoint projects the same complete ordered matrix for the
  virtualized full-universe inspector
- Historical efficient frontier: analytics requires a three-year exact-shared-history core,
  applies the same disclosed material near-history exception, uses the resulting longest common
  span available from the five-year cache, and reuses that aligned
  simple-return matrix for annualized arithmetic mean returns, constrained minimum-variance,
  maximum-Sharpe, equal-risk-contribution risk-parity, 41 frontier targets, and 160
  deterministic feasible mixes. The dashboard receives compact typed weight vectors on one
  ordered symbol axis; service and React never recalculate returns, covariance, optimization,
  or Sharpe. Proxy covariance produces an explicit unavailable gate instead of an assumed
  return axis
- Illustrative demos: a complete fixed `tiingo_demo_snapshot` cache supplies each selected
  scenario's exact observed-return matrix through the standard typed boundary. Analytics
  constructs a quarterly-rebalanced hypothetical portfolio and applies the unchanged benchmark,
  three-year risk, frontier, feasible-sampling, preset, Black-Litterman, and benchmark-stress
  paths. Internal `hypothetical_historical` typing separates the constructed portfolio from
  cash-flow-reviewed account evidence; source metadata attributes the observed market inputs
- User return views: a request-scoped Black-Litterman calculation accepts only explicit
  absolute annual return views and confidence for symbols inside the governed historical
  universe. Analytics uses a neutral 4.00% prior, Idzorek uncertainty, and the same historical
  covariance to produce posterior returns and covariance before a compact capped long-only
  posterior frontier, feasible cloud, and named portfolio presets. The service loads normalized
  cached prices and never persists or logs the submitted views or result; React performs no
  posterior or optimization calculation. CSV parsing and the expiring Codex handoff remain
  service-boundary concerns. Both return normalized typed views to React, and only the investor's
  Apply action can feed a completed handoff into analytics
- Deterministic stress: instantaneous current-snapshot shocks over normalized modeled
  holdings, with unsupported value retained in the full-portfolio denominator and no
  probability, forecast, VaR, or trade contract
- Benchmark stress: request-scoped current-holdings beta sensitivity over cache-normalized security
  and configured ETF-proxy adjusted closes. Analytics owns exact-interval alignment, regression,
  coverage gates, loss floors, and aggregation; service reads cached inputs and React only submits a
  bounded shock and presents typed results. No request-time provider or persistence path exists
- Weighted factor exposure: current capital weights applied to a fresh versioned security-
  level profile; generated partial factors normalize only across covered value and expose the
  omitted weight
- Factor guardrail transition: a post-validated least-change target over covered current
  holdings and user-approved current fund/cash or reviewed completion destinations, using only
  explicitly enabled fully covered factors
- Factor-risk attribution: reserved for a future factor covariance matrix and
  security-specific risk forecasts
- Performance estimate: Modified Dietz results from statement-period inputs
- Daily return history: cash-flow-reviewed daily valuation returns, with daily
  Modified Dietz estimates on date-only external-flow intervals
- Hypothetical demo history: a fixed quarterly-rebalanced model portfolio derived from one exact
  bundled observed-return matrix, explicitly separate from investor-account evidence
- Benchmark-relative analysis: a configured adjusted-close ETF proxy aligned without
  look-ahead to the complete daily portfolio calendar
- Historical factor-loading replica: a frozen, long-only mix of at most five governed ETF
  proxies fitted on an earlier public-factor interval and evaluated on a later holdout; this
  is separate from current-snapshot style scores and the configured broad benchmark
- Demo passive replica: the same compiler accepts each selected scenario's explicitly typed
  `hypothetical_historical` series. Startup uses bundled observed proxy returns and public factor
  returns to ensure a fingerprint-current stored result for each demo without credentials or
  network access; dashboard reads only project it.
- Leveraged passive what-if: a request-scoped calculation over a ready replica's stored complete
  portfolio/replica/benchmark path. Analytics converts cumulative paths to aligned returns,
  applies bounded constant exposure and a user-supplied margin-rate assumption, and returns a
  typed comparison path plus diagnostics. The service performs no provider call or persistence,
  and the backend remains authoritative for the settled path and every metric. During direct
  exposure manipulation only, React may derive a formula-version-gated chart preview from the
  latest typed source path already in memory. That preview is never stored, does not calculate or
  replace diagnostics, and is discarded when the matching backend response settles or any guard
  fails.
- Verified performance: reserved for provider-calculated returns or sufficient
  valuation and external-flow evidence

The UI renders unavailable capabilities as unavailable. It does not manufacture
fallback numbers.

The style-factor contract is deliberately separate from the Tiingo benchmark-return contract.
The public-source service adapter parses Tiingo characteristic fields and Kenneth R. French
factor-return archives; deterministic analytics receives only typed daily observations and
produces portfolio-relative proxy estimates. Returns-based loadings are historical co-movement
evidence, not historical factor results, expected returns, or a provider risk model. Analytics
remains independent of CSV, ZIP, HTTP, FastAPI, and SQLite concerns.

Factor acquisition starts from an accepted reviewed import/update mutation or an explicit
refresh mutation, never a dashboard-read side effect. The service
persists `queued`, `running`, `paused`, `ready`, `blocked`, or `failed` state and binds each run
to the requesting holdings fingerprint. A quota-limited public-source run releases its worker
lease, retains validated per-holding price checkpoints and cache/fetch counts, and resumes as the
same compilation after `next_retry_at`. Analysis readiness requires at least one valid factor score;
strict rebalance readiness requires full evidence for every factor plus a governed completion
sleeve. Scoped-scenario configurability is projected independently from complete current-
holding factors, eligible destinations, and canonical routing. Sector and theme constraints
remain unavailable until direct-equity classifications are governed.

Active compilation rows use expiring leases and conditional legal transitions. This permits
multiple local API processes to share SQLite without treating another process's live work as
abandoned, and prevents a late provider response from reviving a terminal job.

Passive-replica generation follows the same import/update-or-refresh mutation rule with its own
lifecycle and
daily-series fingerprint. Service adapters acquire cache-normalized adjusted closes and typed
public-factor observations. A quota-limited run becomes `paused`, releases its worker lease,
retains per-symbol checkpoints, and is resumed by the API-process coordinator after its
persisted retry time. Multiple processes may observe due work, but the conditional claim lets
only one continue it. Deterministic analytics performs common-interval alignment, regression,
subset selection, constrained optimization, and holdout validation without importing HTTP,
FastAPI, or SQLite. Dashboard and status GET requests remain cache-only.

## Runtime

- Development: Vite on port 5173 proxies API requests to FastAPI on port 8000.
- Production: the built web bundle can be served by FastAPI from `apps/web/dist`.
- Health: `GET /api/health`
- Sanitized provider readiness: `GET /api/provider-readiness`; this returns capability booleans
  and impact labels, never credentials or environment values.
- Reviewed imports and updates create factor, eligible passive-replica, and security-history
  child rows before the dashboard response and queue benchmark and child workers after the
  response. The dashboard derives one cache-only preparation projection from those durable
  children, current evidence, reusable price-range metadata, and the persisted provider-capacity
  window.
- Eligible illustrative portfolios load their bundled observed-return matrix and public factor
  snapshot, then ensure their passive-replica child during startup. The result uses the ordinary
  durable rows and API projection without an external provider.
- Benchmark refresh: API startup, successful reviewed import, `make benchmark-sync`, or
  `POST /api/benchmarks/refresh`; dashboard GET requests are cache-only.
- Security-history preparation: successful reviewed import/update, automatic due-job resume,
  `make security-history-sync PORTFOLIO_ID=...`, or
  `POST /api/portfolios/{id}/security-history/refresh`; dashboard GET requests are cache-only.
- Existing-portfolio update: preflight with
  `POST /api/portfolios/{id}/updates/fidelity-evidence/preview`, then apply the returned
  revision and fingerprint at `POST /api/portfolios/{id}/updates/fidelity-evidence`.
- Revision history: `GET /api/portfolios/{id}/revisions` and
  `GET /api/portfolios/{id}/revisions/{revision_number}`.
- Full risk matrix: `GET /api/portfolios/{id}/risk-matrix` computes the complete typed
  presentation projection on demand; the normal dashboard response remains capped at the
  top-20 display projection.
- Benchmark stress: `POST /api/portfolios/{id}/benchmark-stress` accepts one bounded negative
  percentage and returns a cache-only current-holdings sensitivity projection without persistence.
- Return-view CSV import:
  `POST /api/portfolios/{id}/black-litterman/views/import`
- Codex return-view handoff: create with
  `POST /api/portfolios/{id}/black-litterman/handoffs`, poll with
  `GET /api/portfolios/{id}/black-litterman/handoffs/{handoff_id}`, and complete with the scoped
  token at
  `POST /api/portfolios/{id}/black-litterman/handoffs/{handoff_id}/complete`
- Factor evidence attachment: `POST /api/portfolios/{portfolio_id}/factor-model`
- Automated factor compilation: `POST /api/portfolios/{portfolio_id}/factor-compilations`
- Latest compilation state: `GET /api/portfolios/{portfolio_id}/factor-compilations/latest`
- Compilation detail: `GET /api/factor-compilations/{compilation_id}`
- Factor guardrail scenario: `POST /api/portfolios/{portfolio_id}/factor-rebalance`
- Governed replica catalog: `GET /api/passive-replica-catalog`
- Passive-replica generation: `POST /api/portfolios/{portfolio_id}/passive-replica-compilations`
- Latest passive-replica state: `GET /api/portfolios/{portfolio_id}/passive-replica-compilations/latest`
- Passive-replica detail: `GET /api/passive-replica-compilations/{compilation_id}`
- Leveraged passive what-if: `POST /api/portfolios/{portfolio_id}/passive-leverage`
- Governed provider configuration: backend-only `PORTFOLIO_FACTOR_PROVIDER_URL` and
  `PORTFOLIO_FACTOR_PROVIDER_TOKEN`; HTTPS is required except for loopback development.
- Public-source factor configuration: backend-only `TIINGO_API_KEY`; the French factor-return
  archives and Tiingo supported-ticker list are fetched without portfolio values or identity.
- Quota configuration: `PORTFOLIO_TIINGO_HOURLY_REQUEST_LIMIT` defaults to `50`,
  `PORTFOLIO_TIINGO_DAILY_REQUEST_LIMIT` defaults to `1000`, and
  `PORTFOLIO_TIINGO_RESET_GRACE_SECONDS` defaults to `5`. These conservative local limits may
  be raised only to match the configured Tiingo account; an upstream 429 still establishes the
  authoritative cooldown.
- API contract: FastAPI OpenAPI document at `/docs` in development.
