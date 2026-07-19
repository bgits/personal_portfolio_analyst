# Automated style-factor evidence compilation

Status: Inactive — local lifecycle complete; governed provider, licensing, and completion sleeves deferred
Started: 2026-07-14
Inactivated: 2026-07-19

## Outcome

Make generated style-factor analysis the default Factors experience. A user starts one
compilation from the portfolio already stored in the application, follows a durable staged
status, and receives a fresh typed model, an exact partial-evidence ledger, or a run-level
blocking reason. The existing normalized CSV remains an advanced complete-evidence path.

The compilation layer can acquire a complete normalized provider model or tiered public-source
evidence through backend-only adapters, validates it at the existing typed boundary, and
atomically attaches it to the exact holdings snapshot that requested it. Run-level failure
never removes a prior model. Analysis readiness and rebalance readiness are separate: partial
current-holding factors may support covered-only orientation, while policy bands and the
factor solver require complete evidence and governed completion sleeves.

This plan owns the durable lifecycle, privacy boundary, remote-provider contract, snapshot
binding, and atomic replacement. `tiered-factor-evidence.md` supersedes its original
Tiingo-EOD-only blocker with direct Tiingo characteristics, public return-loading fallbacks,
per-factor missing weight, and strictly gated partial analysis. Direct fundamentals, fund
look-through, external-universe centering, and redistribution approval remain release gates.

## Non-goals

- Calling generated scores licensed MSCI Barra data, official z-scores, historical factor
  results, expected returns, factor returns, factor premia, or factor-risk attribution
- Deriving all ten style characteristics from prices alone or filling missing factors with
  synthetic defaults, zeroes, model guesses, or a large-language-model response
- Assigning policy-band state or optimizing a partially covered generated factor
- Inferring ETF or mutual-fund holdings, classifications, or look-through exposures from a
  fund name
- Calling a provider during dashboard reads or allowing provider latency to block the rest
  of the dashboard
- Sending portfolio weights, market values, quantities, cost basis, account identifiers,
  returns, or transaction history to a factor provider
- Selecting products, creating orders, executing trades, or presenting a completion sleeve
  as personalized advice
- Solving Tiingo fundamentals entitlement, market-data redistribution rights, or public
  multi-tenant security inside the local V1

## Evidence and constraints

### Compilation contract

- A user mutation creates a durable factor-compilation record. Its lifecycle distinguishes
  `queued`, `running`, `paused`, `ready`, `blocked`, and `failed` outcomes. Stages are `queued`,
  `provider_preflight`, `provider_request`, `validation`, `persistence`, and `complete`.
  Each record also carries total, completed, and covered holding counts, covered-value ratio,
  sanitized issue codes, timestamps, provider and formula lineage, readiness, and whether a
  prior valid model was preserved. Only a ready result reaches `complete`; a blocked or failed
  result retains the stage that could not finish.
- A Tiingo quota deferral is nonterminal `paused` work. The same compilation retains validated
  holding-price checkpoints, reused/fetched progress, and `next_retry_at`, releases its worker
  lease, and resumes automatically after the quota window. Completed symbols remain pinned to
  a still-covering validated range for that run even after ordinary cache freshness expires.
- The API projects `current_model` by comparing a ready compilation ID with the currently
  attached model. A later advanced-evidence replacement leaves the durable run in history but
  marks it superseded. While a compilation is queued or running, manual replacement is rejected
  transactionally with HTTP 409 so the two replacement paths cannot overwrite each other.
- Formula lineage remains visibly pending until a provider result passes validation. Blocked or
  failed preflight work says that no formula was acquired; only a ready result displays the
  provider-supplied, identifier-validated formula version.
- `POST /api/portfolios/{portfolio_id}/factor-compilations` accepts no request body and
  returns the persisted compilation with HTTP 202. `GET
  /api/portfolios/{portfolio_id}/factor-compilations/latest` returns the latest record or
  `null`, and `GET /api/factor-compilations/{compilation_id}` returns one compilation for
  polling. The dashboard projection embeds that same latest nullable record.
- Active jobs carry an expiring worker lease. API startup, status reads, and new compilation
  requests recover only expired `queued` or `running` work as `failed` at its last stage with the retryable
  `worker_lease_expired` issue; a second API process sharing SQLite does not fail a live leased job.
  Legal state transitions use compare-and-set guards so a recovered terminal row cannot be
  resurrected or attach late evidence.
