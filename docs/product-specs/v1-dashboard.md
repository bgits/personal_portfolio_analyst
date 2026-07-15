# V1 dashboard product specification

## Outcome

A user can either ask Codex to collect and validate Fidelity evidence or manually paste
a Fidelity BalanceHistory response and upload the other two reviewed evidence files, then reach a trustworthy, visually clear
portfolio overview with cash-flow-reviewed daily returns. A legacy positions/monthly-history
API remains available for snapshot-only integrations, but it is not the dashboard's primary
manual setup path.

The product's broader decision goal is to help a self-directed investor determine whether
active stock picking has outperformed a comparable passive benchmark on a risk-adjusted
basis by enough to justify the additional time, effort, concentration, and downside risk.
When comparable benchmark evidence is available, direct active return and risk-adjusted
comparisons lead the performance hierarchy; absolute returns and deeper diagnostics support
that decision rather than obscuring it.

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

When the configured benchmark passes the complete alignment gate, Dashboard opens with the
active-versus-passive decision summary rather than a strategy-only snapshot. Paired
strategy/benchmark return panels, the governed key-statistics list, the primary cumulative-
return chart, a qualified active-case readout, and read-only benchmark/evidence context lead
the default route. The existing current-portfolio snapshot follows in a visibly separate
section and never supplies or explains the historical return evidence. The paired return
panels show CAGR when both values are available and otherwise fall back to cumulative return;
they never manufacture a benchmark ending balance from account values and external flows.

Strategy Tear Sheet is the detailed paired report. A compact masthead and section index lead
into the full chart stack, with the standard linear cumulative-performance chart restored as
the first Growth view. A complete, always-visible `Metric | Benchmark | Strategy` catalog sits
beside the charts and contains the governed key statistics, supporting diagnostics, and
explicit unavailable-input reasons in stable decision-first order. The catalog appears once;
Methodology explains the contracts and gates without repeating it. Paired calendar-year rows,
benchmark coverage, and worst strategy drawdowns remain in the deeper report.

The supported comparison charts are cumulative wealth, true log wealth, ex-post
volatility-matched growth, paired calendar-year returns, a shared-bin complete-month
distribution, cumulative arithmetic daily active return, 126- and 252-observation rolling
beta, and 126-observation rolling volatility and rolling Sharpe. Strategy drawdown periods,
the underwater plot, and horizon quantiles remain strategy-only. The monthly active-return
heatmap uses the geometric wealth ratio between the aligned strategy and benchmark. Labels
use observation counts rather than calendar-month names because V1 does not have a governed
exchange-session calendar.

The comparison is atomic: `comparison_available` governs paired values and comparative
claims inside the Dashboard decision summary, the paired metric catalog, and comparative
charts. When the gate fails, Dashboard may still render the decision surface as an explicit
unavailable state, but no partial comparison appears unless the same aligned return pair
supports it. Benchmark evidence never upgrades the portfolio series from its reviewed daily-
valuation or date-level Modified Dietz status. Sharpe-family outputs retain the fixed 4.00%
annual effective risk-free assumption. Target-return-, trade-, exposure-, Sortino-, Omega-,
Kelly-, and risk-of-ruin-dependent outputs remain unavailable under their existing gates.

Key statistics use an explicit decision order rather than alphabetical order or accidental
API construction order: return edge versus benchmark (`active_return`, full-period
geometric), annualized alpha, Sharpe, maximum drawdown, annualized volatility, information
ratio, and beta. CAGR or cumulative return is already prominent in the paired return panels;
Calmar and the remaining relationship, rolling, tail, period-behavior, assumption, and
unsupported metrics follow as supporting diagnostics. The order remains stable when a
leading metric is unavailable so a missing benchmark or insufficient history stays visible
as a blocker to the primary decision. Genuine absolute return and risk measures may show
paired benchmark and strategy values. Alpha, beta, information ratio, active return, and
other relative measures are single strategy-versus-benchmark outputs; their merged comparison
context identifies the configured proxy as the reference and never implies an independent
benchmark-side relative metric.

