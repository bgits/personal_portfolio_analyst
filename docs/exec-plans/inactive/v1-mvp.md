# V1 upload-first portfolio dashboard

Status: Inactive — implementation complete; real-export validation deferred
Started: 2026-07-13
Inactivated: 2026-07-19

> Compliance retirement — 2026-07-19: Historical progress entries below describe the Fidelity
> assistant and session-capture implementation as it existed at the time. Those workflows and
> repository skills have been removed. The current product supports only manual import of files
> already possessed by the user. Any future automated Fidelity integration requires Fidelity's
> written authorization or an approved Fidelity Access integration.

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
A separately attached normalized
style-factor profile enables weighted factor exposure, security drivers, capital
classifications, and constrained factor guardrail scenarios without changing return evidence.
Factor acquisition is generation-first: reviewed onboarding and updates automatically create a
durable compilation that can attach a governed profile to the requesting holdings snapshot,
while normalized CSV remains an advanced reviewed-evidence path.

## Non-goals

- Fidelity credential collection or screen scraping
- Public multi-user deployment
- Trade execution
- Exact TWR without sufficient evidence
- Application-generated forward-looking expected-return forecasts or unconstrained
  maximum-Sharpe recommendations; user-authored assumptions remain explicit scenario inputs
- Licensed Barra claims or factor-risk attribution without covariance and specific-risk inputs

## Evidence and constraints

- The repository began empty except for Git metadata.
- The supplied implementation guide documents the research but not runnable code.
- The validation ZIP contains research outputs, not the full portfolio pipeline.
- The five original referenced workbooks and report PNG remain unavailable.
- V1 therefore uses synthetic fixtures and records parity as an external-input gap.
- A later private factor-analysis workbook and narrative supplied the product and scenario
  shape. They remain outside Git and are not treated as an application input contract.

## Milestones

- [x] Establish repository map, architecture, product, design, security, reliability,
  quality, and plan documents.
- [x] Implement typed Fidelity and monthly-history ingestion.
- [x] Implement SQLite repository and illustrative seed data.
- [x] Implement concentration, proxy covariance, risk contribution, GMV, ERC, HRP,
  turnover-path, and performance-estimate engines.
- [x] Complete the interpretation, typed evidence, and deterministic current-snapshot shock
  release under [`risk-page-v2.md`](../completed/risk-page-v2.md) without changing the intended
  `proxy_covariance_v1` assumptions.
- [x] Add the evidence-gated, user-configurable current-holdings benchmark stress defined in
  [`benchmark-stress.md`](../completed/benchmark-stress.md), retaining fixed position shocks as secondary
  concentration diagnostics.
- [x] Expose the exact proxy correlation and covariance inputs through the accessible,
  evidence-labeled Risk matrix defined in [`risk-matrix.md`](risk-matrix.md).
- [x] Upgrade eligible portfolios to the governed five-year Tiingo adjusted-return
  Ledoit-Wolf model defined in [`historical-security-risk.md`](historical-security-risk.md),
  retaining the explicit proxy fallback when common-history gates fail.
- [x] Add the evidence-gated historical portfolio map, current/minimum-variance/maximum-
  Sharpe/risk-parity comparisons, selectable feasible cloud and frontier targets, and
  responsive linked allocation drill-down defined in
  [`efficient-frontier-rebalance.md`](efficient-frontier-rebalance.md).
- [x] Add request-scoped absolute return views, Idzorek confidence, Black-Litterman posterior
  estimates, and a capped long-only target-allocation ledger under
  [`black-litterman-rebalance.md`](black-litterman-rebalance.md).
- [x] Implement upload-first API and capability projection.
- [x] Implement responsive summary-to-detail dashboard and print mode.
- [x] Add plain-language, pointer- and keyboard-accessible definitions to the Risk summary
  metrics and contributor table's financial-modeling headers.
- [x] Add unit, integration, frontend, documentation, and architecture checks.
- [x] Add one coverage-backed CRAP hotspot command for backend Python and frontend
  TypeScript/JavaScript, with native AST analyzers, filtering, and machine-readable output.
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
- [x] Add versioned normalized style-factor evidence, complete-coverage and freshness gates,
  weighted exposure analytics, a dedicated Factors view, and constrained factor guardrails
  under `factor-exposure-rebalance.md`.
