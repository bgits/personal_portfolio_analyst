# Reliability and analytical guardrails

## Data gates

- Snapshot metrics require a positive, reconciled portfolio value.
- Duplicate symbols are explicitly aggregated and reported.
- Missing cost basis is unknown, never zero.
- An unvalued nine-character CUSIP-like position may be excluded under the temporary V1
  policy only when the exclusion is disclosed; its value is not inferred or recorded as zero.
  Other unvalued symbol-like positions remain blocking.
- Unsupported holdings remain visible and are excluded with a reason.
- Performance estimates require contiguous period inputs and positive denominators.
- Daily return histories require unique positive daily values, explicit completion of
  external-flow review, date-aligned flows, and positive flow-adjusted denominators.
- `needs_review` activity blocks the complete daily series and all derived metrics.
- Raw Fidelity activity is classified conservatively at the ingestion boundary. Transfers,
  journals, deliveries, adjustments, ambiguous distributions, sign mismatches, and
  symbol-bearing cash phrases require an explicit per-candidate resolution; a blanket
  coverage checkbox cannot resolve them.
- Verified TWR is reserved for provider-calculated returns or valuations around
  external cash flows.
- Reviewed-evidence imports are atomic: no portfolio is created unless every positions and
  reviewed cash-flow CSV plus the prepared CSV or pasted BalanceHistory response parses
  successfully, the activity review is explicitly confirmed, and the complete daily series
  is available.
- Benchmark alignment requires a positive, unique adjusted close on or before every
  portfolio valuation date. It never looks forward, rejects as-of gaps greater than four
  calendar days, and fails the whole benchmark capability instead of emitting partial
  relative metrics.

## Model labels

- The current covariance model is `proxy_covariance_v1`.
- Risk contribution and optimization results are modeled, not historical.
- The monthly history engine reports `Modified Dietz estimate`, never TWR.
- Daily no-flow intervals report `daily valuation`; date-only external-flow intervals
  report `modified_dietz_estimate`, never exact TWR.
- Annualized volatility and maximum drawdown are emitted only for an available complete
  daily series. Annualized volatility requires at least 20 daily return observations in
  both the daily-series summary and tear sheet.
- The strategy tear sheet is derived only from a complete reviewed daily series. CAGR and
  trailing-period metrics require explicit minimum calendar coverage; shorter histories
  remain unavailable instead of being mislabeled as multi-year results.
- Sharpe-family metrics use an explicit fixed 4.00% annual effective risk-free assumption,
  geometrically converted to 252 daily return periods. It is labeled as an assumption, not
  sourced market data. Sharpe requires 20 return observations; latest rolling Sharpe
  requires 252. Probabilistic Sharpe compares periodic Sharpe against zero and uses the
  sample-length, skew, and kurtosis adjustment under an IID approximation.
- Sortino- and Omega-family metrics require a separate typed minimum-acceptable-return or
  threshold contract with explicit units and conversion rules. Benchmark return and
  geometric active return use every aligned interval. Alpha, beta, correlation, R-squared,
  information ratio, and Treynor require 20 aligned observations; latest rolling beta
  requires 252. Alpha and Treynor retain the disclosed fixed 4.00% risk-free assumption.
- The configured Tiingo benchmark is a dividend- and split-adjusted ETF total-return proxy,
  not the exact return of an index and not a claim that the proxy is uniquely appropriate
  for the portfolio.
- Positive-period rates, streaks, payoff ratios, and profit factors describe return
  observations, not trades. Time in market is not derived from account values.
- First and final calendar periods remain conservatively partial in V1 because no market-
  calendar completeness contract exists; they are shown but excluded from complete-period
  distributions and averages.
- Maximum-Sharpe and expected-return optimization are outside V1.

## Solver behavior

- Results include solver success and the assumptions used.
- Targets must be long-only, sum to one, and respect destination caps.
- Transition portfolios report one-way turnover.
- Failed solvers do not silently fall back to plausible-looking weights.

## Operational behavior

- SQLite writes are short and centralized in the API process.
- Health checks do not mutate state.
- The illustrative demo is idempotently seeded only when the database is empty.
- Every imported portfolio receives a stable identifier and source label.
- Codex-led imports are recalculated at the API boundary rather than trusting a precomputed
  return file.
- Tiingo refresh runs at startup, after reviewed imports, or through an explicit mutation.
  Dashboard GET requests never call the provider. Provider, credential, quota, payload, and
  coverage failures leave the benchmark unavailable without blocking the dashboard.
