# V1 upload-first portfolio dashboard

Status: Implemented; awaiting real-export validation
Started: 2026-07-13

## Outcome

Build a local-first, SQLite-backed dashboard that imports Fidelity-style
positions, validates the evidence, computes deterministic concentration and
proxy-risk analytics, compares risk-first transition portfolios, optionally
calculates Modified Dietz history estimates, and produces a polished print-ready
working surface. When the configured daily benchmark passes its complete alignment gate,
Dashboard leads with the supported active-versus-passive decision summary, and Strategy Tear
Sheet presents the paired chart-and-metric workspace rather than a strategy-only report with
isolated relative metrics. The broader product goal is to help a self-directed investor
determine whether active stock picking beat a comparable passive alternative on a risk-
adjusted basis by enough to justify the extra time, effort, concentration, and downside risk.

## Non-goals

- Fidelity credential collection or screen scraping
- Public multi-user deployment
- Trade execution
- Exact TWR without sufficient evidence
- Expected-return or maximum-Sharpe optimization

## Evidence and constraints

- The repository began empty except for Git metadata.
- The supplied implementation guide documents the research but not runnable code.
- The validation ZIP contains research outputs, not the full portfolio pipeline.
- Original Fidelity exports, five workbooks, and the report PNG are unavailable.
- V1 therefore uses synthetic fixtures and records parity as an external-input gap.

## Milestones

- [x] Establish repository map, architecture, product, design, security, reliability,
  quality, and plan documents.
- [x] Implement typed Fidelity and monthly-history ingestion.
- [x] Implement SQLite repository and illustrative seed data.
- [x] Implement concentration, proxy covariance, risk contribution, GMV, ERC, HRP,
  turnover-path, and performance-estimate engines.
- [x] Implement upload-first API and capability projection.
- [x] Implement responsive summary-to-detail dashboard and print mode.
- [x] Add unit, integration, frontend, documentation, and architecture checks.
- [x] Run the complete local harness and browser-validate the critical journey.
- [x] Attach a configured Tiingo adjusted-close benchmark to reviewed daily returns and
  enable correctly gated benchmark-relative tear-sheet analytics.
- [x] Complete and validate the superseding paired benchmark report rails, tables, and
  supportable comparative charts under `quantstats-comparison-parity.md`.
- [x] Reframe the product and Performance hierarchy around whether active management earned
  its added effort and risk, then ship the larger consumer-investor visual system under
  `consumer-investor-reskin.md`.
- [x] Finish harness and browser validation of the designer-reference shell and Performance
  decision summary under `designer-reference-redesign.md`.
- [x] Complete the Dashboard-first decision summary and Strategy Tear Sheet chart-and-metric
  workspace refinement under `dashboard-decision-first-metrics-workspace.md`.
- [x] Complete fuzzy metric discovery, pinned custom views, clear-all restoration, and
  responsive/print state continuity under `performance-metric-view-filters.md`.
- [x] Add pointer-, touch-, and keyboard-reorderable metric chips whose order controls the
  selected table view under `performance-metric-view-filters.md`.
- [x] Add direct table-row handles with lifted-source and insertion-boundary feedback under
  `performance-metric-view-filters.md`.
- [x] Refine direct table-row dragging with a pointer-following card, animated displacement,
  and an inset grip under `performance-metric-view-filters.md`.
- [x] Make row-drag completion independent of the reordered source handle retaining pointer
  capture under `performance-metric-view-filters.md`.
- [x] Profile and remove whole-report rerenders from table-row dragging under
  `performance-metric-view-filters.md`.

## Acceptance criteria

- `make check` passes from a clean dependency install.
- The app boots with one command and displays a clearly labeled illustrative demo.
- Uploading the synthetic positions fixture creates a new portfolio.
- Uploading valid monthly history enables performance estimates.
- Invalid or absent history keeps performance unavailable.
- All risk targets are long-only, normalized, and include solver status.
- The interface is usable at desktop and mobile widths and prints cleanly.
- A valid aligned benchmark produces an atomic decision summary with paired CAGR-or-
  cumulative return panels, the governed key-statistics list, a cumulative path, a qualified
  evidence readout, paired shared-interval EOY rows, and supportable comparative charts; an
  invalid or absent alignment produces no partial comparison surface.