- [x] Add a snapshot-bound automated factor-compilation lifecycle, governed-provider seam,
  canonical instrument kinds, atomic prior-model preservation, generation-first UI, and
  advanced CSV fallback under `factor-automation.md`.
- [x] Add tiered Tiingo characteristics, eligible public return-loading fallbacks, explicit
  unavailable weight, covered-only score semantics, and complete-evidence rebalance gates
  under `tiered-factor-evidence.md`.
- [x] Add an explicit historical factor-loading passive replica with a governed ETF-proxy
  catalog, shared cache-first adjusted-close acquisition, deterministic train/holdout solve,
  durable lifecycle, and Performance comparison under `passive-factor-replica.md`.
- [x] Automatically prepare the broad benchmark, eligible security history, style exposures,
  and passive replica after reviewed onboarding and updates; project quota-aware progress and
  provider readiness globally under `automatic-analysis-preparation.md`.
- [x] Make security-history preparation a durable, resumable child; separate collection state
  from risk-model eligibility and reuse compatible factor adjusted-close ranges under the
  durable follow-up in `automatic-analysis-preparation.md`.
- [x] Make Tiingo acquisition quota-aware and the passive replica checkpointed, pausable, and
  automatically resumable under `tiingo-quota-resilience.md`.
- [x] Add stable existing-portfolio updates, preflight diffs, immutable superseded dashboards,
  exact cash-flow decision reuse, and post-apply change summaries under
  `longitudinal-portfolio-updates.md`.
- [x] Complete the bundled demo's Rebalance portfolio map with deterministic in-memory synthetic
  security histories and explicit illustrative provenance under
  `demo-rebalance-frontier.md`.
- [x] Upgrade the demo to a fixed observed-price hypothetical scenario when its complete local
  cache is available, and keep performance unavailable rather than synthetic when that cache is
  incomplete, under `historical-demo-market-data.md`.
- [x] Automatically prepare the eligible historical demo's validated passive factor-loading
  replica and expose it through Passive comparison and Performance under
  `demo-passive-replica.md`.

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
  forward, the flow-adjusted estimate boundary remains available once in plain language under
  Methodology, and target-, trade-, exposure-, Sortino-, Omega-, Kelly-, and risk-of-ruin-
  dependent Performance outputs stay gated.
- Reviewed factor scores require fresh profiles covering 100% of positive value. Generated
  factors may show covered-holdings-only scores with exact missing weight and no band state.
  Both remain unlicensed proxy exposures rather than official z-scores, factor returns,
  expected returns, or factor-risk shares.
- Factor guardrail targets are long-only, normalized, satisfy all submitted caps, bands, core,
  and turnover constraints, and contain no plausible target when the solve fails.
- Black-Litterman scenarios start blank, use only explicit user-authored annual return views,
  stay gated on historical covariance, produce capped long-only normalized targets, and persist
  neither the submitted views nor result.
- Automated factor compilation is an import/update-triggered or explicit-refresh snapshot-bound
  mutation; dashboard reads remain provider-free, incomplete or stale results never replace a
  valid model, and analysis-ready is distinct from completion-sleeve-dependent rebalance-ready.
  Quota pauses retain one run, checkpoint prepared holding histories, and resume automatically
  after the retry time.
- Passive-replica generation is an import/update-triggered or explicit-refit daily-series-bound
  mutation. Selected weights are
  long-only, simple, trained before the holdout interval, and presented as research proxies;
  dashboard reads are provider-free, quota pauses retain the same run and its symbol progress,
  and failed refreshes preserve the prior valid result.
- [ ] At least one current anonymized Fidelity positions export passes validation and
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
  outside dashboard reads, preserve provider and proxy lineage, and keep governed factor
  returns plus the sourced risk-free series as separate future contracts.
- 2026-07-14: Supersede the initial strategy-only tear-sheet layout with paired benchmark
  chart and evidence rails when complete aligned proxy evidence exists. Preserve the
  existing no-lookahead alignment, fixed 4.00% risk-free assumption, return-method contract,
  observation-window names, and target/trade/exposure gates.
- 2026-07-18: Keep the technical return methodology in analytics and API contracts, but remove
  its repeated label from Dashboard charts, the Data source manifest, and fallback evidence
  copy. Retain one plain-language flow-adjusted estimate boundary under Methodology.
