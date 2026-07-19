# Historical security covariance and correlation

Status: Completed
Started: 2026-07-14
Completed: 2026-07-14
Archived: 2026-07-19

## Outcome

Replace the Risk page's type-level covariance inputs with a governed historical model when
sufficient cached Tiingo adjusted-close history exists. For each supported positive-value
non-cash security, request up to five calendar years ending at the portfolio snapshot,
calculate simple daily adjusted-price returns on a shared observation calendar, estimate a
Ledoit-Wolf shrinkage covariance matrix, annualize it by 252 return periods, and derive the
correlation matrix from that same covariance estimate.

The historical model must remain inspectable rather than merely plausible: Risk shows the
provider, adjusted-return methodology, estimator, exact observation window, common return
count, shrinkage coefficient, modeled-value coverage, and every asset excluded by a data
gate. If fewer than two assets pass the common-history contract, the complete existing
`proxy_covariance_v1` model remains the explicit low-confidence fallback.

## Non-goals

- Reconstructing portfolio performance from security prices or current holdings
- Calling adjusted-price returns broker-verified account returns
- Pairwise deletion, forward-filling market prices, filling missing returns with zero, or
  emitting a potentially non-positive-semidefinite pairwise covariance matrix
- Blending historical and proxy rows into one matrix without a governed PSD contract
- Inferring ticker identity from names, CUSIPs, cost basis, or price similarity
- Hiding short histories, stale histories, provider failures, quota deferrals, cash, or
  unsupported holdings
- Fetching Tiingo from browser code or during dashboard GET requests
- Removing the proxy model; it remains the deterministic fallback when historical evidence
  cannot support a multi-asset estimate

## Data and analytical contract

- The backend reads `TIINGO_API_KEY`; the browser never receives it. Raw responses are
  validated and discarded. SQLite stores only normalized portfolio symbol, provider symbol,
  provider, price date, adjusted close, fetch status, and timestamps.
- Synchronization is cache-first and sequential. It runs at startup for one portfolio,
  after imports, through a portfolio-scoped refresh endpoint, or via the repository harness.
  A configurable per-run request budget protects provider quotas; a partial refresh is
  visible and can be resumed.
- The requested interval is the five calendar years ending at the snapshot date. Analytics
  ignores prices after that date, so an older snapshot never sees future observations.
- Cash is excluded because an equity/fund EOD price series is not an appropriate cash-return
  contract. Unsupported and non-positive holdings remain outside the model as today.
- Two assets must establish the standard core with at least 757 valid adjusted closes, a latest
  close within seven calendar days of the snapshot, and at least 757 exact shared price dates.
  A shorter-history asset may join only after that core passes, when it is at least 10% of total
  positive portfolio value, has at least 90% of the 757-price standard, and preserves at least
  85% of the core's exact shared dates. Every exception is typed and visible; there is still no
  look-ahead or imputation. The model retains the longest exact common span up to five years.
- The return matrix is ordered observations by assets. `LedoitWolf` estimates daily
  covariance; annual covariance is `daily_covariance * 252`. Correlation, volatility, risk
  contribution, portfolio volatility, and optimizer inputs all derive from the same annual
  estimate.
- Historically eligible weights are renormalized over that eligible universe. Coverage is
  eligible current value divided by total positive portfolio value. Excluded positions do
  not appear as zero rows and are not silently assigned proxy covariance inside the
  historical matrix.
- If fewer than two assets or 252 shared returns remain, analytics uses the whole proxy
  model and reports the historical gate failure in its limitations.

## Interface contract

Keep the existing accessible matrix table, exact numeric cells, local
Correlation/Covariance switch, sticky axes, arrow-key navigation, pair readout, 20-row
display cap, responsive internal scrolling, and print behavior. Change the heading and
evidence block dynamically:

- Historical state: `Historical correlation & covariance matrix`, provider, adjusted daily
  returns, date window, shared observation count, Ledoit-Wolf shrinkage, annualization, and
  modeled-value coverage.
- Proxy state: retain the current assumption label, zero historical observations, and the
  exact volatility/correlation priors.
- Exclusions: summarize the count beside the matrix and list symbol plus stable reason in
  the Risk evidence section. Display truncation still refers only to the 20-row presentation
  projection; omitted modeled assets remain in calculations.

## Milestones

- [x] Audit the existing Tiingo, cache, analytics, Risk API, matrix UI, and governing docs.
- [x] Lock the five-year, no-look-ahead, common-calendar, shrinkage, coverage, and fallback
  contract in this plan.
- [x] Add normalized per-security adjusted-close cache and resumable Tiingo synchronization.
- [x] Add typed security price series at the service-to-analytics boundary.
- [x] Add daily-return alignment, eligibility selection, Ledoit-Wolf estimation, annualized
  covariance, derived correlation, and whole-model proxy fallback.
- [x] Route the chosen covariance model into risk attribution and all three optimizers.
- [x] Update the Risk matrix/evidence interface and Data & Methodology explanation.
- [x] Add provider, persistence, estimator, fallback, API, and frontend regressions using
  only synthetic prices and portfolios.
- [x] Synchronize product, architecture, design, security, reliability, quality, and active
  V1 documentation.
- [x] Run `make check`, a privacy-safe Tiingo cache probe, and desktop/mobile/print/keyboard
  browser validation.

## Acceptance criteria

- Every provider-supported modeled non-cash security is cacheable for the requested
  five-calendar-year window, subject to the visible per-run request budget and provider
  availability.
- Dashboard GET requests perform no third-party calls and remain deterministic when Tiingo
  is down.
- Historical eligibility uses adjusted closes ending at the snapshot, exact shared dates, a
  757-price/756-return standard core, the governed material near-history exception when all
  three gates pass, and no price or return imputation.
