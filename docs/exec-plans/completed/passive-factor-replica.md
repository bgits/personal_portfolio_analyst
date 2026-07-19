# Historical factor-loading passive replica

Status: Completed
Started: 2026-07-15
Completed: 2026-07-15
Archived: 2026-07-19

## Outcome

Let a user build a simple passive reference portfolio from a governed catalog of standard
U.S. equity index ETF proxies, then compare its held-out behavior with the reviewed portfolio
return series and the configured broad-market benchmark.

The feature answers whether the portfolio's historical behavior and public factor loadings
could have been approximated with a small passive mix. It also shows how the frozen mix would
have behaved across the complete comparable portfolio history, while keeping the in-sample
backcast visually and statistically distinct from the out-of-sample holdout. It does not call
residual performance alpha, recommend a product, reconstruct historical holdings, or claim
that today's portfolio-relative factor scores are benchmark-centered.

## Product boundary

The first release is a **historical factor-loading replica**, not a custom index and not a
current-snapshot factor replica. It estimates the portfolio and every candidate over the same
historical return and public-factor interval, fits on an earlier training interval, freezes the
weights, and reports only later holdout behavior as validation. Eligible inputs are a complete
cash-flow-reviewed series or the explicitly typed hypothetical historical demo series.

The current Factors scores remain a separate cross-sectional snapshot. They are robustly
normalized over the covered holdings in the current portfolio and therefore cannot be matched
directly to candidate ETFs without a versioned external reference universe.

## Governed catalog

Catalog `us_equity_index_proxies_v1` contains eight labeled research proxies:

- `SPY`: U.S. large-cap broad market
- `IWM`: U.S. small-cap broad market
- `IVE`: U.S. large-cap value
- `IVW`: U.S. large-cap growth
- `QUAL`: U.S. quality factor
- `MTUM`: U.S. momentum factor
- `USMV`: U.S. minimum-volatility factor
- `VYM`: U.S. high-dividend equity

The catalog is versioned code, not provider discovery and not a recommendation list. Each row
identifies the fund sponsor, tracked exposure, and official product URL. Results retain the
catalog version and all selected proxy labels.

## Evidence and model rules

- A complete cash-flow-reviewed daily portfolio series is required for investor accounts. The
  fixed observed-price demo may use its `hypothetical_historical` series without claiming account
  evidence.
- Candidate adjusted closes come from the backend Tiingo adapter and are stored only as
  normalized provider, symbol, date, adjusted close, and fetch time.
- The adjusted-close cache is cache-first and quota-aware. A fresh complete symbol range
  causes no upstream call; stale or incomplete symbols refresh sequentially.
- Portfolio returns are compounded between common public-factor observation dates so weekend
  valuation rows do not create a false interval mismatch.
- The public design is Kenneth R. French daily market excess, SMB, HML, RMW, CMA, and momentum.
  CMA is labeled `Investment`, never growth. Portfolio and candidate excess returns use the
  same daily risk-free observation.
- At least 252 common factor intervals are required. The earliest 75% form the training set;
  the latest 25% form a holdout of at least 63 observations.
- Every training regression requires a finite, full-rank design. No look-ahead factor or price
  observation may enter either interval.
- Candidate selection enumerates deterministic subsets up to five proxies. Selected weights
  are long-only, sum to one, and must be at least 5% each. The objective combines loading
  distance, normalized training tracking error, and an explicit simplicity penalty.
- The chosen weights are frozen before holdout metrics are calculated. Holdout correlation,
  R-squared, annualized tracking error, geometric residual return, and cumulative paths are
  descriptive validation, not expected performance.
- Public factors determine the fit boundary but do not truncate performance tracking. After
  weights are frozen, comparable portfolio and selected-proxy adjusted returns extend the
  holdout through the reviewed portfolio end date without requiring later factor observations.
- The full-history replica is a constant-weight, daily-rebalanced synthetic return path. Its
  pre-freeze segment is an in-sample backcast because the fitted weights use that interval;
  only the later segment is independent holdout evidence.
- Failed acquisition, insufficient common history, singular regressions, or an infeasible
  solve preserves the prior valid replica and persists a sanitized run issue.

## User experience