- The key-statistics order is return edge versus benchmark, annualized alpha, Sharpe,
  maximum drawdown, annualized volatility, information ratio, and beta. Full-period geometric
  active return is never labeled annualized, and unsupported date filters, passive dollar
  counterfactuals, win rates, net-of-fees claims, and unconditional worth-the-effort verdicts
  do not appear.
- Comparative rolling windows use observation-count labels, the benchmark never looks
  forward, Modified Dietz disclosures remain adjacent, and target-, trade-, exposure-,
  Sortino-, Omega-, Kelly-, and risk-of-ruin-dependent outputs stay gated.
- At least one current anonymized Fidelity positions export passes validation and
  any format differences are captured in fixtures and parser tests.

## Decision log

- 2026-07-13: Use SQLite for normalized V1 state; reserve Parquet/DuckDB for future
  market histories and PostgreSQL for concurrent hosted deployment.
- 2026-07-13: Use a React/Vite frontend and FastAPI service to keep UI and numerical
  code independently inspectable.
- 2026-07-13: Parse uploads in memory and persist only normalized data.
- 2026-07-13: Use proxy covariance until a licensed market-data adapter is selected.
- 2026-07-13: Support a normalized monthly-history CSV before attempting variable
  Fidelity statement PDF parsing without representative fixtures.
- 2026-07-13: Treat the originally supplied Fidelity activity and balances CSVs as ledger
  and snapshot evidence, not as a daily-return series. A later authenticated
  BalanceHistory capture supplied the missing daily NAV leg, so account-level daily
  returns now require reviewed external flows rather than a holdings-and-price
  reconstruction.
- 2026-07-13: Reserve the label `reconstructed daily return estimate` for series that
  pass complete pricing, position, cash-flow, and reconciliation gates. Monthly
  statements remain reconciliation evidence rather than manufactured daily data.
- 2026-07-14: Select Tiingo as the V1 provider for one configured primary benchmark,
  defaulting to the `SPY` ETF proxy. Cache normalized adjusted closes locally, refresh
  outside dashboard reads, preserve provider and proxy lineage, and keep factors plus the
  sourced risk-free series as separate future contracts.
- 2026-07-14: Supersede the initial strategy-only tear-sheet layout with paired benchmark
  chart and evidence rails when complete aligned proxy evidence exists. Preserve the
  existing no-lookahead alignment, fixed 4.00% risk-free assumption, Modified Dietz labels,
  observation-window names, and target/trade/exposure gates.
- 2026-07-14: Make active-versus-passive decision value the Performance information
  hierarchy: direct active return and risk-adjusted comparisons precede absolute returns,
  risk, drawdown, and secondary diagnostics. Present this in a larger consumer-investor
  visual system without changing analytics or evidence contracts.
- 2026-07-14: Refine the first viewport under `designer-reference-redesign.md`: use a white
  persistent shell, green active state, graphite benchmark treatment, paired return hero,
  seven governed key statistics, primary cumulative chart, qualified active-case readout,
  and read-only benchmark context before the long report. Treat report period as evidence,
  not an unsupported control.
- 2026-07-14: Move the governed decision summary to Dashboard and separate it from the
  current-holdings snapshot. Recast Strategy Tear Sheet as the compact-masthead analytical
  workspace with linear cumulative performance first and one complete side-by-side metric
  catalog beside charts. Keep `comparison_available` atomic and relative metrics single
  strategy-versus-benchmark outputs.
- 2026-07-14: Treat metric search as discovery and pinned chips as the custom table-view
  contract. Keep selection session-local and presentation-only, preserve governed table order,
  and hide the controls rather than the selected rows in print.
- 2026-07-15: Preserve the governed order for the complete default catalog, but treat reordered
  pinned chips as explicit user intent for a custom table. Reordering remains presentation-only
  and cannot alter calculations, evidence status, or benchmark gates.
- 2026-07-15: Keep chip reordering and expose the same order directly on selected table rows.
  Row dragging must communicate both the lifted source and the exact before/after destination;
  print keeps only the resulting order.
- 2026-07-15: A live drag must remain spatially attached to the pointer. Render the lifted card
  outside table layout and animate only displaced rows; reduced motion retains every state but
  removes the displacement transition.