- The emitted historical covariance matrix is finite, symmetric, positive semidefinite,
  annualized by 252, and identical to the matrix used for portfolio volatility, risk
  contribution, GMV, ERC, and HRP.
- Correlation is derived from the annual covariance matrix, is symmetric, has a unit
  diagonal, and remains bounded to numerical tolerance.
- Historical evidence exposes Tiingo, simple adjusted-close daily returns, Ledoit-Wolf,
  start/end dates, shared observations, shrinkage, coverage, and exclusions.
- Insufficient common history produces the complete labeled proxy fallback, never a silent
  mixture or empty plausible-looking historical matrix.
- API credentials and raw provider responses never enter SQLite, logs, API responses,
  browser code, committed fixtures, or test output.
- The Risk matrix remains usable at desktop and 390 px, in print, and by keyboard; color is
  supplementary and the console is clean.
- `make check` passes.

## Decision log

- 2026-07-18: Remove the redundant top-level covariance methodology callout from the
  Portfolio page. Keep model status, estimator, coverage, exclusions, and limitations in the
  decision strip, correlation/covariance matrix, and dedicated evidence section where users
  inspect them.
- 2026-07-18: Remove the compact matrix's repeated methodology footer. The matrix context
  retains display scope and selected-pair orientation, while the dedicated evidence section
  remains the single place for observation, estimator, date, and model-boundary details.
- 2026-07-14: Use simple daily returns from Tiingo `adjClose`, not current holdings, cost
  basis, account returns, or unadjusted prices.
- 2026-07-14: Use a maximum five-calendar-year request window and report exact observations
  rather than translating 252-return counts into calendar years.
- 2026-07-14: Use Ledoit-Wolf shrinkage instead of raw sample covariance to reduce estimator
  variance and preserve one positive-semidefinite covariance input across Risk and
  Rebalance.
- 2026-07-14: Select a capital-prioritized exact common-calendar subset. Do not use pairwise
  deletion or mix fallback rows into the historical matrix.
- 2026-07-14: Keep `proxy_covariance_v1` as an atomic fallback when a multi-asset historical
  estimate cannot pass its gates.
- 2026-07-14: Preserve the 20-asset display cap only as a UI projection; analytics and
  optimizers continue to use the complete eligible historical universe.
- 2026-07-15: Treat a user-triggered refresh as a resume operation: reuse completed cache
  entries, fetch missing entries, and retry failed entries. Full re-fetch remains an
  operator-only `FORCE=1` option so normal completion cannot consume quota on assets already
  cached.

## Progress log

- 2026-07-18: Removed the historical/proxy covariance callout above the Portfolio workspace
  and its dedicated styling; added a regression that keeps the banner absent while preserving
  historical matrix and evidence details.
- 2026-07-18: Removed the repeated provenance row beneath the compact correlation/covariance
  matrix and its responsive styling; kept compact truncation scope and full-screen keyboard
  guidance in their operational contexts.
- 2026-07-14: Added the five-year per-security cache, provider-symbol adapter, sequential
  quota-bounded synchronization, aggregate refresh response, portfolio-scoped endpoint, and
  `make security-history-sync` harness command. Dashboard reads remain cache-only.
- 2026-07-14: Added exact-calendar eligibility selection, simple adjusted-close returns,
  Ledoit-Wolf daily covariance, 252-period annualization, derived correlation, typed lineage
  and exclusions, and whole-model proxy fallback.
- 2026-07-14: Routed the selected covariance through volatility, risk contribution, the
  matrix projection, GMV, ERC, and HRP. Historically ineligible positions remain visible but
  outside the historical model, optimizers, and modeled shocks.
- 2026-07-14: Updated the Risk, Rebalance, Overview, and Data & Methodology labels so
  historical and proxy states cannot be confused. Historical evidence includes provider,
  estimator, dates, observations, annualization, shrinkage, coverage, and exclusions.
- 2026-07-14: `make check` passed with 81 Python tests and 26 frontend tests plus Ruff,
  TypeScript, ESLint, documentation, architecture, and production-build checks.
- 2026-07-14: A privacy-safe provider probe reused the existing mode-`0600` credential. A
  provider rate limit caused the synchronizer to stop early, disclose bounded aggregate
  status, and preserve the explicit proxy state.
- 2026-07-14: Browser-validated desktop, 390 px, print, covariance switching, arrow-key pair
  selection, internal matrix scrolling, evidence/exclusions, and a console with zero errors
  and zero warnings. At 390 px the document width matched the viewport while the 670 px
  matrix scrolled within a 339 px container.

- 2026-07-15: Resumed a copied private validation portfolio after quota reset. The
  synchronizer reused cached histories, fetched the remaining eligible histories, and restored
  a complete historical model without exposing symbols, counts, weights, or date ranges in
  tracked documentation.
- 2026-07-15: Added `Fetch missing history` beside Risk's exclusion list. The control calls
  the portfolio-scoped refresh endpoint, prevents duplicate requests, reports fetched,
  reused, failed, and deferred counts, and reloads the dashboard after completion.
- 2026-07-15: Browser-rehearsed provider-rate-limit feedback and a successful incremental
  resume against a temporary synthetic database and deterministic local provider. The
  successful path removed the relevant exclusion and restored complete modeled coverage. At
  narrow width the page did not overflow and the console had no diagnostics.

## Remaining external input

- Future missing or failed histories can be resumed from Risk or with
  `make security-history-sync PORTFOLIO_ID=<id>`.

## Validation commands

```bash
uv run pytest tests/test_security_history.py tests/test_risk.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run
make security-history-sync PORTFOLIO_ID=<local-portfolio-id>
make check
make dev
```
