# Daily strategy tear sheet

Status: Implemented; paired comparison follow-up implemented
Started: 2026-07-14
Completed: 2026-07-14

## Outcome

Turn a complete, cash-flow-reviewed daily return series into a comprehensive strategy
tear sheet inside the Performance view. The report should make growth, drawdowns,
calendar behavior, return distributions, rolling diagnostics, period statistics, and
input limitations understandable without weakening the repository's financial-data
gates. When the configured daily benchmark is completely aligned, the initial
strategy-only layout is superseded by paired benchmark chart and evidence rails under
`quantstats-comparison-parity.md`.

## Non-goals

- Inferring performance from current holdings, cost basis, or balance growth
- Calling date-only Modified Dietz intervals exact time-weighted returns
- Substituting a zero risk-free rate for an aligned daily risk-free series
- Reusing the legacy monthly benchmark as a daily benchmark
- Presenting return-period wins, streaks, or payoff statistics as trade statistics
- Inferring time in market or portfolio exposure from account-value observations
- Adding Monte Carlo forecasts, Kelly sizing, risk-of-ruin advice, or trade execution
- Copying QuantStats source, templates, branding, or implementation quirks

## Evidence and constraints

- The authoritative performance input is the persisted `DailyReturnSeries`, produced only
  after daily account values and complete external-flow review pass validation.
- Daily points already contain cash-flow-adjusted returns, cumulative returns, account
  values, and per-date evidence labels. The tear sheet is a deterministic projection of
  those points and requires no database schema change.
- This plan initially shipped without aligned daily benchmark or risk-free return series.
  The later `tiingo-benchmarks.md` plan supplies a configured benchmark proxy. Sharpe-family,
  alpha, and Treynor metrics continue to use a prominently disclosed fixed 4.00% annual
  effective risk-free assumption until a sourced series replaces it.
- The optional monthly-history benchmark belongs only to the legacy monthly estimate and
  cannot be mixed into the reviewed daily series.
- Only deterministic synthetic return history may be committed for the illustrative demo.
  Customer balances, flows, and returns remain outside Git.
- The implementation is inspired by the analytical breadth of QuantStats' full report,
  but uses independently implemented formulas, typed outputs, and the application's own
  interface system.
- Comparative outputs use the backend's already validated aligned strategy/benchmark pair.
  They never copy QuantStats' forward-looking date fill, active-chart preparation quirk,
  duration-ranked “worst” drawdown label, or symmetric-log cumulative-return axis.

## Dashboard brief

- **Audience:** the portfolio owner reviewing a private account's realized return path.
- **Primary decision:** understand how return accumulated, how severe and persistent losses
  were, and whether the observed path was consistent across periods.
- **Surface:** Performance. Overview remains a current-snapshot surface so historical
  performance cannot be mistaken for a holdings-derived estimate.
- **Refresh:** recompute from the normalized daily points on each dashboard request.
- **Global filters:** none in V1; the report covers the full validated account history.

## Visual thesis

A quiet institutional tear sheet on warm paper: teal strategy marks, muted-gold benchmark
marks, ink-led paired metric tables, restrained clay loss shading, exact signed values, and
generous dividers instead of a dense poster or card mosaic.

Superseded for visual density and hierarchy on 2026-07-14 by
`consumer-investor-reskin.md`. The analytical contracts, evidence gates, and explicit
strategy/benchmark distinctions in this plan remain authoritative.

## Content plan

1. Evidence status, shared coverage, proxy lineage, and fixed risk-free assumption
2. Standard, true-log, and ex-post volatility-matched comparative growth
3. Paired calendar years, monthly distributions, and cumulative arithmetic active return
4. Observation-labeled rolling beta, volatility, and Sharpe comparisons
5. Strategy drawdown periods, underwater history, active monthly heatmap, and quantiles
6. Paired metric and EOY evidence rail, worst drawdowns, and unavailable-input reasons
7. Methodology and period-statistics disclaimer

## Interaction thesis

- Preserve the existing short fade-and-rise page entrance.
- Synchronize date hover across cumulative-return and underwater charts.
- Add a slim, horizontally scrollable section index for navigating the long report.
- Keep chart hover, table focus, and section-link transitions fast and restrained; remove
  them under the existing reduced-motion preference.

## Chart map