- Dashboard reads return only persisted portfolio, factor-model, and latest-compilation state.
  They never start a provider request. Reviewed import/update mutations or the explicit refresh
  boundary own provider access, validation, and persistence.
- Every request is bound to a deterministic fingerprint of the normalized holdings snapshot.
  Before model attachment, the service recomputes the fingerprint. A changed portfolio makes
  the result stale and prevents it from being attached to a different snapshot.
- Output enters through the existing `FactorModelEvidence` boundary. Reviewed vectors remain
  complete. Generated profiles may instead carry all ten per-factor direct, returns-based, or
  unavailable estimates with a non-empty source manifest. Canonical instrument kind is
  mandatory before stock-only constraint routing, never inferred from `Margin`.
- Every positive holding, lineage field, date, formula, long-only rule, and fingerprint must
  pass before one short SQLite transaction persists the model. A tiered model also needs at
  least one usable factor; absent estimates remain explicit rather than defaulting to zero.
- `analysis_ready` means at least one valid current-holding factor score exists.
  `rebalance_ready` additionally requires complete values for all factors, canonical routing,
  at least one governed completion sleeve, and all existing scenario gates.

### Provider and privacy boundary

- The remote provider is configured with backend-only `PORTFOLIO_FACTOR_PROVIDER_URL` and
  `PORTFOLIO_FACTOR_PROVIDER_TOKEN` environment values. The URL must be HTTPS except for an
  explicit loopback development endpoint and must not contain credentials, fragments, or a
  query string. The token is sent in an authorization header, never in a URL, browser bundle,
  response, or log, and is required for every non-loopback provider.
- The outbound request is portfolio-minimized. It may contain only each holding's normalized
  symbol, display name, current brokerage security type, and the requested as-of date, plus
  non-financial protocol metadata. It never contains quantities, weights, values, cost basis,
  account identity, returns, transactions, filenames, private paths, or completion-sleeve
  allocation amounts.
- The adapter enforces finite time and response-size limits, disables redirects, rejects
  malformed or non-JSON payloads, maps authorization, quota, transport, and schema problems to
  sanitized issue codes, and discards the raw response after validation. Its end-to-end
  wall-clock deadline is separate from HTTP connect/read inactivity limits, so a slow-drip
  response cannot keep a compilation active indefinitely.
- Missing both normalized-provider and Tiingo configuration is a visible blocked state, not
  an application error. When Tiingo is configured and no remote provider is selected, the
  in-process public-source compiler is the default.

### Production evidence boundary

- Tiingo EOD prices can support price-derived characteristics such as beta, momentum,
  residual volatility, liquidity proxies, and dividend evidence, subject to observation and
  benchmark gates. They do not by themselves supply complete point-in-time size, value,
  growth, quality, or leverage evidence.
- The implemented local compiler robustly normalizes comparable signals across the current
  portfolio and labels them portfolio-relative. Describing scores as market- or benchmark-
  centered still requires a governed external reference universe. Direct size, value, growth,
  quality, and leverage require point-in-time fundamentals.
- Fund profiles require a separately governed look-through source or an explicitly labeled
  returns-based proxy with sufficient history and coverage. Tiingo's fund descriptions and
  fees are not holdings evidence.
- Factor guardrail rebalancing needs governed completion-sleeve profiles in addition to
  current-holding analysis. Automation may become analysis-ready while remaining
  rebalance-unavailable.
- Tiingo terms for the intended deployment and redistribution of derived provider evidence
  require written review before public release. The local key and EOD adapter do not establish
  those rights.

## Milestones

- [x] Define persisted compilation lifecycle, stage, progress, issue, readiness, provider
  lineage, and snapshot-fingerprint contracts.
- [x] Add a configured backend-only remote-provider adapter with privacy-minimized requests,
  transport limits, sanitized failures, and a truthful no-provider/Tiingo-EOD-only preflight.
- [x] Validate generated evidence at the existing typed factor boundary, require canonical
  instrument kinds, attach only to the requesting snapshot, and preserve the prior model on
  every failed replacement.
- [x] Expose compilation creation, latest status, and compilation-detail HTTP boundaries and
  include latest status in the cache-only dashboard projection. Reviewed import/update paths
  invoke creation automatically under `automatic-analysis-preparation.md`.
