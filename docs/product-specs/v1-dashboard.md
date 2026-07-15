# V1 dashboard product specification

## Outcome

A user can either ask Codex to collect and validate Fidelity evidence or manually paste
a Fidelity BalanceHistory response and upload the other two reviewed evidence files, then reach a trustworthy, visually clear
portfolio overview with cash-flow-reviewed daily returns. A legacy positions/monthly-history
API remains available for snapshot-only integrations, but it is not the dashboard's primary
manual setup path. A user-triggered compilation can acquire a versioned style-factor profile
for the portfolio already in the application; a normalized CSV remains an advanced reviewed-
evidence path. Either path can enable weighted factor exposure, and governed completion
sleeves can additionally enable constrained rebalance guardrails, without changing the
portfolio's return evidence status.

## Supported V1 accounts and holdings

- Personal brokerage, IRA, Roth IRA, and HSA exports
- Long-only stocks, ETFs, mutual funds, and cash
- One to 250 normalized positions

Options, shorts, bonds, CDs, annuities, private holdings, and multi-currency
positions may be displayed but are not promised full model coverage.

## Inputs

### Required positions CSV collection

The manual path accepts one or more current-snapshot CSVs for the same account boundary.
The parser recognizes common Fidelity labels for symbol, description, quantity,
price, current value, cost basis, security type, and price date. It tolerates a
preamble and currency formatting, validates every file independently, and explicitly
aggregates duplicate symbols across the collection. Rows that cannot be safely interpreted
become validation issues.

As a temporary V1 policy, a nine-character alphanumeric CUSIP-like row with no
parseable current value is excluded with a visible warning. Its value remains unknown
and is never inferred or treated as zero. Other symbol-like rows with missing current
value remain blocking errors.

### Legacy optional monthly history CSV

Required columns:

`period_end, beginning_value, ending_value, contributions, withdrawals`

Optional columns:

`fees, benchmark_return`

History produces Modified Dietz estimates. It does not claim exact TWR. This input remains
supported by the legacy `POST /api/portfolios/import` boundary but is not interchangeable
with the three files required for reviewed daily returns.

### Reviewed daily-return setup

Codex can use the repo-scoped Fidelity positions, BalanceHistory, and activity skills to
produce three private inputs. The Codex handoff accepts a current positions CSV and a
validated daily account-value CSV with:

`date, account_value`

The manual setup tab instead starts with a response-only JSON object copied from the
successful Fidelity `BalanceHistory` request in DevTools. The API accepts either the
top-level `balHistoryDetail.balances[]` shape or the nested GraphQL response shape, then
normalizes each `{date, value}` observation into the same daily account-value records.
The user then uploads one or more current positions CSVs and either raw Fidelity Activity &
Orders exports or privacy-minimized cash-flow candidate CSVs with:

`date, flow_amount, direction, status`

Optional `timing_weight` values must be between zero and one. Every
`needs_review` candidate blocks output, and the caller must explicitly confirm that
the complete activity period has been reviewed. No-flow dates use daily valuation
returns. Dated external flows use a daily Modified Dietz estimate unless valuations
immediately around the flow are available.

Raw Activity exports are normalized in memory using the same conservative rules as the
repository cash-flow skill. Explicit incoming and outgoing cash phrases with consistent
signs are accepted; transfers, journals, deliveries, adjustments, and ambiguous
distributions appear in a local preview and require an explicit external-deposit,
external-withdrawal, or non-external decision. The browser sends those decisions with the
unchanged raw files on final import so the API can recalculate and validate the complete
series atomically. Raw rows and review previews are not persisted.

The guarded `make codex-import` target sends three prepared CSV files to its localhost API
boundary. The dashboard's manual setup form sends the pasted BalanceHistory JSON plus the
positions, Activity/reviewed-flow CSV collections, and candidate resolutions. Both paths recalculate the series, reject any blocking
issue atomically, and persist normalized holdings, normalized daily account values, and the
validated derived daily series. The raw JSON and uploads are discarded. Manual setup
requires the same explicit complete-flow-review attestation as the Codex harness.

### Configured daily benchmark

The backend can use `TIINGO_API_KEY` to cache one configured Tiingo end-of-day benchmark,
defaulting to the `SPY` S&P 500 ETF proxy. It derives a dividend- and split-adjusted return
series from `adjClose`, aligns prices backward to the reviewed portfolio valuation dates,
never looks forward, and blocks the entire benchmark capability when an as-of observation
is more than four calendar days old. The benchmark is a comparison proxy; it does not alter
the portfolio's return methodology or evidence status.

Provider refresh happens at application startup, after a successful reviewed import, or
through the explicit refresh harness/API. Dashboard reads use only the normalized cache and
remain available when Tiingo is unavailable.

### Automated style-factor compilation