| Section | Question | Form | Data | Palette and distinction |
|---|---|---|---|---|
| Growth | How did one unit of capital compound? | Two-series line when comparison is valid | Daily strategy and benchmark wealth | Teal strategy, gold benchmark, exact date/value tooltip |
| Log growth | How did proportional growth evolve across scale? | Two-series true-log wealth line | Positive daily wealth indexes | Same visible series keys as standard growth |
| Volatility matched | How does strategy growth compare at benchmark volatility? | Ex-post matched two-series line | Strategy returns scaled by the sample-volatility ratio; benchmark unchanged | Teal matched strategy, gold benchmark, explicit normalization label |
| Drawdown | How far was the portfolio below its prior peak? | Underwater area | Daily drawdown | Clay open fill, dark zero line, signed axis |
| Active return | Where did relative performance accumulate? | Single cumulative arithmetic line | Aligned daily `strategy - benchmark` | Teal line and neutral zero reference |
| Rolling beta | How did benchmark sensitivity change? | 126- and 252-observation lines | Aligned daily return pair | Solid/dashed teal plus beta-one reference |
| Rolling volatility | How variable was each recent path? | Paired 126-observation lines | Annualized strategy and benchmark sample volatility | Teal strategy, gold benchmark, direct percent axis |
| Rolling Sharpe | How did recent risk-adjusted return compare? | Paired 126-observation lines | Fixed-4% excess return and sample volatility | Teal strategy, gold benchmark, zero reference |
| Calendar | How consistent were shared calendar-year returns? | Grouped signed bars and paired table | Compounded shared-interval returns | Direct labels, exact signs, partial-period markers |
| Monthly pattern | Where did relative monthly performance occur? | Semantic heatmap table | Geometric strategy/benchmark monthly wealth ratio | Tone plus signed text; partial periods marked |
| Distribution | How did complete-month shapes compare? | Shared-bin grouped histogram | Independently compounded complete months | Strategy keyline, open benchmark fill, zero reference |
| Horizon spread | How did return distributions change by observation horizon? | Quantile range rows | Independent daily, weekly, monthly, quarterly, yearly groups | Neutral whisker, teal interquartile band, numeric labels |

## Milestones

- [x] Add typed tear-sheet metric, diagnostic, calendar, drawdown, distribution, and gate
  projections.
- [x] Implement pure deterministic calculations from a validated `DailyReturnSeries`.
- [x] Recompute the tear sheet at the dashboard boundary without changing persistence.
- [x] Add deterministic, visibly illustrative daily history to the synthetic demo.
- [x] Replace the daily branch of Performance with a responsive, print-ready tear sheet.
- [x] Preserve the reduced monthly-estimate and unavailable setup branches.
- [x] Add analytics, API, formatting, component, and availability-gate tests.
- [x] Run the complete repository harness and browser-validate desktop, mobile, and print.
- [x] Complete the superseding paired benchmark implementation and its regression,
  responsive, print, and browser validation under `quantstats-comparison-parity.md`.

## Acceptance criteria

- The tear sheet appears only when a complete reviewed daily series is available.
- Every derived result retains the daily series methodology and evidence status.
- Cumulative return, eligible CAGR, annualized volatility, drawdown path, drawdown episodes,
  calendar returns, trailing returns, rolling diagnostics, period extremes, distribution,
  and period-behavior metrics reconcile to the same daily-return input.
- Daily annualized volatility is unavailable until 20 return observations exist in both
  the source daily-series summary and the tear sheet.
- CAGR is available only after 365 elapsed calendar days and uses actual elapsed years as
  `(end_date - start_date).days / 365.2425`. MTD, QTD, and YTD use their calendar boundary;
  3M, 6M, 1Y, and 3Y use exact calendar offsets, require coverage at or before the cutoff,
  and compound observations after the cutoff through the final date.
- Sharpe, Probabilistic Sharpe, latest rolling Sharpe, comparative rolling Sharpe, alpha,
  and Treynor use the disclosed fixed 4.00% annual effective risk-free assumption.
- A completely aligned benchmark enables only like-for-like paired metrics, paired
  shared-interval EOY rows, standard and true-log growth, ex-post volatility matching,
  shared-bin monthly distributions, arithmetic daily active return, rolling beta, rolling
  volatility, rolling Sharpe, and geometric monthly active return. A rejected alignment
  enables none of them.
- Rolling beta uses 126 and 252 observations; comparative rolling volatility and Sharpe use
  126. Labels do not call these windows calendar months or years.
- Sortino, Omega, rolling Sortino, time in market, Kelly, risk of ruin, and other target-,
  trade-, or exposure-dependent outputs show an explicit unavailable reason.
- First/last partial calendar periods and ongoing drawdowns are visibly labeled.
- First and final calendar periods are conservatively excluded from complete-period
  statistics because V1 has no trading-calendar completeness contract.
- Weekly, monthly, quarterly, and yearly distribution points contain exactly one independently
  compounded observation per calendar period, are never forward-filled onto a daily index,
  expose their observation counts, and show an insufficient-history state when fewer than
  two comparable observations exist.