- [x] Make generation the primary Factors action, show persistent staged progress and exact
  blockers, refresh parent dashboard state after every terminal result, and keep normalized CSV
  under an advanced-evidence disclosure.
- [x] Add backend and frontend regressions for no-provider blocking, governed-provider
  success, stale fingerprints, atomic replacement, canonical constraint routing, polling,
  prior-model preservation, manual-versus-automated replacement serialization, superseded-run
  projection, and advanced CSV access.
- [x] Continue the lifecycle with tiered direct, returns-based, unavailable, and provided
  evidence under `tiered-factor-evidence.md` without weakening action gates.
- [ ] Qualify and configure a production provider using entitled point-in-time fundamentals,
  a versioned external normalization universe, and governed fund coverage.
- [ ] Review Tiingo and any derived-data redistribution terms for the intended deployment.
- [ ] Add and validate governed completion-sleeve profiles before automation is described as
  rebalance-ready.

## Acceptance criteria

- Reviewed onboarding and updates automatically start the initial run. The Factors unavailable
  state follows that run, retaining one clear retry/refresh action when needed. Provider and
  privacy details remain in governed documentation rather than being repeated in the working
  surface; the manual normalized CSV is available but visually secondary.
- Starting a compilation returns HTTP 202 with one durable ID and a status that survives page reload. A
  client may poll the detail boundary until ready, blocked, or failed, including across paused
  quota windows, without starting a
  duplicate job on dashboard refresh.
- A concurrently running API process cannot recover a live unexpired lease, and a late worker
  cannot transition or attach evidence after its row has reached a terminal state.
- Status output identifies the current stage, progress counts, provider and formula lineage,
  readiness, and sanitized issues without exposing portfolio values, raw provider bodies,
  credentials, or filesystem paths.
- Missing all source configuration terminates as blocked. Tiingo configuration may attach a
  tiered partial model, but price characteristics never masquerade as complete fundamentals.
- A generated response is attached only when it is fresh, includes every positive holding and
  all ten factor keys, has usable evidence for at least one factor, passes typed lineage and
  long-only gates, and still matches the requesting snapshot fingerprint.
- A malformed response, timeout, authorization error, stale fingerprint,
  incomplete coverage, or SQLite error never replaces a previously valid model.
- A quota response pauses the same run, retains validated cache progress, and resumes only after
  the persisted retry time without replacing a previously valid model.
- Manual evidence cannot attach while a compilation is active. If manual evidence replaces a
  ready automated model afterward, the prior run remains durable but is explicitly marked as
  no longer current in both status APIs and the Factors ledger.
- A partial model can be analysis-ready while visibly rebalance-unavailable because of missing
  factor weight, canonical routing, or completion sleeves. The factor scenario remains blocked.
- Dashboard GET requests are cache-only and make no network calls. Provider work occurs only
  through the explicit compilation mutation.
- The raw provider response and raw advanced CSV are discarded. Only validated normalized
  compilation metadata and factor-model records persist.
- Every surface retains the unlicensed style-factor proxy label and the absence of factor
  covariance, security-specific risk, factor returns, and risk attribution.
- Synthetic provider fixtures are the only provider evidence committed to Git, and the full
  repository passes `make check`.

## Decision log

- 2026-07-14: Put acquisition and compilation in the service layer. Keep provider HTTP,
  SQLite, and FastAPI out of deterministic analytics, and reuse the existing typed factor
  model as the only route into exposure calculations.
- 2026-07-14: Make automation primary and preserve normalized CSV as an advanced reviewed-
  evidence boundary. The product should ask users for a deliberate action, not for a
  hand-authored matrix.
- 2026-07-14: Use an explicit mutation and persisted lifecycle instead of fetching on a
  dashboard GET. This makes provider work observable, retryable, cache-independent, and safe
  for page reloads.
- 2026-07-14: Bind compilation output to an exact holdings fingerprint and reject stale work.
  Symbol equality alone cannot prove that the analyzed portfolio is still the requested one.
- 2026-07-14: Require atomic evidence replacement and preserve the prior model on run-level
  failure. Later tiered compilation permits explicit partial analysis but not policy action.
- 2026-07-14: Serialize manual and automated model replacement in SQLite. Preserve completed
  run history while projecting whether each run still owns the current model.