- 2026-07-18: Start `historical-demo-market-data.md`: use one fixed Tiingo adjusted-close matrix
  to derive a hypothetical model portfolio, ending holdings, broad benchmark, Risk, and Rebalance
  inputs when a complete cache exists. Never relabel a price-built simulation as reviewed account
  performance.
- 2026-07-18: Complete `historical-demo-market-data.md`. The fixed quarterly-rebalanced scenario
  now upgrades atomically from a complete cache, carries `hypothetical_historical` evidence through
  API and UI, reuses one matrix across Performance, Risk, Rebalance, Black-Litterman, and benchmark
  stress, and repairs interior cache gaps through the explicit sync harness. `make check` passes.
- 2026-07-19: Remove the demo's synthetic price and return fallback after runtime testing exposed
  how it could be mistaken for the selected holdings' history. The fixed portfolio and SPY now use
  observed adjusted closes only; an incomplete cache yields explicit unavailable states.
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
- 2026-07-16: Supersede session-local page and presentation preferences with canonical
  portfolio-scoped routes plus a versioned browser-local workspace profile. Explicit routes
  win over saved fallback state. Persist only view preferences and factor-policy drafts; keep
  raw evidence, account values, returns, solver output, targets, and dollar changes out of URLs
  and browser storage.
- 2026-07-16: Permit `all|1y|3y|5y` as a Growth-chart presentation range. The full-evidence
  report interval, key statistics, and precomputed tables remain unchanged and visibly labeled.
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
- 2026-07-14: Keep `proxy_covariance_v1` as the Risk and Rebalance baseline while improving
  Risk interpretation under [`risk-page-v2.md`](../completed/risk-page-v2.md). Compare
  modeled-universe capital share with modeled variance contribution, keep positive-value
  portfolio share separate, label the evidence low confidence, normalize security-type
  casing for same-type correlation, and add only three fixed instantaneous current-snapshot
  shocks.
- 2026-07-14: Expose the current model's correlation and annual decimal-return covariance
  arrays on Risk under [`risk-matrix.md`](risk-matrix.md). Default the interface to
  correlation, preserve covariance as an adjacent view, keep the primary projection at the
  20 largest modeled positions, and disclose the modeled-value share shown without changing
  any risk or optimizer calculation. Expose the complete ordered matrix on demand through a
  searchable virtualized inspector rather than expanding the primary page.
- 2026-07-15: Reuse the historical model's exact aligned return matrix for a constrained
  efficient frontier and ex-post maximum-Sharpe fit. Use annualized arithmetic mean security
  returns, the fixed 4.00% annual risk-free assumption, the existing long-only position cap,
  and full targets; proxy covariance receives no return-axis fallback.
- 2026-07-15: Require a three-year exact-shared-history core while retaining the longest common
  span available from the five-year cache. Add a deterministic 160-point feasible cloud,
  equal-risk-contribution risk parity, and one shared browser selection that links every preset,
  cloud point, and frontier target to its backend-computed allocation changes.
- 2026-07-16: Add Return views as a third Rebalance mode. Use a neutral 4.00% prior, absolute
  user views, Idzorek confidence, `tau = 0.05`, posterior covariance, and the existing capped
  long-only maximum-Sharpe solver. Keep inputs and outputs request-scoped and ephemeral.
- 2026-07-16: Supersede the separate Return views mode with a Maximum-Sharpe inspector inside the
  efficient-frontier workspace. Recompute a compact posterior frontier and named presets after a
  debounce, retain the historical curve as a dashed reference, and keep views ephemeral.
- 2026-07-14: Add a separate `style_factor_proxy_v1` evidence contract for weighted
  security characteristics. Require complete positive-value coverage and evidence within 31
  calendar days, and block negative-value positions under the V1 long-only scope; do not infer
  factor covariance, security-specific risk, factor returns, expected returns, or factor-risk
  attribution.
- 2026-07-14: Accept normalized factor CSV evidence with explicit lineage, persist only its
  normalized rows after portfolio gates pass, preserve the prior model after rejected updates,
  and keep the raw file and private workbook outside durable storage.
- 2026-07-14: Model rebalance destinations as covered completion sleeves and minimize one-way
  turnover under user-visible factor, cap, diversified-core, sleeve, and turnover constraints.
  Return no target when the solve or post-solve validation fails.