- Reviewed onboarding and updates automatically start the initial eligible run. Passive
  comparison owns the detailed entry point and states the current factor-versus-historical-
  loading distinction.
- The completed action is `Refit passive replica`. A fallback `Build passive replica` action
  remains when no automatic run exists, and either action is unavailable without sufficient
  reviewed daily returns.
- A durable run rail shows market-data, factor-alignment, fit, holdout-validation, and
  persistence stages. Reloading never starts provider work.
- A ready result remains visible on Passive comparison with its frozen component weights and a complete
  portfolio/replica/SPY path. The replica changes from muted dashed backcast to solid holdout
  at a labeled freeze boundary; a holdout-only control restores the rebased validation view.
  Catalog eligibility stays separate from selected weights.
- Performance owns the deeper completed result: proxy weights, train/holdout dates,
  factor-loading differences, held-out cumulative paths, and diagnostic metrics.
- Performance Key Statistics adds the replica as a third peer beside SPY and the portfolio
  over the complete comparable interval. The table labels this as mixed-scope history because
  it combines an in-sample backcast with later holdout behavior. A separately dated holdout
  table retains the independent validation statistics.
- The existing SPY benchmark remains the broad-market comparison. The replica is a second,
  purpose-built reference and never silently replaces SPY.
- Every result says ETF proxies are research instruments, not product recommendations or
  executable trades. Residual return is not labeled alpha.

## Non-goals

- Matching today's portfolio-relative factor z-scores to ETFs
- Reconstructing historical positions or trades from current holdings
- Dynamic rebalancing, walk-forward index maintenance, or an investable index rulebook
- Shorting, leverage, derivatives, expected returns, maximum Sharpe, or trade execution
- Fund recommendation, tax, fee, spread, or lot-aware replacement analysis
- Calling an ETF return the exact return of its underlying index
- Factor-risk attribution, licensed MSCI Barra output, or security-specific risk forecasts
- Public hosting before provider, index-name, and derived-data licensing review

## Milestones

- [x] Confirm the current factor scores are portfolio-relative and the existing paired
  benchmark report is the correct comparison seam.
- [x] Add typed replica, factor-loading, diagnostics, point, and durable run contracts.
- [x] Generalize the normalized adjusted-close cache for benchmark and replica symbols.
- [x] Add the governed proxy catalog and official source lineage.
- [x] Implement identical-interval factor alignment, train/holdout regression, deterministic
  subset selection, constrained weights, and post-solve validation.
- [x] Persist ready replicas atomically and preserve them across failed refreshes.
- [x] Add explicit generation and polling APIs with snapshot and daily-series fingerprints.
- [x] Add the Passive comparison entry point and Performance comparison workspace.
- [x] Surface ready weights and the held-out path on Passive comparison, and add the replica as a
  separately scoped second benchmark in Performance Key Statistics.
- [x] Decouple the frozen performance path from factor-source end dates and extend it through
  the reviewed portfolio end date using selected proxy adjusted prices.
- [x] Persist complete-history points, full-period metric rows, phase lineage, and the explicit
  constant-weight daily-rebalanced convention without breaking stored V1 replicas.
- [x] Replace holdout-only charts on Passive comparison and Performance with a full-history default,
  visible freeze boundary, differentiated backcast/holdout treatments, and holdout-only view.
- [x] Add the passive replica as the third full-period Key Statistics series while preserving
  the separately dated holdout validation table.
- [x] Add one continuous `Replica index` line to the complete-period cumulative, log-wealth,
  and matched-risk charts, with a selector for SPY or replica-index volatility matching.
- [x] Derive the replica-volatility-matched account path in memory for stored V2 full-path
  replicas, so the selector appears without a refit or provider request.
- [x] Add analytics, API-contract, UI, and legacy-state tests; pass `make check` and browser
  acceptance against a copied local database.
- [x] Update product, architecture, design, security, reliability, and current-plan docs.
- [x] Pass focused tests, `make check`, and desktop/narrow browser acceptance against a copied
  local database without writing to local main.

## Acceptance criteria

- A portfolio with at least 252 valid common intervals can create a ready replica using no
  more than five catalog proxies whose positive weights sum to one.
- An eligible illustrative portfolio automatically prepares and persists the same model during
  startup, and repeated startups skip a fingerprint-current ready result.
