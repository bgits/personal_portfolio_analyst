# Daily strategy tear sheet

Status: Implemented
Started: 2026-07-14
Completed: 2026-07-14

## Outcome

Turn a complete, cash-flow-reviewed daily return series into a comprehensive strategy
tear sheet inside the Performance view. The report should make growth, drawdowns,
calendar behavior, return distributions, rolling diagnostics, period statistics, and
input limitations understandable without weakening the repository's financial-data
gates.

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

## Dashboard brief

- **Audience:** the portfolio owner reviewing a private account's realized return path.
- **Primary decision:** understand how return accumulated, how severe and persistent losses
  were, and whether the observed path was consistent across periods.
- **Surface:** Performance. Overview remains a current-snapshot surface so historical
  performance cannot be mistaken for a holdings-derived estimate.
- **Refresh:** recompute from the normalized daily points on each dashboard request.
- **Global filters:** none in V1; the report covers the full validated account history.

## Visual thesis

A quiet institutional tear sheet on warm paper: one teal performance line, ink-led metric
tables, restrained clay loss shading, exact signed values, and generous dividers instead
of a dense poster or card mosaic.

## Content plan

1. Evidence status, coverage, and headline return/risk metrics
2. Cumulative growth and current path statistics
3. Underwater history and worst drawdown episodes
4. Rolling return and volatility diagnostics
5. Monthly heatmap and annual return comparison
6. Monthly distribution and non-overlapping horizon quantiles
7. Trailing returns, extremes, complete metric catalog, and unavailable-input reasons
8. Methodology and period-statistics disclaimer

## Interaction thesis

- Preserve the existing short fade-and-rise page entrance.
- Synchronize date hover across cumulative-return and underwater charts.
- Add a slim, horizontally scrollable section index for navigating the long report.
- Keep chart hover, table focus, and section-link transitions fast and restrained; remove
  them under the existing reduced-motion preference.

## Chart map

| Section | Question | Form | Data | Palette and distinction |
|---|---|---|---|---|
| Growth | How did one unit of capital compound? | Single-series line | Daily cumulative return | Teal line; exact date/value tooltip |
| Drawdown | How far was the portfolio below its prior peak? | Underwater area | Daily drawdown | Clay open fill, dark zero line, signed axis |
| Rolling return | What did the latest 252 return observations contribute? | Single-series line | Overlapping 252-observation rolling windows | Teal line, neutral zero line |
| Rolling volatility | How variable was the recent path? | Single-series line | 63-return sample volatility annualized by `sqrt(252)` | Teal line, direct percent axis |
| Calendar | How consistent were calendar-year returns? | Signed bars | Compounded calendar-year returns | Teal positive, clay negative, explicit signs |
| Monthly pattern | Where were strong and weak months concentrated? | Semantic heatmap table | Compounded monthly returns | Tone plus signed text; partial periods marked |
| Distribution | What shape did monthly returns take? | Histogram | Backend-defined monthly bins | Single teal root, zero reference |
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
- Sharpe, Probabilistic Sharpe, and latest rolling Sharpe use the disclosed fixed 4.00%
  annual effective risk-free assumption. Sortino, Omega, rolling Sortino, benchmark
  overlays, alpha, beta, correlation, information ratio, and time in market show an
  explicit unavailable reason.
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

## Progress log

- 2026-07-14: Reviewed the product, architecture, design, security, reliability, daily ETL,
  current Performance implementation, and the current QuantStats full-report assembly.
- 2026-07-14: Selected a strategy-only, summary-to-detail report that preserves evidence
  labels and removes redundant or unsafe QuantStats panels.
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
