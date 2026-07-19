# User-configurable benchmark stress

Status: Completed
Started: 2026-07-18
Completed: 2026-07-18

## Outcome

Make Snapshot Stress answer a benchmark-relative downside question directly: if the configured
broad-market ETF proxy falls by a user-supplied percentage, what linear response does the current
portfolio's observed holding-level benchmark sensitivity imply?

The result leads with estimated portfolio percentage and dollar impact, ending value, and the
difference versus the benchmark shock. It explains the estimate with current-weighted holding
betas, exact evidence coverage, observation counts, exclusions, unchanged capital, and the largest
modeled loss drivers. The existing fixed position shocks remain available as secondary
concentration assumptions.

## Non-goals

- Forecasting the probability, timing, path, duration, or recovery of a market crash
- Calling the result expected loss, VaR, CVaR, a confidence interval, or a worst-case bound
- Replaying a named historical drawdown or claiming that a daily beta estimate reproduces a
  multi-week peak-to-trough episode
- Using account-level historical beta to describe a current holdings mix
- Inferring benchmark sensitivity from the proxy covariance matrix or security-type priors
- Filling missing security histories, unsupported holdings, options, or private assets with an
  invented beta
- Persisting user shocks or results, contacting a provider from the scenario request, recommending
  a trade, or executing an allocation change

## Evidence and constraints

- The current fixed scenarios in `analysis/risk.py` apply one shock directly to selected current
  market values and are deliberately independent of covariance and benchmark evidence.
- Governed security history already provides up to five years of normalized adjusted closes for
  supported positive-value non-cash holdings.
- The shared market cache can contain the configured benchmark's adjusted closes from benchmark
  synchronization or automatic factor preparation. Dashboard and scenario reads remain cache-only.
- Existing public-factor preparation estimates beta with an intercept from the latest 126 to 252
  identical daily security and SPY return intervals. Benchmark stress will use the same observation
  and freshness principles in a dedicated analytics module rather than depend on factor-score
  availability or browser calculations.
- The selected risk covariance contains holdings only. It cannot condition a scenario on the
  benchmark without a separate benchmark return series.
- The configured ETF is a total-return proxy, not the exact return of an index and not a guarantee
  that it is the uniquely appropriate benchmark for the portfolio.
- A prominent portfolio result requires beta coverage of at least 90% of positive non-cash value.
  Cash is intentionally unchanged. Other missing value remains explicit and is not shocked.

## Analytical contract

For each supported positive-value non-cash holding with fresh benchmark and security history:

1. Build simple adjusted-close returns on exact matching daily intervals.
2. Use the latest at most 252 matching intervals and require at least 126.
3. Estimate `security_return = intercept + beta * benchmark_return` by least squares.
4. Reject degenerate benchmark variance, non-finite results, and absolute beta above the governed
   bound of 5 rather than clipping the evidence.
5. Apply `estimated_holding_return = beta * requested_benchmark_shock`, floored at -100% because a
   long position cannot lose more than its current value.
6. Aggregate current-value impacts over total positive portfolio value. Cash and excluded holdings
   remain unchanged. Portfolio beta uses the same total-positive-value denominator.

The request accepts a benchmark decline from -1% through -60%. The default dashboard projection is
-30%. `relative_impact` is estimated portfolio impact minus benchmark shock, so a positive value is
a modeled cushion and a negative value is additional modeled downside.

Availability gates distinguish ready, partial coverage, insufficient coverage, missing benchmark,
no non-cash capital, and invalid portfolio states. Available partial results still disclose every
excluded holding and the capital left unchanged.

## Interaction and presentation contract

- The benchmark control is the primary stress interaction, with 10%, 20%, 30%, and 40% presets plus
  a numeric percentage input.
- Preset selection requests a fresh backend result immediately. Valid typed input is debounced and
  stale requests are aborted.
- The result displays the benchmark shock, estimated portfolio impact, relative cushion or added
  downside, dollar impact, ending value, portfolio beta, beta coverage, and unchanged capital.
- A compact driver ledger ranks holding-level dollar impacts and exposes beta and modeled return.
- Loading keeps the last settled result visible. Request failure is adjacent and never replaces it
  with browser arithmetic.
- Labels say `estimated response`, `linear sensitivity`, `ETF proxy`, and `current holdings`.
  Forecast, expected, likely, probability, historical replay, exact index, and worst-case labels are
  prohibited.
