# Dashboard decision-first summary and tear-sheet metrics workspace

Status: Completed
Started: 2026-07-14
Completed: 2026-07-14
Archived: 2026-07-19

## Outcome

Make the active-versus-passive decision summary the first working surface on Dashboard,
then place the current-portfolio snapshot in a visibly separate section below it. Keep the
Strategy Tear Sheet as the detailed historical-analysis workspace: a compact masthead and
section index lead into charts, with a complete, always-visible
`Metric | Benchmark | Strategy` comparison catalog beside the analytical chart stack. Restore
the standard linear cumulative-performance chart as the first Growth chart so the tear sheet
provides one broad side-by-side view of return paths, risk, and supporting metrics.

## Non-goals

- Inferring historical performance from current holdings, cost basis, or the snapshot section
- Changing return calculations, benchmark alignment, metric definitions, or API projections
- Rendering a partial benchmark comparison when the atomic comparison gate fails
- Inventing benchmark-side alpha, beta, information ratio, active return, or other relative
  outputs that are defined only for the strategy versus its benchmark
- Adding an editable benchmark, a date-range control that recomputes or relabels full-period
  analytics, passive ending balance, monthly win rate, fee claim, or unconditional verdict
  about whether the user's effort was worthwhile
- Removing methodology, evidence, proxy-lineage, unavailable-input, or print disclosures

## Evidence and constraints

- The active-versus-passive question is the repository's product north star and should be the
  first answerable question on the default Dashboard route.
- The existing current-portfolio snapshot remains valuable, but its holdings and concentration
  evidence must stay visually and semantically separate from historical return evidence.
- `comparison_available` remains the atomic gate for paired values and claims inside the
  Dashboard decision surface, paired charts, and paired metric catalog; provider-cache
  availability alone is insufficient. The decision surface may still render an explicit
  unavailable state when the gate fails.
- Absolute return and risk measures may use genuine paired strategy and benchmark values from
  the aligned interval. Relative measures are single strategy-versus-benchmark results; their
  merged comparison context must identify the benchmark as the reference rather than display
  a fabricated benchmark metric.
- The complete catalog must keep explicit unavailable states and stable decision-first order.
  It cannot hide supporting diagnostics behind a disclosure or duplicate the same catalog in
  Methodology.
- The Strategy Tear Sheet remains a long analytical report. The metric rail and wide tables
  must remain readable on narrow screens, in reduced-motion mode, and in print without causing
  document-level horizontal overflow.

## Milestones

- [x] Record the revised Dashboard and Strategy Tear Sheet page roles and evidence boundaries.
- [x] Reuse the governed active-versus-passive decision summary at the top of Dashboard.
- [x] Place the current-portfolio snapshot below a distinct section boundary without implying
  that current holdings generated the historical performance result.
- [x] Replace the Strategy Tear Sheet's duplicated first-screen decision treatment with a
  compact masthead and section index appropriate for a detailed chart workspace.
- [x] Restore the standard linear cumulative-performance chart as the first Growth chart.
- [x] Add one complete, always-visible `Metric | Benchmark | Strategy` catalog beside the chart
  stack, preserving decision order, definitions, unavailable reasons, and relative-metric
  semantics.
- [x] Remove the duplicate metric catalog from Methodology while retaining methodology and
  evidence gates there.
- [x] Add focused frontend regressions for page order, comparison gating, catalog completeness,
  relative-metric labeling, chart order, and responsive behavior.
- [x] Run the full repository harness and browser-validate deterministic synthetic desktop,
  tablet, mobile, reduced-motion, and print states.

## Acceptance criteria

- Dashboard's first substantive content is the active-versus-passive decision question when a
  complete reviewed daily series is available. Paired values render only when
  `comparison_available` is true; the portfolio snapshot follows under a clearly labeled and
  visually separate section.
- Dashboard never derives, labels, or implies historical performance from current holdings or
  cost basis. Unavailable comparison evidence remains explicit.