- 2026-07-14: Add canonical instrument kind to generated profiles. Brokerage labels are source
  evidence, not a reliable constraint-routing taxonomy.
- 2026-07-14: Separate analysis readiness from rebalance readiness because completion sleeves
  are destinations, not prerequisites for understanding current holdings.
- 2026-07-14: Initially treated Tiingo as benchmark-only. `tiered-factor-evidence.md` later
  enabled deterministic EOD characteristics while retaining the fundamentals, external-
  universe, fund-look-through, and redistribution limitations.

## Progress log

- 2026-07-14: Audited the existing normalized factor contract, provider adapters, Fidelity
  security-type boundary, factor solver routing, and Factors unavailable state.
- 2026-07-14: Audited a private validation portfolio for compilation prerequisites. The audit
  confirmed that raw brokerage security types cannot safely stand in for canonical instrument
  kinds and that a production resolver must be part of compilation.
- 2026-07-14: Verified that the configured Tiingo EOD path can return price history but the
  current environment does not provide the complete fundamentals, normalization universe,
  fund coverage, completion sleeves, or redistribution review needed for a ten-factor model.
- 2026-07-14: Added the compilation lifecycle, governed-provider seam, snapshot fingerprint,
  canonical profile routing, atomic attachment, status APIs, and dashboard projection.
- 2026-07-14: Reworked Factors into a generation-first workflow with staged status, exact
  blockers, readiness separation, prior-model preservation, and an advanced CSV disclosure.
- 2026-07-14: Added synthetic provider, API, persistence, analysis, and frontend regressions.
- 2026-07-14: Closed the manual-versus-automated replacement race, added current-model
  supersession state, and withheld formula lineage until validated provider output exists.
- 2026-07-14: Superseded the EOD-only setup blocker with the tiered public-source compiler and
  kept this plan as the lifecycle and remote-provider source of truth.
- 2026-07-17: Extended the lifecycle under `factor-compilation-quota-resume.md`: public-source
  quota deferrals now pause and automatically resume the same compilation with per-holding
  cache/fetch checkpoints and an exact retry time.
- 2026-07-17: Simplified the Factors action to `Style analysis` with plain `Analyze` or `Update`
  language, removed the repeated privacy banner, and omitted the empty automated-run callout.
  Durable progress and evidence details remain visible when a user-triggered run exists.
- 2026-07-18: Reviewed onboarding and updates now create the initial compilation automatically;
  the application shell follows it globally while Factors retains detailed progress and an
  explicit retry/refresh control. See `automatic-analysis-preparation.md`.

## Validation commands

```bash
uv run pytest tests/test_factors.py tests/test_api.py tests/test_factor_automation.py
pnpm --dir apps/web test -- --run src/pages/FactorPage.test.tsx
uv run python scripts/check_docs.py
make check
make dev
```

Browser acceptance at desktop and narrow mobile widths:

1. Import a reviewed portfolio with no valid factor model and visit Factors.
2. Confirm the automatic run is visible, copy is concise, privacy details are not repeated in
   the working surface, and advanced CSV remains collapsed but keyboard-accessible.
3. Import without source configuration and confirm a durable blocked state plus setup warning.
4. Import with Tiingo configured. Confirm staged progress reaches ready, partial evidence
   shows exact missing weight without band state, and rebalancing remains independently gated.
5. Change the holdings snapshot during a delayed test compilation. Confirm stale output is
   rejected and the prior valid model, if any, remains visible.
6. Confirm the browser console is clean and the page has no horizontal document overflow.

## Remaining external inputs

- A reviewed hosted normalized-provider contract if the local compiler is not used
- Entitled point-in-time fundamentals with deterministic restatement and release-date rules
- A versioned external reference universe with documented normalization and missing-data rules
- Governed ETF and mutual-fund look-through evidence or a separately labeled and validated
  returns-based proxy methodology
- Governed completion-sleeve profiles before automated factor rebalancing is available
- Tiingo and any downstream provider licensing and redistribution approval for the intended
  hosted product
- Factor covariance and security-specific risk forecasts before factor-risk or specific-risk
  attribution is enabled
- An aligned sourced risk-free series for performance analytics; the French regression's RF
  input is scoped only to its factor-loading calculation
- Authentication, tenant isolation, encryption, retention, audit, and rate-limit controls
  before public multi-user deployment