- Positive-day, positive-month, streak, payoff, and profit-factor statistics are labeled as
  return-period observations, never trades.
- Zero-return observations are excluded from positive-period denominators and reset streaks.
  Payoff and profit-factor metrics remain unavailable when either gains or losses are absent.
- A drawdown starts at the prior peak, uses the earliest trough when depths tie, recovers on
  the first later observation at or above that peak, and counts inclusive calendar days.
  Ongoing episodes have `recovered = null` and are never labeled recovered.
- Any series containing a Modified Dietz interval shows that methodology beside headline
  performance, in affected-chart disclosure, and in print; it is never labeled verified TWR.
- The synthetic demo is visibly illustrative and contains no customer-derived values.
- The page has no document-level horizontal overflow at 390 px and remains legible at
  desktop and tablet widths.
- Print output preserves headings, charts, tables, methodology, and unavailable states.
- `make check` passes.

## Decision log

- 2026-07-14: Place the full tear sheet in Performance. Keep Overview focused on current
  capital structure, concentration, and modeled risk.
- 2026-07-14: Implement conventional analytics independently rather than adding QuantStats
  as a runtime dependency or adapting its HTML template.
- 2026-07-14: Derive the report on demand from persisted daily points; do not duplicate
  derived metrics in SQLite.
- 2026-07-14: Use 252 observations for risk annualization, explicit calendar coverage gates
  for trailing periods, independent non-overlapping observations for return quantiles, and
  calendar-day durations for drawdown episodes.
- 2026-07-14: Keep threshold-, benchmark-, trade-, and exposure-dependent outputs
  unavailable until their typed evidence contracts exist. The later Tiingo plan adds the
  benchmark contract without changing the other gates.
- 2026-07-14: Treat excess-return inputs and minimum-acceptable-return inputs as distinct
  future contracts. An aligned risk-free series would replace the temporary Sharpe-family
  assumption; Sortino- and Omega-family calculations additionally require an explicit
  target/threshold policy with units and annual-to-daily conversion rules.
- 2026-07-14: Until an aligned risk-free series exists, enable the Sharpe family with an
  explicit fixed 4.00% annual effective assumption, converted geometrically to 252 daily
  periods. Keep this separate from the missing target-return contract used by Sortino and
  Omega.
- 2026-07-14: Supersede the initial strategy-only visual decision when complete benchmark
  evidence exists. Use paired report rails and supportable comparative charts while keeping
  the original portfolio methodology, no-lookahead alignment, observation-window labels,
  and target/trade/exposure gates unchanged.

## Progress log

- 2026-07-14: Reviewed the product, architecture, design, security, reliability, daily ETL,
  current Performance implementation, and the current QuantStats full-report assembly.
- 2026-07-14: The initial delivery selected a strategy-only, summary-to-detail report that
  preserved evidence labels and removed redundant or unsafe QuantStats panels.
- 2026-07-14: Implemented the typed analytical projection, deterministic synthetic demo,
  Performance report, responsive and print states, explicit missing-input catalog, and safe
  monthly/unavailable fallbacks.
- 2026-07-14: Added edge-case validation for calendar cutoffs, short-history distributions,
  recomputed cumulative paths, drawdown conventions, tail ratios, rejected daily series,
  and multi-input metric gates.
- 2026-07-14: `make check` passed; desktop, 390 px mobile, print media, monthly-estimate,
  and unavailable-evidence states were verified in Chromium with no console warnings or
  document-level horizontal overflow.
- 2026-07-14: Replaced the Sharpe-family missing-input state with a visible fixed 4.00%
  annual effective risk-free assumption; added conventional, probabilistic, and latest
  252-observation Sharpe calculations while retaining the separate target-return gate.
- 2026-07-14: The follow-up `tiingo-benchmarks.md` plan added a configured adjusted-close
  proxy, aligned relative metrics, and benchmark lineage while preserving this plan's
  portfolio-evidence and fixed-risk-free boundaries.
- 2026-07-14: `quantstats-comparison-parity.md` superseded the strategy-only layout decision
  for benchmark-capable reports. The paired projection and report rails passed the complete
  harness plus synthetic desktop, 390 px mobile, and print-media browser validation.

## Validation commands

```bash
uv run pytest tests/test_tear_sheet.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run
make check
make dev
```

## Remaining external inputs

- An aligned daily risk-free return series to replace the fixed 4.00% annual assumption
- A typed minimum-acceptable-return or threshold contract, including units and conversion
  policy, before Sortino- and Omega-family metrics can be enabled
- Provider-calculated returns or sufficient intraday valuation evidence before any
  Modified Dietz interval can be upgraded to verified TWR