- A fresh complete adjusted-close cache causes zero repeated Tiingo calls for the same run.
- Concurrent duplicate generation requests return one active run and do not fan out provider
  calls.
- The training interval precedes the holdout interval and no holdout observation affects
  candidate selection or weights.
- Factor rows show portfolio loading, replica loading, and signed difference for Market, Size,
  Value, Profitability, Investment, and Momentum.
- Holdout diagnostics use only the frozen replica and label residual return, tracking error,
  correlation, and R-squared accurately.
- Missing daily evidence, provider configuration, candidate coverage, factor coverage, or
  solver feasibility produces a visible sanitized blocker and no fabricated result.
- A failed refresh leaves the prior valid replica visible with a prior-result-preserved state.
- Dashboard GET requests are cache-only and never contact Tiingo or the public factor source.
- A previously stored ready replica can derive held-out comparison statistics from its stored
  cumulative paths on read; it does not require a rebuild or provider call.
- A previously stored full-path replica can derive the portfolio-to-replica volatility-matched
  path on read; the matched-risk selector appears without a refit, provider call, or database
  mutation.
- Passive comparison shows selected component weights and the complete portfolio/replica/SPY time series,
  with a labeled freeze boundary and an optional holdout-only view.
- Performance Key Statistics compares SPY, the passive replica, and the portfolio over one
  explicitly dated complete comparable interval and labels the replica's pre-freeze portion
  as in-sample backcast. The holdout-only table remains separately dated and scoped.
- The Growth charts show one continuous `Replica index` path without phase styling. The
  matched-risk chart defaults to SPY and lets the user instead match portfolio volatility to
  the replica index; both reference paths remain unscaled in either mode.
- The interface remains usable at 390 pixels, produces no console errors, and prints the
  methodology and non-recommendation boundary.

## Decision log

- 2026-07-15: Build historical factor-loading replication before current-snapshot matching.
  Comparable historical loadings exist today; comparable external-universe z-scores do not.
- 2026-07-15: Use ETF total-return proxies rather than calling index levels investable. Preserve
  the distinction between an ETF proxy and its tracked index.
- 2026-07-15: Keep SPY as the configured broad benchmark. A passive replica is a separate
  fitted comparator and does not replace the primary benchmark contract.
- 2026-07-15: Use a small versioned U.S. equity catalog and a hard five-proxy maximum. Product
  selection remains governed code rather than request-time discovery.
- 2026-07-15: Require a chronological holdout and call unexplained behavior residual, not alpha.
- 2026-07-15: Persist normalized adjusted closes, model outputs, and sanitized lifecycle state;
  discard raw Tiingo and public-factor payloads.
- 2026-07-15: Treat the replica as a second benchmark only inside an explicitly dated holdout
  comparison. Keep the full-period SPY-versus-portfolio table intact.
- 2026-07-15: Supersede the holdout-only display decision after user review. Show the complete
  comparable path for performance tracking, but encode the freeze boundary in line treatment
  and copy so the backcast cannot be mistaken for validation.
- 2026-07-15: Let factor evidence select and freeze weights; do not require factor observations
  after the freeze merely to track the already-selected ETF mix.
- 2026-07-15: Define the replica path as a constant-weight daily-rebalanced synthetic mix.
  This is reproducible from adjusted returns but is not a buy-and-hold portfolio, custom index,
  recommendation, or net-of-cost implementation.
- 2026-07-15: Keep phase styling in the dedicated replica workspace, but use one continuous
  `Replica index` line in general Growth charts. Let the user choose SPY or the replica index
  as the ex-post volatility target while leaving both reference paths unchanged. Version the
  added portfolio-to-replica matched path as formula `ff6_frozen_path_v3` for newly generated
  results; older V2 full-path results derive the same diagnostic in memory on read.
- 2026-07-17: Move generation, durable run status, selected weights, and the phase-aware result
  out of Factors and into the existing dedicated Passive comparison destination. Keep Factors
  focused on current cross-sectional style characteristics.
- 2026-07-19: Extend eligibility to the explicitly labeled hypothetical historical demo and
  prepare that result automatically at startup. Keep ordinary portfolios cash-flow-reviewed and
  keep all dashboard reads cache-only.