- The existing three fixed scenarios remain under a secondary `Position shocks` disclosure.

## Milestones

- [x] Audit current stress arithmetic, historical-price inputs, beta evidence, cache boundaries,
  API interaction patterns, responsive styling, and governing product rules.
- [x] Create this execution plan and cross-link it from the active V1 plan.
- [x] Add typed benchmark-stress request, result, holding-driver, exclusion, and availability models.
- [x] Implement deterministic current-holdings beta estimation, coverage gates, loss floors, and
  aggregation in `packages/analytics`.
- [x] Attach a default -30% result to the dashboard and expose a cache-only request-scoped API.
- [x] Rebuild Snapshot Stress around the benchmark input and driver explanation while retaining the
  fixed position shocks as a secondary comparison.
- [x] Add analytics, API, frontend interaction, unavailable-state, accessibility, responsive, and
  regression coverage.
- [x] Update product, reliability, security, design, methodology, and active-plan documentation.
- [x] Run `make check`, browser-validate desktop and mobile behavior, and complete this plan.

## Acceptance criteria

- The same current holdings, security prices, benchmark prices, and shock always produce the same
  typed result in analytics, the dashboard default, and the request-scoped endpoint.
- A -30% benchmark shock with a beta of 1.2 produces a -36% modeled holding return before the
  long-position loss floor; cash and excluded holdings have no assigned beta or shock.
- Available results cover at least 90% of positive non-cash value and expose both non-cash beta
  coverage and total portfolio modeled weight.
- Missing or stale histories, too few matching observations, degenerate benchmark variance,
  unsupported holdings, and out-of-bound beta estimates remain explicit exclusions.
- React performs no beta, holding-return, dollar-impact, ending-value, or relative-impact math.
- User input outside 1% to 60% is rejected on both the browser and API boundaries.
- Rapid valid edits cannot let an older response overwrite the latest request.
- The interface remains usable at 390 px, keyboard focus is visible, settled results survive print,
  and no document-level horizontal overflow is introduced.
- The current fixed position shocks and their arithmetic remain unchanged.
- All committed financial fixtures remain synthetic and `make check` passes.

## Progress log

- 2026-07-18: Traced fixed shocks through analytics, dashboard serialization, React selection, and
  tests; confirmed that they do not use covariance or benchmark history.
- 2026-07-18: Confirmed that normalized holding history, shared benchmark cache rows, and an existing
  126-to-252-observation SPY beta implementation provide the necessary evidence without provider
  access during a scenario request.
- 2026-07-18: Chose a dedicated current-holdings beta calculation rather than account-level beta or
  factor-score reuse so the Risk feature owns its evidence and does not confuse normalized factor
  scores with raw market sensitivity.
- 2026-07-18: Implemented the typed analytics, default dashboard result, cache-only scenario API,
  responsive benchmark-first interface, holding driver ledger, explicit exclusions, and secondary
  fixed position shocks.
- 2026-07-18: Browser-validated preset and arbitrary input updates at desktop and 390 px mobile
  widths with no console errors or horizontal overflow. `make check` passed with 264 Python tests,
  152 frontend tests, production build, and real-browser smoke coverage.
- 2026-07-18: Fixed same-revision dashboard refreshes resetting a user-entered shock to the
  default 30%. User-edited scenario state now survives background refreshes, while a new portfolio
  revision resets the panel to that revision's backend default. Regression coverage raises the
  frontend suite to 153 tests, and `make check` passes.

## Decision log

- 2026-07-18: Lead Snapshot Stress with a user-configurable benchmark decline because it connects
  directly to the product's benchmark-relative decision goal; preserve fixed holding shocks as
  secondary concentration diagnostics.
- 2026-07-18: Require 90% positive non-cash beta coverage for an aggregate result. Missing capital
  remains unchanged only as an explicit scenario assumption, never as an inferred zero beta.
- 2026-07-18: Define the feature as a one-step linear sensitivity estimate. Historical episode
  replay and downside-regime calibration are separate possible releases.
- 2026-07-18: Treat the user's selected shock and settled scenario result as local interaction
  state for the lifetime of a portfolio revision. Background dashboard payloads may refresh the
  initial default but cannot overwrite an explicit user edit.
