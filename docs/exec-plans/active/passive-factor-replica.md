# Historical factor-loading passive replica

Status: Implemented
Started: 2026-07-15

## Outcome

Let a user build a simple passive reference portfolio from a governed catalog of standard
U.S. equity index ETF proxies, then compare its held-out behavior with the reviewed portfolio
return series and the configured broad-market benchmark.

The feature answers whether the portfolio's historical behavior and public factor loadings
could have been approximated with a small passive mix. It does not call residual performance
alpha, recommend a product, reconstruct historical holdings, or claim that today's
portfolio-relative factor scores are benchmark-centered.

## Product boundary

The first release is a **historical factor-loading replica**, not a custom index and not a
current-snapshot factor replica. It estimates the portfolio and every candidate over the same
historical return and public-factor interval, fits on an earlier training interval, freezes the
weights, and reports only later holdout behavior as validation.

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

- A complete cash-flow-reviewed daily portfolio series is required.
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
- Failed acquisition, insufficient common history, singular regressions, or an infeasible
  solve preserves the prior valid replica and persists a sanitized run issue.

## User experience

- Factors owns the entry point and the current factor-versus-historical-loading distinction.
- The action is `Build passive replica`; it is unavailable without reviewed daily returns.
- A durable run rail shows market-data, factor-alignment, fit, holdout-validation, and
  persistence stages. Reloading never starts provider work.
- A ready result remains visible on Factors with its frozen component weights and held-out
  portfolio/replica/SPY path; catalog eligibility stays separate from selected weights.
- Performance owns the deeper completed result: proxy weights, train/holdout dates,
  factor-loading differences, held-out cumulative paths, and diagnostic metrics.
- Performance Key Statistics adds a separately dated four-column holdout table for SPY, the
  passive replica, and the portfolio. It never mixes holdout and full-period statistics.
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
- [x] Add the Factors entry point and Performance comparison workspace.
- [x] Surface ready weights and the held-out path on Factors, and add the replica as a
  separately scoped second benchmark in Performance Key Statistics.
- [x] Update product, architecture, design, security, reliability, and current-plan docs.
- [x] Pass focused tests, `make check`, and desktop/narrow browser acceptance against a copied
  local database without writing to local main.

## Acceptance criteria

- A portfolio with at least 252 valid common intervals can create a ready replica using no
  more than five catalog proxies whose positive weights sum to one.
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
- Factors shows selected component weights and the held-out portfolio/replica/SPY time series.
- Performance Key Statistics compares SPY, the passive replica, and the portfolio only over
  the replica's explicitly dated holdout interval.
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

## Progress log

- 2026-07-15: Audited current daily-return, benchmark-cache, public-factor, SQLite, dashboard,
  Factors, and Performance seams. Confirmed the historical daily series and existing public
  FF5-plus-momentum source can support a same-window replica, while the current displayed
  scores cannot support a stable ETF match without external-universe calibration.
- 2026-07-15: Verified the catalog labels against current official State Street, iShares, and
  Vanguard product pages. The catalog stores only stable identity and exposure-purpose text,
  not live price, yield, rating, assets, or fee claims.
- 2026-07-15: Implemented the normalized cache, catalog, pure analytics, SQLite lifecycle,
  explicit APIs, Factors generation rail, and Performance holdout workspace. A live run on a
  copy of the local-main Joint database selected IWM 65.6% and MTUM 34.4% from 540 training
  observations, then reported 180 held-out observations through May 29, 2026. This is browser-
  acceptance evidence for the workflow, not an investment conclusion.
- 2026-07-15: `make check` passed with 152 Python and 47 frontend tests. Desktop and 390-pixel
  Playwright acceptance showed zero console errors or warnings and no horizontal document
  overflow. The original local-main database was never opened for writes.
- 2026-07-15: Added a Factors result workspace with frozen weights and the held-out path, plus
  same-window cumulative return, volatility, drawdown, and portfolio-correlation rows under
  Performance Key Statistics. Legacy stored replicas derive these rows without a refresh.
  `make check` passed with 152 Python and 48 frontend tests. Desktop and 390-pixel acceptance
  against a copy of the ready Joint database produced no console warnings or document overflow.

## Validation commands

```bash
uv run pytest tests/test_passive_replica.py tests/test_benchmarks.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/FactorPage.test.tsx \
  src/pages/PerformancePage.test.tsx
make check
```

Browser acceptance uses a copied local-main SQLite database. The local-main database and raw
customer inputs are never written by the worktree process.