- Strategy Tear Sheet opens with a compact report masthead and section index rather than
  repeating the Dashboard's full decision-summary composition.
- The standard linear strategy-versus-benchmark cumulative chart is the first Growth chart;
  true-log and ex-post volatility-matched views remain separate supporting diagnostics.
- A complete, always-visible side-by-side catalog sits beside the Strategy Tear Sheet charts
  and includes key statistics plus supporting and unavailable metrics in governed order.
- Absolute paired measures display only values supported by the validated aligned pair.
  Relative measures display the strategy-versus-benchmark result and identify the configured
  benchmark as the reference without inventing a benchmark-side alpha, beta, information
  ratio, or active return.
- No second copy of the performance catalog appears in Methodology. Methodology still explains
  the evidence status, fixed assumptions, proxy lineage, unavailable gates, and metric
  semantics.
- Every comparison surface remains governed by the same `comparison_available` gate.
- Desktop and print preserve the chart-and-catalog overview; narrow layouts provide a deliberate
  reading order and contain any wide table scrolling within its own boundary.
- Focused frontend tests and `make check` pass, and deterministic browser validation reports no
  console diagnostics or document-level overflow at the supported widths.

## Decision log

- 2026-07-14: Make Dashboard, not Strategy Tear Sheet, the owner of the first-screen
  active-versus-passive decision summary. Keep the snapshot below it as a separate current-state
  section.
- 2026-07-14: Define Strategy Tear Sheet as the detailed chart-and-metric workspace with a
  compact masthead, persistent section index, and complete side-by-side comparison catalog.
- 2026-07-14: Restore linear cumulative performance to the first Growth position. Treat true-log
  and volatility-matched growth as supporting views rather than substitutes.
- 2026-07-14: Keep `comparison_available` as one atomic gate for paired values and claims in
  the Dashboard summary, paired catalog, and comparative charts while preserving an explicit
  unavailable Dashboard state when the gate fails.
- 2026-07-14: Render relative metrics as strategy-versus-benchmark outputs. Their merged
  comparison context names the reference; it does not receive a synthetic benchmark-side
  value.
- 2026-07-16: A later route-level extension may scope dated Growth paths with a presentation
  range, but it must retain the full-evidence report interval and leave every statistic and
  precomputed table unchanged.
- 2026-07-14: Keep the catalog always visible beside charts and remove its duplicate from
  Methodology so the primary analytical workspace is comprehensive without repeated content.

## Progress log

- 2026-07-14: Audited the governing product, design, reliability, and prior redesign plans;
  recorded the revised page responsibilities and analytical constraints in this plan.
- 2026-07-14: Moved the governed decision summary to Dashboard, separated the current snapshot,
  restored linear cumulative performance first in Growth, and replaced the collapsed duplicate
  catalog with one complete benchmark-to-strategy metric rail beside the desktop chart stack.
- 2026-07-14: Hardened the rendering boundary so `comparison_available = false` suppresses even
  stale available relative values. Narrow and print layouts now render cumulative performance,
  the complete metric rail, and supporting charts in the same DOM and visual order; the Growth
  anchor remains a real scroll target and the rail no longer advertises a false scroll focus.
- 2026-07-14: `make check` passed with 68 Python and 29 frontend tests plus lint, type,
  documentation, architecture, and production-build checks. Deterministic synthetic browser
  validation passed at 1440, 1024, 820, and 390 px, including the 1024 px Growth navigation
  return from the end of the report, reduced-motion timing, print-media table-header and row-
  break behavior, zero steady document overflow, and zero console warnings or errors.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
make dev
```

Browser validation uses deterministic synthetic comparison data and covers Dashboard and
Strategy Tear Sheet at desktop, tablet, and 390 px mobile widths, plus reduced-motion and
print-media inspection.

## Remaining external inputs

- User confirmation when the configured benchmark proxy is not the intended passive
  comparison for a particular portfolio
- Cross-browser and assistive-technology review before claiming production accessibility