- 2026-07-14: Make generated factor analysis primary and move normalized CSV into an advanced
  path. Persist a user-triggered lifecycle, minimize the provider payload, bind output to an
  exact holdings fingerprint, require canonical instrument kinds, validate atomically, and
  preserve the prior valid model on every failure.
- 2026-07-14: Treat the existing Tiingo EOD configuration as insufficient for the complete
  ten-factor model. Point-in-time fundamentals entitlement, a versioned external normalization
  universe, fund coverage, completion sleeves, and redistribution review remain explicit
  production release gates.
- 2026-07-17: Make Factors investor-readable before methodological detail: title it `Style &
  exposures`, lead with the strongest tilts, drivers, evidence, and missing coverage, rename the
  mutation `Analyze style exposures`, and place the explicit licensing boundary under Data &
  assumptions. Move passive-replica generation into its dedicated navigation destination.

## Progress log

- 2026-07-16: Added typed canonical navigation for all seven portfolio workspaces, browser
  history and direct-link restoration, bounded `holding`, `range`, and `section` queries, and
  visible invalid-route fallback. Added schema-validated local persistence for the last
  portfolio/view, table selections, Performance range, and
  portfolio-scoped factor-policy drafts that require a fresh solve after loading.
- 2026-07-16: Removed the global Detail selector after UI review because its Performance-only
  branch did not represent meaningful application-wide state. The complete Strategy Tear Sheet
  remains the sole report surface.
- 2026-07-15: Added the typed historical efficient-frontier projection with 41 constrained
  minimum-variance points, current/minimum-variance/maximum-Sharpe scenarios, exact turnover and
  weight changes, solver and evidence gates, and proxy-only unavailable state. Rebalance now
  renders the responsive risk-return map, scenario rail, keyboard/touch curve inspector, linked
  allocation shifts, evidence context, reduced-motion behavior, and risk-only fallback.
- 2026-07-15: The integrated frontier release passed `make check` with 181 Python and 86
  frontend tests. Synthetic browser validation produced 319 aligned returns and 40 stable curve
  points, exercised linked scenario selection and Arrow-key inspection, found no console
  warnings or errors, and confirmed responsive behavior without document overflow at 390,
  1280, and 1440 px.
- 2026-07-15: The portfolio-map revision passed `make check`. A copied private validation
  database retained a multi-year shared-return history, produced a complete frontier and
  deterministic feasible mixes without provider calls, and linked cloud, curve, range-control,
  and risk-parity selections to backend-computed allocation changes. Desktop and narrow
  browser validation had zero overflow and a clean console.
- 2026-07-16: Replaced the portfolio map's incompatible axis-mode `ComposedChart` tooltip with
  a stable item-owned hover card for feasible and frontier points. The card no longer flickers
  when held over a dot, does not intercept pointer targeting, and retains the existing click and
  keyboard selection paths.
- 2026-07-16: Added an explicit complete-position disclosure to the frontier allocation
  drill-down. The default remains the 10 largest rows; the expanded, focusable scroll region
  exposes every modeled target, preserves sorting while scenarios change, and keeps excluded
  holdings visibly outside the model scope.
- 2026-07-16: Added the typed material near-history exception to historical covariance and the
  frontier. The 757-price standard core remains mandatory; a shorter-history holding joins only
  at 10%+ portfolio weight, 90%+ standard-history coverage, and 85%+ core-date retention, with
  the symbol and reason visible in Risk and Rebalance.
- 2026-07-16: Added the blank-by-default Return views ledger, per-asset confidence, typed local
  API, deterministic Black-Litterman posterior calculation, capped target allocation, stale-
  result clearing, responsive paired-row layout, and explicit privacy and non-recommendation
  disclosures.
- 2026-07-16: Integrated that ledger into Maximum Sharpe, replaced explicit build with debounced
  stale-safe updates, extended the typed response to a complete posterior frontier, overlaid the
  historical curve, retained active views across presets, and removed the standalone mode.