The Strategy Tear Sheet catalog includes a presentation-only metric-view builder. A bounded
fuzzy search matches metric names, keys, groups, and definitions; choosing a result pins it as
a removable, reorderable chip. One or more pins reduce the table to those metrics; their chip
order is the selected table order, while values, evidence statuses, and benchmark semantics
remain unchanged. Each chip exposes a pointer/touch grip and equivalent keyboard movement.
Every row in a pinned view exposes the same movement controls; row dragging provides a lifted
card that follows the pointer, leaves a stable source placeholder, animates displaced rows, and
shows a visible before/after insertion boundary. Dropping updates chip order immediately. The
grip remains inside the table boundary at wide and narrow widths. Drag completion does not
depend on the reordered source handle retaining pointer capture: global release, cancellation,
Escape, window blur, and document visibility loss all clear the floating state. Query text discovers metrics
but does not itself redefine the table. Removing the final pin or choosing `Clear all` restores
the complete catalog in governed decision order. The selected view is local to the mounted
report and is not a named, persisted, or API-backed configuration. Search and row-order controls
do not print, while the selected table view prints in user-authored order. This refinement is tracked in
`docs/exec-plans/active/performance-metric-view-filters.md`.

The application supplies qualified evidence for judging whether active management earned
its keep; it does not quantify the user's time, taxes, concentration, or effort, claim that
the configured ETF proxy is the uniquely correct passive alternative, infer a monthly win
rate, or present returns as net of fees. Report-period text is a static coverage label rather
than a date-range control. The current Dashboard and tear-sheet page-role refinement is
tracked in `docs/exec-plans/active/dashboard-decision-first-metrics-workspace.md`.

The active-case readout is favorable only when full-period geometric active return is
positive, strategy Sharpe is higher, paired drawdown or volatility evidence is available,
and neither available maximum drawdown nor annualized volatility is worse. A positive edge
with lower, equal, unavailable, or contradicted risk-adjusted evidence is labeled mixed and
uses a neutral treatment. A negative edge does not favor the active case. This is a summary
of observed performance evidence, not a measurement of effort or personalized advice.

## Capability gates

| Capability | Required evidence |
|---|---|
| Allocation and concentration | Valid positions and positive total value |
| Proxy risk and transitions | Supported positive-value holdings |
| Performance estimate | Valid contiguous monthly history |
| Daily return history | Valid daily values, completed flow review, and no blocking issues |
| Strategy tear sheet | Complete reviewed daily return history |
| Paired benchmark report | Strategy tear sheet plus a completely aligned configured benchmark |
| Verified performance | Not implemented; requires provider return or exact valuation evidence |
| Tax-aware transition | Not implemented; requires lot-level cost basis |

## Views

- Dashboard
- Risk
- Rebalance Lab
- Strategy Tear Sheet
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
- The full strategy tear sheet appears only for complete reviewed daily returns. Sharpe-
  family metrics visibly disclose the fixed 4.00% annual effective risk-free assumption;
  paired metric rails and comparative charts appear only with completely aligned Tiingo
  proxy evidence; comparison windows are labeled as observations; target-return-, trade-,
  exposure-, Sortino-, Omega-, Kelly-, and risk-of-ruin-dependent outputs remain unavailable.
- Dashboard opens with the active-versus-passive goal and question, then presents paired
  CAGR-or-cumulative return panels, the seven governed key statistics, the primary cumulative
  chart, a qualified evidence readout, and read-only benchmark context. The current-portfolio
  snapshot follows under a visibly separate heading and is never used to infer performance.
- Strategy Tear Sheet uses a compact masthead and section index, restores the linear
  cumulative-performance chart as the first Growth view, and keeps one complete, always-visible
  `Metric | Benchmark | Strategy` catalog beside its charts. Key statistics and supporting
  diagnostics retain decision-first order and unavailable states without duplication in
  Methodology.
- Absolute paired metrics use only supported aligned-pair values. Relative metrics are
  strategy-versus-benchmark outputs and never imply a benchmark-side alpha, beta, information
  ratio, active return, or similar value.
- Full-period geometric `active_return` is never labeled annualized. The application does not
  add an unsupported date filter, passive dollar counterfactual, win rate, net-of-fees claim,
  or unconditional verdict about whether the user's effort was worthwhile.
- The prominent Strategy Tear Sheet methodology callout is replaced by compact masthead
  evidence; Modified Dietz status, benchmark proxy lineage, fixed risk-free assumptions, and
  affected chart/methodology disclosures remain visible on screen and in print.
- Paired calendar rows contain only the shared report interval, mark partial years, and
  never fill a benchmark value from a future provider observation.
- Risk targets are long-only and sum to one within numerical tolerance.
- Historical performance never appears when history validation fails.
- The complete repository passes `make check`.