- 2026-07-15: Metric-view changes belong to a dedicated rail state boundary. They must retain
  responsive continuity without rerendering the chart-heavy Strategy Tear Sheet.

## Progress log

- 2026-07-13: Reviewed the Joint WROS guide, validation bundle, shared discussion,
  Fidelity data routes, and OpenAI harness-engineering article.
- 2026-07-13: Established the repository knowledge hierarchy and mechanical harness
  structure.
- 2026-07-13: Implemented the V1 application, synthetic fixtures, deterministic
  analytics, SQLite repository, responsive UI, and local CI workflow.
- 2026-07-13: `make check` passed with 17 Python and two frontend tests, lint,
  type, documentation, architecture, and production-build checks.
- 2026-07-13: `make dev` booted both services; the API health endpoint and Vite
  application returned successful responses.
- 2026-07-13: Browser-validated all five views, holding detail, optimizer switching,
  import guidance, mobile navigation, zero mobile document overflow at 390 px, and
  a clean browser console.
- 2026-07-13: Profiled one real Fidelity activity export and matching balance snapshot,
  executed a privacy-bounded feasibility notebook, and documented the proposed daily
  ledger, valuation, return, and reconciliation ETL. The two files alone are
  insufficient for a daily return series.
- 2026-07-13: Implemented a strict daily NAV and reviewed-flow ETL under the separate
  `daily-return-etl.md` plan. The private validation series was generated after the user
  resolved all ambiguous boundary movements; it remains a date-level Modified Dietz
  estimate pending provider reconciliation.
- 2026-07-13: Added a Codex-first Fidelity setup path: a private positions-export skill,
  guarded localhost import, normalized daily-series persistence, and dashboard rendering.
  Manual upload initially remained a separately labeled positions/monthly-history fallback.
- 2026-07-14: Aligned manual setup with the Codex contract: the dashboard now requires
  positions, daily account values, reviewed cash flows, and explicit review confirmation,
  then stores normalized holdings and the derived daily series through the local API.
- 2026-07-14: Replaced the manual daily-values CSV picker with a step-one DevTools response
  paste. The API validates Fidelity BalanceHistory JSON, discards the raw response, and
  persists its normalized account values with the derived daily series in SQLite.
- 2026-07-14: Extended the manual path to accept raw Fidelity Activity exports. The local
  preview normalizes explicit flows and requires a per-candidate boundary decision before
  final atomic return calculation; raw activity and review state remain ephemeral.
- 2026-07-14: Implemented the daily strategy tear sheet in Performance. It derives only
  from the complete reviewed daily series, preserves monthly and unavailable fallbacks,
  and initially kept benchmark-, target-, trade-, and exposure-dependent analytics
  visibly unavailable pending typed evidence.
- 2026-07-14: Enabled Sharpe-family metrics with a prominently disclosed fixed 4.00%
  annual effective risk-free assumption, converted geometrically to daily periods. The
  separate target-return and benchmark gates were initially unavailable.
- 2026-07-14: Started the `tiingo-benchmarks.md` execution plan after the user supplied a
  local Tiingo key. Tightened the ignored `.env` file to owner-only permissions before
  implementation.
- 2026-07-14: Completed the Tiingo benchmark plan. The app now caches a configured `SPY`
  adjusted-close proxy, aligns it without look-ahead to the reviewed daily series, and
  exposes benchmark return, active return, alpha, beta, correlation, R-squared, information
  ratio, rolling beta, and Treynor with explicit evidence and minimum-history gates.
- 2026-07-14: Live-validated 764 cached Tiingo observations and full alignment across the
  790-observation synthetic demo; browser validation had zero console errors and the full
  harness passed with 61 Python and 15 frontend tests.
- 2026-07-14: Started `quantstats-comparison-parity.md` to move the benchmark-capable tear
  sheet to paired report rails and add only the comparative charts supported by the current
  aligned daily pair.
- 2026-07-14: Completed the atomic paired analytics contract and report rails. `make check`
  passed with 68 Python and 16 frontend tests; synthetic browser checks at 1440 px and 390 px
  plus print-media inspection passed with no document overflow or console diagnostics.