- 2026-07-13: Reviewed the Fidelity account methodology guide, validation bundle,
  shared discussion, Fidelity data routes, and OpenAI harness-engineering article.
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
- 2026-07-13: Profiled private Fidelity activity and balance evidence without committing the
  source files, then documented the proposed daily ledger, valuation, return, and
  reconciliation ETL. The two evidence classes alone are insufficient for a daily return
  series.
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
- 2026-07-18: Reframed new account setup around `Guided import (AI assistant)` rather than
  the Codex tool name, made guided import the new-analysis default, retained file import for
  update-safe existing-account preflight, and removed implementation terminology from the
  setup dialog while preserving the same evidence and privacy gates.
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
- 2026-07-14: Validated the configured benchmark cache and full alignment across the
  synthetic demo; browser validation had no console errors and the full harness passed.
- 2026-07-14: Started `quantstats-comparison-parity.md` to move the benchmark-capable tear
  sheet to paired report rails and add only the comparative charts supported by the current
  aligned daily pair.
- 2026-07-14: Started `risk-page-v2.md` to expose the existing proxy model's decision
  metrics and limitations, correct case-sensitive same-type correlation comparison, and add
  three deterministic concentration shocks without implying greater empirical covariance
  accuracy.
- 2026-07-14: Completed `risk-page-v2.md`. `make check` passed with 73 Python and 22
  frontend tests; browser validation at 1440 px and 390 px covered internal table scrolling,
  keyboard and modal focus behavior, deterministic scenario switching, print-media evidence,
  and a clean console.
- 2026-07-14: Started `risk-matrix.md` to make the exact proxy correlation and covariance
  inputs inspectable on Risk without implying historical security-return evidence.
- 2026-07-14: Completed `risk-matrix.md`. `make check` passed with 76 Python tests and 24
  frontend tests; browser validation at 1440 px, 390 px, and print media covered internal
  scrolling, exact correlation/covariance values, the view switch, arrow-key inspection,
  zero document overflow, and a clean console.
- 2026-07-14: Completed `historical-security-risk.md`. Eligible non-cash assets now use up
  to five calendar years of cached Tiingo adjusted closes, exact shared-date simple returns,
  Ledoit-Wolf covariance, and 252-period annualization across Risk and every optimizer. The
  complete proxy model remains the labeled fallback. `make check` passed with 81 Python and
  25 frontend tests; live refresh correctly stopped on a provider rate limit and deferred
  the remaining requests without hiding the proxy state. The final harness passed with 81
  Python and 26 frontend tests.
- 2026-07-15: Completed a deferred private security-history cache validation. The refresh
  reused eligible cached histories, fetched the remaining histories, and restored complete
  modeled coverage. Added a Risk-page resume action with typed aggregate progress; successful
  cached assets are not re-downloaded unless an operator explicitly sets `FORCE=1`.
- 2026-07-15: Completed the full-universe expansion in `risk-matrix.md`. Risk keeps its capped
  summary while the complete action fetches the full capital-ordered matrix on demand into a
  searchable, keyboard-navigable, two-dimensionally virtualized inspector. Desktop and narrow
  checks covered complete-universe navigation, focus restoration, internal scrolling, zero
  document overflow, and a clean console.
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
- 2026-07-15: Reopened row-drag polish after private validation found that the source-only
  feedback appeared to teleport and the left grip could cross the table boundary.
- 2026-07-15: Completed row-drag polish with a viewport-clamped pointer-following card, stable
  source placeholder, 180 ms FLIP displacement, selection suppression, and a 5 px inset grip.
  Desktop and 390 px held-frame checks covered release order, reduced motion, print, overflow,
  and console state; `make check` passed with 68 Python and 33 frontend tests.
- 2026-07-15: Fixed a private-validation row-drag lifecycle failure by handling move, release,
  and cancellation at the window boundary rather than relying on the source handle after React
  reorders it. The report now settles the moved metric when released outside the table, and
  Escape provides an immediate recovery path.
- 2026-07-15: Profiled repeated synthetic metric moves and traced the jank to metric-order
  state rerendering every Recharts panel in the Strategy Tear Sheet. Isolating the metric rail
  materially reduced script work and long frames under the identical gesture.
- 2026-07-14: Implemented normalized style-factor profile ingestion and persistence, weighted
  factor scores and drivers, complete-coverage and 31-calendar-day freshness gates, and
  explicit factor-risk unavailability. Misleading lineage, ungoverned sleeves, negative-value
  positions, and stale or incomplete replacements are rejected before persistence.