The Factors view leads with a Generate factor analysis action. The mutation creates a durable
compilation for the current normalized holdings snapshot, and the interface follows its
`queued`, `running`, `ready`, `blocked`, or `failed` state across `queued`,
`provider_preflight`, `provider_request`, `validation`, `persistence`, and `complete` stages.
Dashboard reads expose only persisted status and never start provider work. A compilation is
bound to a deterministic holdings fingerprint so a result cannot be attached after the
portfolio changes.

The no-body `POST /api/portfolios/{portfolio_id}/factor-compilations` returns HTTP 202 with
the persisted record. The portfolio-scoped latest-status boundary returns that record or
`null`, and the compilation-ID boundary supports polling. Only ready results reach the
`complete` stage; blocked and failed results retain the stage that could not finish. Active
records carry expiring leases. Startup, status reads, and new compilation requests close only expired work as
retryable `worker_lease_expired` failures, and conditional transitions prevent a late worker from
resurrecting a terminal record or attaching its evidence.

Only one factor-model replacement path may be active for a portfolio. A normalized CSV attach
returns HTTP 409 while an automated compilation is queued or running. After a ready run, a later
manual attachment is allowed, but the completed run projects `current_model: false` and is
shown as superseded rather than implying that its model is still attached. Formula lineage is
shown only after validated provider output; preflight blockers explicitly say it was not
acquired.

The backend may call one governed factor-provider endpoint configured through backend-only
`PORTFOLIO_FACTOR_PROVIDER_URL` and `PORTFOLIO_FACTOR_PROVIDER_TOKEN` values. The URL requires
HTTPS except for loopback development and cannot contain credentials, a fragment, or a query
string. A token is required outside loopback. Its outbound payload
contains only normalized symbol, display name, current brokerage security type, and requested
as-of date, plus non-financial protocol metadata. It never sends quantities, weights, values,
cost basis, account identity, returns, transactions, filenames, or private paths. Provider
credentials remain backend-only. Redirects are disabled, transport and response-size limits
are enforced, a separate end-to-end deadline stops slow-drip responses, and raw responses are
discarded after typed validation.

Generated profiles enter the same complete factor-evidence contract as an advanced CSV and
add a canonical instrument kind for constraint routing. The service validates the full model
and recomputes the holdings fingerprint before one atomic replacement. Timeouts, provider
errors, malformed payloads, missing holdings, stale evidence, invalid classifications, or a
changed snapshot leave the previous valid model unchanged.

The current Tiingo adapter is an EOD benchmark source, not a complete factor compiler. An
environment with only `TIINGO_API_KEY` is therefore visibly blocked: price history alone does
not provide complete point-in-time fundamentals for all ten characteristics, a versioned
external normalization universe, governed fund look-through or an explicitly qualified
returns-based proxy, completion-sleeve profiles, or redistribution approval. No partial
scores are persisted or shown.

Compilation reports analysis readiness and rebalance readiness separately. Complete fresh
profiles for every positive-value current holding can enable weighted analysis; a factor
guardrail transition also requires at least one governed completion sleeve. Neither state
implies factor covariance, specific risk, factor returns, or factor-risk attribution.

### Versioned style-factor profile

As an advanced evidence path, the Factors view accepts one normalized CSV prepared by Codex,
an analyst, or a governed provider. Each current-security row uses
`profile_kind=holding`; optional scenario destinations use
`profile_kind=completion_sleeve`. Required columns are:

`symbol, name, profile_kind, sector, theme, country, beta, size, momentum,`
`residual_volatility, liquidity, value, growth, quality, leverage, dividend_yield`

An optional `instrument_kind` column may supply `equity`, `fund`, `cash`, `fixed_income`,
`derivative`, or `unknown`; generated provider profiles require a non-unknown canonical kind
for every current holding. The advanced disclosure links a visibly synthetic CSV template
with the exact import schema.

The attachment also requires a model ID, source label, exposure date, centering benchmark,
and score convention. Model IDs use `style_factor_proxy_vN`; source and score-convention text
cannot label the proxy licensed, official, historical, MSCI, or Barra output. Symbols must be
unique, text classifications must be present, and factor values must be finite between -5 and
+5. V1 accepts up to 250 holding rows and 25 completion sleeves. Completion sleeves use
`Diversified core` for both sector and theme so a concentrated candidate cannot evade caps.

Weighted scores are enabled only when the evidence date is no more than 31 calendar days from
the holdings snapshot and matching holding profiles cover 100% of positive portfolio value.
Missing holdings reject the normalized replacement and block all weighted scores. Any
negative-value position blocks this long-only capability. Sector, theme, and country summaries
are case-normalized security-level classifications, not fund look-through. Factor-risk and
specific-risk attribution remain unavailable because this contract contains neither a factor
covariance matrix nor security-specific risk forecasts.