- 2026-07-14: Completed the consumer-investor reskin and explicit decision ordering for key
  statistics. The sticky desktop navigation, mobile drawer, compact methodology evidence,
  full-width decision scorecard, larger type system, and centralized chart palette passed
  `make check` with 68 Python and 20 frontend tests; browser checks at 1440 px, 1280 px, and
  390 px had no console diagnostics or mobile document overflow, and print remained legible.
- 2026-07-14: Completed the designer-reference shell and Performance first-screen structure
  under `designer-reference-redesign.md`. `make check` passed with 68 Python and 22 frontend
  tests; deterministic synthetic browser checks at 1440, 1024, 820, 721, 700, and 390 px plus
  print-media inspection had no document overflow or console diagnostics.
- 2026-07-14: Completed `dashboard-decision-first-metrics-workspace.md`. Dashboard now owns the
  active-versus-passive decision summary above a separate current snapshot, while Strategy Tear
  Sheet opens with cumulative performance and a complete side-by-side metric workspace. Atomic
  relative-metric gating, narrow and print DOM order, Growth anchor navigation, and rail focus
  semantics are regression-covered. `make check` passed with 68 Python and 29 frontend tests;
  deterministic synthetic browser checks at 1440, 1024, 820, and 390 px plus reduced-motion and
  print inspection had zero steady document overflow or console diagnostics.
- 2026-07-14: Completed `performance-metric-view-filters.md`. Strategy Tear Sheet now supports
  typo-tolerant metric discovery, keyboard or pointer pinning, removable chips, and clear-all
  restoration without changing governed metric order or evidence semantics. Selection survives
  responsive and print-media rail moves. `make check` passed with 68 Python and 32 frontend
  tests; synthetic browser checks at 1440 and 390 px plus empty-result, keyboard, reduced-motion,
  and print inspection had no document overflow or console diagnostics.
- 2026-07-15: Completed the reorderable-chip extension to
  `performance-metric-view-filters.md`. Pinned order now drives selected table order, with
  Pointer Events, keyboard parity, focus retention, and polite position announcements.
  `make check` passed with 68 Python and 33 frontend tests; synthetic browser checks at 1440 and
  390 px plus pointer drag, keyboard, reduced-motion, responsive, and print inspection had no
  document overflow or console diagnostics.
- 2026-07-15: Completed the direct table-row reorder extension. Row handles update the same
  custom order as chips and expose lifted, insertion, keyboard, and live-announcement states.
  `make check` passed with 68 Python and 33 frontend tests; synthetic browser checks at 1440 and
  390 px covered the live drag frame, pointer drop, keyboard movement, reduced motion, and print
  with no document overflow or console diagnostics.
- 2026-07-15: Reopened row-drag polish after live-account testing found that the source-only
  feedback appeared to teleport and the left grip could cross the table boundary.
- 2026-07-15: Completed row-drag polish with a viewport-clamped pointer-following card, stable
  source placeholder, 180 ms FLIP displacement, selection suppression, and a 5 px inset grip.
  Desktop and 390 px held-frame checks covered release order, reduced motion, print, overflow,
  and console state; `make check` passed with 68 Python and 33 frontend tests.
- 2026-07-15: Fixed a live-account row-drag lifecycle failure by handling move, release, and
  cancellation at the window boundary rather than relying on the source handle after React
  reorders it. The live `joint` report now settles Alpha when released outside the table, and
  Escape provides an immediate recovery path. `make check` passed with 68 Python and 33
  frontend tests.
- 2026-07-15: Profiled repeated live `joint` Alpha moves and traced the jank to metric order
  state rerendering every Recharts panel in the Strategy Tear Sheet. Isolating the metric rail
  reduced measured script work from 18,531 ms to 192 ms and p95 frame time from 50 ms to
  9.2 ms under the identical gesture. `make check` passed with 68 Python and 34 frontend tests.

## Validation commands

```bash
make setup
make check
make dev
```

## Remaining external inputs

- A real or anonymized current Fidelity positions CSV for parser validation
- One or more anonymized Fidelity monthly statement PDFs
- The five referenced Joint WROS Excel workbooks and validation-report image
- A sourced risk-free series and separately governed factor-return source
- Market-data licensing review before any public hosting or redistribution
- A provider-calculated return for the identical account and period before any
  provider-verified label is used; Balance-chart growth is not a return comparator