- 2026-07-14: Added the dedicated Factors view and the Rebalance Lab Factor guardrails mode.
  The scenario solver covers direct-security, fund/sleeve, direct-sector, direct-theme,
  diversified-core, factor-band, turnover, long-only, and normalization constraints; it
  returns no target on failure and exposes fixed holdings and printable constraint checks.
- 2026-07-14: Implemented the `factor-automation.md` vertical slice: a persisted compilation
  lifecycle and status API, backend-only governed-provider adapter, holdings fingerprint,
  canonical instrument routing, atomic attachment, readiness separation, generation-first
  Factors workflow, and advanced evidence disclosure. The unconfigured and Tiingo-EOD-only
  states block explicitly instead of manufacturing a partial ten-factor profile.
- 2026-07-14: Continued automation under `tiered-factor-evidence.md`: Tiingo now supplies
  directly supportable price characteristics, FF5 plus momentum supplies eligible fallback
  loadings, and growth/leverage or source gaps remain explicit. Partial scores cannot inherit
  policy bands or enable rebalancing.
- 2026-07-15: Integrated local `main`'s Risk, Factors, factor-guardrail, and passive-replica
  functionality with the consumer shell and searchable, reorderable Strategy Tear Sheet metric
  workspace. Functional contracts from `main` remain intact; the consumer navigation, typography,
  decision hierarchy, responsive metric rail, and drag interaction remain the presentation layer.
  The combined `make check` passed with 173 Python tests, 82 frontend tests, and a production build.
- 2026-07-15: Completed `tiingo-quota-resilience.md`. All application-owned Tiingo workflows now
  share a persisted request ledger; factor prices are reusable; passive-replica acquisition is
  missing-first, checkpointed, pausable, and automatically resumable as the same compilation.
  The Factors UI exposes durable progress and retry timing. `make check` passed with 178 Python
  tests, 83 frontend tests, and a production build.
- 2026-07-17: Refined Factors into a current-style decision surface and moved the historical
  passive builder into the dedicated Passive comparison workspace without changing analytics,
  persistence, provider, or evidence contracts.
- 2026-07-17: Completed `factor-compilation-quota-resume.md`. Factor generation now checkpoints
  validated holding-price histories, pauses without failure at Tiingo limits, and automatically
  resumes the same compilation after the persisted retry time. The waiting UI exposes prepared,
  reused, and fetched counts. `make check` passed with 226 Python and 106 frontend tests.
- 2026-07-17: Added deterministic aligned security-level histories to the illustrative demo so
  the unchanged three-year risk gate enables the complete efficient frontier, feasible cloud,
  four named presets, and Maximum-Sharpe return-view workflow. Demo paths remain outside the
  provider cache and are labeled synthetic in Risk and Rebalance.
- 2026-07-17: Added `make crap`, adapting the `crap4clj` formula and coverage-first workflow to
  Python AST plus coverage.py and the TypeScript compiler AST plus Vitest V8 coverage. The
  report ranks hotspots without turning the initial repository baseline into a failing gate.
- 2026-07-18: Made reviewed onboarding and updates start supporting analysis automatically.
  Durable factor and passive children, background benchmark/security acquisition, conservative
  quota ETA, global progress and ready notices, sanitized provider readiness, and update
  supersession are specified in `automatic-analysis-preparation.md`.
- 2026-07-18: Live onboarding validation exposed a dropped rate-limited security-history pass.
  Reopened `automatic-analysis-preparation.md` to add a leased durable job, symbol checkpoints,
  automatic reset/restart resume, shared adjusted-close range reuse, cache-aware ETA, and a
  visible distinction between unfinished collection and a completed analytical gate.

## Validation commands

```bash
make setup
make check
make crap
make dev
```

## Remaining external inputs

- A real or anonymized current Fidelity positions CSV for parser validation
- One or more anonymized Fidelity monthly statement PDFs
- The five referenced Fidelity account methodology Excel workbooks and
  validation-report image
- Governed point-in-time fundamentals, an external normalization universe, direct fund
  look-through, and completion sleeves; the public compiler remains portfolio-relative
- A sourced risk-free series for performance analytics; the public factor regression's RF is
  scoped only to its loading calculation
- Factor covariance and security-specific risk forecasts before factor-risk attribution
- Tiingo and downstream factor-data licensing and redistribution review before any public
  hosting or redistribution
- A provider-calculated return for the identical account and period before any
  provider-verified label is used; Balance-chart growth is not a return comparator