The raw CSV is parsed in memory and discarded. After portfolio-specific coverage and freshness
validation, the API atomically replaces normalized model lineage and normalized profiles so
subsequent dashboard reads and factor scenarios remain deterministic. A factor scenario
additionally requires at least one covered completion sleeve. It minimizes one-way turnover
subject to editable long-only direct-security, fund/sleeve, direct-sector, direct-theme,
diversified-core, turnover, and factor-band constraints. It emits no target portfolio when the
solver fails or post-solve validation finds a violation.

### Benchmark-comparison tear sheet

When the configured benchmark passes the complete alignment gate, Performance becomes a
paired comparison report rather than a strategy-only report with isolated relative metrics.
The desktop surface uses a wide chart rail and a compact evidence rail. The evidence rail
starts with a `Metric | Benchmark | Strategy` table and includes paired calendar-year rows,
benchmark coverage, worst strategy drawdowns, and explicit unavailable-input reasons.

The supported comparison charts are cumulative wealth, true log wealth, ex-post
volatility-matched growth, paired calendar-year returns, a shared-bin complete-month
distribution, cumulative arithmetic daily active return, 126- and 252-observation rolling
beta, and 126-observation rolling volatility and rolling Sharpe. Strategy drawdown periods,
the underwater plot, and horizon quantiles remain strategy-only. The monthly active-return
heatmap uses the geometric wealth ratio between the aligned strategy and benchmark. Labels
use observation counts rather than calendar-month names because V1 does not have a governed
exchange-session calendar.

The comparison is atomic: no paired table or chart appears unless the same aligned return
pair supports it. Benchmark evidence never upgrades the portfolio series from its reviewed
daily-valuation or date-level Modified Dietz status. Sharpe-family outputs retain the fixed
4.00% annual effective risk-free assumption. Target-return-, trade-, exposure-, Sortino-,
Omega-, Kelly-, and risk-of-ruin-dependent outputs remain unavailable under their existing
gates.

## Capability gates

| Capability | Required evidence |
|---|---|
| Allocation and concentration | Valid positions and positive total value |
| Proxy risk and transitions | Supported positive-value holdings |
| Automated factor compilation | Explicit user mutation, an exact holdings fingerprint, a configured governed provider, complete canonical profiles, and atomic validation |
| Weighted style-factor exposure | Versioned generated or advanced profiles covering 100% of positive value and dated within 31 calendar days of the holdings snapshot |
| Factor guardrail transition | Analysis-ready weighted factor exposure, at least one governed completion sleeve, valid policy constraints, and a post-validated feasible solve |
| Factor-risk attribution | Not implemented; requires factor covariance and security-specific risk forecasts |
| Performance estimate | Valid contiguous monthly history |
| Daily return history | Valid daily values, completed flow review, and no blocking issues |
| Strategy tear sheet | Complete reviewed daily return history |
| Paired benchmark report | Strategy tear sheet plus a completely aligned configured benchmark |
| Verified performance | Not implemented; requires provider return or exact valuation evidence |
| Tax-aware transition | Not implemented; requires lot-level cost basis |

## Views

- Overview
- Risk
- Factors
- Rebalance Lab
- Performance
- Data & Methodology

## Non-goals

- Brokerage login automation
- Trading or order generation
- Maximum-Sharpe optimization
- Licensed Barra claims
- Factor-risk attribution without factor covariance and security-specific risk
- Public multi-tenant hosting
- Tax advice or personalized investment advice

## Acceptance criteria

- Standard synthetic Fidelity exports import without manual mapping.
- Displayed market values reconcile to the normalized holdings sum.
- Data and model limitations are adjacent to affected results.
- The full strategy tear sheet appears only for complete reviewed daily returns. Sharpe-
  family metrics visibly disclose the fixed 4.00% annual effective risk-free assumption;
  paired metric rails and comparative charts appear only with completely aligned Tiingo
  proxy evidence; comparison windows are labeled as observations; target-return-, trade-,
  exposure-, Sortino-, Omega-, Kelly-, and risk-of-ruin-dependent Performance outputs remain
  unavailable.
- Paired calendar rows contain only the shared report interval, mark partial years, and
  never fill a benchmark value from a future provider observation.
- Risk targets are long-only and sum to one within numerical tolerance.
- Automated compilation is durable, user-triggered, and snapshot-bound; provider, entitlement,
  payload, coverage, and fingerprint failures preserve the prior valid model and emit no
  partial scores. Dashboard reads never call the provider.
- Weighted factor scores appear only with fresh, complete positive-value coverage and remain
  labeled as unlicensed style-factor proxy exposures rather than historical returns, expected
  returns, official z-scores, or factor-risk shares.
- The Factors interface distinguishes analysis-ready from rebalance-ready and keeps the
  normalized CSV available as a secondary advanced path.
- Factor guardrail targets are long-only, sum to one, satisfy every submitted cap, core
  minimum, turnover limit, and factor band, and disappear entirely when the solver fails.
- Performance never appears when history validation fails.
- The complete repository passes `make check`.
