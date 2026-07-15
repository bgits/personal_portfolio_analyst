# V1 dashboard product specification

## Outcome

A user can either ask Codex to collect and validate Fidelity evidence or manually paste
a Fidelity BalanceHistory response and upload the other two reviewed evidence files, then reach a trustworthy, visually clear
portfolio overview with cash-flow-reviewed daily returns. A legacy positions/monthly-history
API remains available for snapshot-only integrations, but it is not the dashboard's primary
manual setup path.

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
| Historical risk and transitions | At least two non-cash holdings with 253 exact shared adjusted-close dates; otherwise proxy fallback |
| Deterministic current-snapshot shocks | Available proxy risk and at least one modeled non-cash holding |
| Performance estimate | Valid contiguous monthly history |
| Daily return history | Valid daily values, completed flow review, and no blocking issues |
| Strategy tear sheet | Complete reviewed daily return history |
| Paired benchmark report | Strategy tear sheet plus a completely aligned configured benchmark |
| Verified performance | Not implemented; requires provider return or exact valuation evidence |
| Tax-aware transition | Not implemented; requires lot-level cost basis |

### Risk interpretation and deterministic shocks

Risk compares each position's `modeled_capital_share`, renormalized within the modeled
universe, with its share of modeled portfolio variance. Positive-value portfolio share
remains separately visible so unsupported value and partial coverage are not hidden. The
view also exposes modeled annual volatility, effective risk contributors, largest modeled
contributor, modeled-value coverage, modeled diversification benefit, per-position
volatility priors, risk-share gaps, weighted average correlations, and typed observed-input,
assumed-input, limitation, and per-asset exclusion evidence. When data gates pass, it labels
`historical_shrinkage_v1` as medium-confidence historical adjusted-return evidence: up to
five calendar years of Tiingo `adjClose`, exact shared dates, simple daily returns,
Ledoit-Wolf shrinkage, and 252-return-period annualization. These are market-price returns,
not broker-verified account returns. If fewer than two assets pass, the complete
`proxy_covariance_v1` model remains a low-confidence fallback.

Risk also projects the exact selected-model correlation and annual decimal-return covariance
arrays that feed portfolio risk and the optimizers. The interface defaults to correlation and can
switch to covariance without recalculation. To keep portfolios of up to 250 positions
legible, the primary matrix includes at most the 20 largest modeled positions by modeled
capital share and discloses the total modeled-asset count and represented capital share.
`Show all` requests the complete ordered matrix on demand and opens a searchable,
two-dimensionally virtualized inspector. Omitted default-display positions remain in all
portfolio-risk, stress, and optimizer calculations; unsupported and historically ineligible
holdings never appear as invented zero-valued rows.
The matrix retains the selected model's provider, estimator, date window, observation count,
coverage, exclusions, or explicit low-confidence proxy fallback beside the values.

When exclusions identify missing or failed security history, Risk exposes one
portfolio-scoped `Fetch missing history` action beside the exclusion count. It resumes the
sequential cache fill, reuses successful entries, retries failures, reports aggregate
fetched/reused/failed/deferred counts, and reloads the dashboard projection. A normal browser
refresh never re-downloads successful assets; full re-fetch is an explicit operator-only
action.

The view also supports three fixed current-snapshot shocks: the largest modeled non-cash
holding at -30%, the largest up to three modeled non-cash holdings at -20%, and all modeled
non-cash holdings at -15%. Impacts use total positive portfolio value as the denominator.
Unsupported holdings remain unshocked and stay in that denominator. Shocks are attached
only when proxy risk is available and at least one modeled non-cash holding exists; otherwise
the scenario list is empty. These are instantaneous deterministic assumptions, not
forecasts, probabilities, VaR, worst-case bounds, advice, or trade instructions.

## Views

- Overview
- Risk
- Rebalance Lab
- Performance
- Data & Methodology

## Non-goals

- Brokerage login automation
- Trading or order generation
- Maximum-Sharpe optimization
- Licensed Barra claims
- Public multi-tenant hosting
- Tax advice or personalized investment advice

## Acceptance criteria

- Standard synthetic Fidelity exports import without manual mapping.
- Displayed market values reconcile to the normalized holdings sum.
- Data and model limitations are adjacent to affected results.
- Risk places modeled-universe capital share beside modeled risk share, keeps positive-value
  portfolio share separate, exposes the evidence behind each modeled position, and labels
  the model as low-confidence proxy evidence.
- Risk exposes aligned historical-or-proxy correlation and annual covariance matrices with
  exact numeric cells, defaults to correlation, reports default-display truncation,
  represented capital share, window, estimator, observation count, and exclusions, exposes
  a searchable full-universe inspector, and never labels type-level fallback assumptions as
  historical asset co-movement.
- Deterministic shocks reconcile to current normalized market values, keep unsupported
  positive-value holdings unshocked but in the denominator, and never use forecast,
  probability, VaR, or trade-instruction labels.
- The full strategy tear sheet appears only for complete reviewed daily returns. Sharpe-
  family metrics visibly disclose the fixed 4.00% annual effective risk-free assumption;
  paired metric rails and comparative charts appear only with completely aligned Tiingo
  proxy evidence; comparison windows are labeled as observations; target-return-, trade-,
  exposure-, Sortino-, Omega-, Kelly-, and risk-of-ruin-dependent outputs remain unavailable.
- Paired calendar rows contain only the shared report interval, mark partial years, and
  never fill a benchmark value from a future provider observation.
- Risk targets are long-only and sum to one within numerical tolerance.
- Performance never appears when history validation fails.
- The complete repository passes `make check`.