- 2026-07-19: Resolve hypothetical historical daily returns per seeded demo scenario so multiple
  demo accounts prepare independent, fingerprint-bound replicas rather than sharing one global
  return path.

## Progress log

- 2026-07-15: Audited current daily-return, benchmark-cache, public-factor, SQLite, dashboard,
  Factors, and Performance seams. Confirmed the historical daily series and existing public
  FF5-plus-momentum source can support a same-window replica, while the current displayed
  scores cannot support a stable ETF match without external-universe calibration.
- 2026-07-15: Verified the catalog labels against current official State Street, iShares, and
  Vanguard product pages. The catalog stores only stable identity and exposure-purpose text,
  not live price, yield, rating, assets, or fee claims.
- 2026-07-15: Implemented the normalized cache, catalog, pure analytics, SQLite lifecycle,
  explicit APIs, Factors generation rail, and Performance holdout workspace. A run against a
  copied private validation database selected a governed proxy mix and produced a complete
  chronological holdout. This is workflow acceptance evidence, not an investment conclusion.
- 2026-07-15: `make check` passed with 152 Python and 47 frontend tests. Desktop and 390-pixel
  Playwright acceptance showed zero console errors or warnings and no horizontal document
  overflow. The original local-main database was never opened for writes.
- 2026-07-15: Added a Factors result workspace with frozen weights and the held-out path, plus
  same-window cumulative return, volatility, drawdown, and portfolio-correlation rows under
  Performance Key Statistics. Legacy stored replicas derive these rows without a refresh.
  `make check` passed with 152 Python and 48 frontend tests. Desktop and 390-pixel acceptance
  against a copied private validation database produced no console warnings or document
  overflow.
- 2026-07-15: Began the full-history extension after reviewing a private validation result. The
  acquisition seam already caches every catalog proxy through the portfolio end date; the
  truncation occurs in analytics because performance intervals are currently coupled to the
  public-factor dates used for fitting.
- 2026-07-15: Completed the full-history extension. Factor observations now select and freeze
  weights while cached adjusted-price returns carry the synthetic comparator through the
  reviewed portfolio end date. Stored V1 replicas remain readable and fall back to their
  original holdout-only presentation until the user explicitly refits them.
- 2026-07-15: `make check` passed with 154 Python and 48 frontend tests plus the production
  build. Browser acceptance against a copied private validation database retained the governed
  proxy mix, extended independent holdout evidence through the reviewed series, and displayed
  the complete comparable path. Desktop and narrow checks produced no console diagnostics or
  horizontal document overflow. The original local database was never opened for writes.
- 2026-07-15: Added the continuous `Replica index` to all three Growth paths and the
  SPY/Replica index matched-volatility selector. `make check` passed with 154 Python and 50
  frontend tests. Acceptance against a copied private validation database verified both
  selector states, all three legends, the backend-computed replica-volatility target, no
  narrow-screen overflow, and no console diagnostics. The copied database and browser
  artifacts were removed after validation.
- 2026-07-15: Closed the stored-V2 compatibility gap that could hide the matched-volatility
  selector until a refit. Dashboard reads now derive the missing account-to-replica path from
  the persisted complete cumulative series without provider access or a database write.
  `make check` passed with 156 Python and 50 frontend tests. Live acceptance against the
  existing `ff6_frozen_path_v2` Joint result verified both selector states, unchanged SPY and
  replica reference paths, zero console errors or warnings, and no 390-pixel overflow.
- 2026-07-17: Moved the passive-replica builder and result workflow from Factors to the
  portfolio-scoped Passive comparison page, retaining the same durable compilation and
  historical evidence gates.
- 2026-07-19: Reused the existing compiler for the observed-price demo, including six-factor fit,
  frozen weights, chronological holdout, durable persistence, and shared Performance projection.
  Complete fixed candidate ranges can run cache-only without weakening missing-row gates.

## Validation commands

```bash
uv run pytest tests/test_passive_replica.py tests/test_benchmarks.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/PassiveComparisonPage.test.tsx \
  src/pages/PerformancePage.test.tsx \
  src/components/performance/TearSheetCharts.test.tsx
make check
```

Browser acceptance uses a copied local-main SQLite database. The local-main database and raw
customer inputs are never written by the worktree process.
