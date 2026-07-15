# V1 upload-first portfolio dashboard

Status: Implemented; awaiting real-export validation
Started: 2026-07-13

## Outcome

Build a local-first, SQLite-backed dashboard that imports Fidelity-style
positions, validates the evidence, computes deterministic concentration and
proxy-risk analytics, compares risk-first transition portfolios, optionally
calculates Modified Dietz history estimates, and produces a polished print-ready
working surface. When the configured daily benchmark passes its complete alignment gate,
Performance presents the supported analytics as a paired benchmark report rather than a
strategy-only report with isolated relative metrics. A separately attached normalized
style-factor profile enables weighted factor exposure, security drivers, capital
classifications, and constrained factor guardrail scenarios without changing return evidence.
Factor acquisition is generation-first: a durable user-triggered compilation can attach a
governed complete profile to the requesting holdings snapshot, while normalized CSV remains
an advanced reviewed-evidence path.

## Non-goals

- Fidelity credential collection or screen scraping
- Public multi-user deployment
- Trade execution
- Exact TWR without sufficient evidence
- Expected-return or maximum-Sharpe optimization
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
- [x] Expose the exact proxy correlation and covariance inputs through the accessible,
  evidence-labeled Risk matrix defined in [`risk-matrix.md`](risk-matrix.md).
- [x] Upgrade eligible portfolios to the governed five-year Tiingo adjusted-return
  Ledoit-Wolf model defined in [`historical-security-risk.md`](historical-security-risk.md),
  retaining the explicit proxy fallback when common-history gates fail.
- [x] Implement upload-first API and capability projection.
- [x] Implement responsive summary-to-detail dashboard and print mode.
- [x] Add plain-language, pointer- and keyboard-accessible definitions to the Risk summary
  metrics and contributor table's financial-modeling headers.
- [x] Add unit, integration, frontend, documentation, and architecture checks.
- [x] Run the complete local harness and browser-validate the critical journey.
- [x] Attach a configured Tiingo adjusted-close benchmark to reviewed daily returns and
  enable correctly gated benchmark-relative tear-sheet analytics.
- [x] Complete and validate the superseding paired benchmark report rails, tables, and
  supportable comparative charts under `quantstats-comparison-parity.md`.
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

## Acceptance criteria

- `make check` passes from a clean dependency install.
- The app boots with one command and displays a clearly labeled illustrative demo.
- Uploading the synthetic positions fixture creates a new portfolio.
- Uploading valid monthly history enables performance estimates.
- Invalid or absent history keeps performance unavailable.
- All risk targets are long-only, normalized, and include solver status.
- The interface is usable at desktop and mobile widths and prints cleanly.
- A valid aligned benchmark produces an atomic `Metric | Benchmark | Strategy` rail,
  paired shared-interval EOY rows, and supportable comparative charts; an invalid or absent
  alignment produces no partial comparison surface.
- Comparative rolling windows use observation-count labels, the benchmark never looks
  forward, Modified Dietz disclosures remain adjacent, and target-, trade-, exposure-,
  Sortino-, Omega-, Kelly-, and risk-of-ruin-dependent Performance outputs stay gated.
- Reviewed factor scores require fresh profiles covering 100% of positive value. Generated
  factors may show covered-holdings-only scores with exact missing weight and no band state.
  Both remain unlicensed proxy exposures rather than official z-scores, factor returns,
  expected returns, or factor-risk shares.
- Factor guardrail targets are long-only, normalized, satisfy all submitted caps, bands, core,
  and turnover constraints, and contain no plausible target when the solve fails.
- Automated factor compilation is an explicit snapshot-bound mutation; dashboard reads remain
  provider-free, incomplete or stale results never replace a valid model, and analysis-ready
  is distinct from completion-sleeve-dependent rebalance-ready.
- Passive-replica generation is an explicit daily-series-bound mutation. Selected weights are
  long-only, simple, trained before the holdout interval, and presented as research proxies;
  dashboard reads are provider-free and failed refreshes preserve the prior valid result.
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
  outside dashboard reads, preserve provider and proxy lineage, and keep governed factor
  returns plus the sourced risk-free series as separate future contracts.
- 2026-07-14: Supersede the initial strategy-only tear-sheet layout with paired benchmark
  chart and evidence rails when complete aligned proxy evidence exists. Preserve the
  existing no-lookahead alignment, fixed 4.00% risk-free assumption, Modified Dietz labels,
  observation-window names, and target/trade/exposure gates.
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
- 2026-07-15: Completed the deferred live security-history cache: 45 assets were reused and
  32 fetched, leaving zero historical exclusions and 100% modeled-value coverage across 77
  assets. Added a Risk-page resume action with typed aggregate progress; successful cached
  assets are not re-downloaded unless an operator explicitly sets `FORCE=1`.
- 2026-07-15: Completed the full-universe expansion in `risk-matrix.md`. Risk keeps its
  top-20 summary while `Show all 77` fetches the complete capital-ordered matrix on demand
  into a searchable, keyboard-navigable, two-dimensionally virtualized inspector. Live
  desktop and 390 px checks covered all 77 assets, focus restoration, internal scrolling,
  zero document overflow, and a clean console. `make check` passed with 85 Python tests and
  29 frontend tests.
- 2026-07-14: Completed the atomic paired analytics contract and report rails. `make check`
  passed with 68 Python and 16 frontend tests; synthetic browser checks at 1440 px and 390 px
  plus print-media inspection passed with no document overflow or console diagnostics.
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
- Governed point-in-time fundamentals, an external normalization universe, direct fund
  look-through, and completion sleeves; the public compiler remains portfolio-relative
- A sourced risk-free series for performance analytics; the public factor regression's RF is
  scoped only to its loading calculation
- Factor covariance and security-specific risk forecasts before factor-risk attribution
- Tiingo and downstream factor-data licensing and redistribution review before any public
  hosting or redistribution
- A provider-calculated return for the identical account and period before any
  provider-verified label is used; Balance-chart growth is not a return comparator
