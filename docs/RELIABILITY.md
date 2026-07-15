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
- The paired benchmark report is atomic. Its metric rail, calendar table, and comparative
  charts all use the validated aligned return pair and shared report interval; provider-cache
  availability alone cannot enable any comparison surface.
- Historical security risk requests at most five calendar years ending at the snapshot and
  never consumes a later cached price. A security needs 253 positive unique adjusted closes,
  a latest close within seven calendar days, and exact shared dates with the selected
  capital-prioritized universe. Prices and returns are never forward-filled or zero-filled.
- Per-security Tiingo synchronization is sequential, cache-first, and request-budgeted.
  Provider, credential, symbol, quota, payload, and partial-refresh failures do not block the
  dashboard; they remain visible through proxy fallback evidence and asset exclusions.
- User-triggered security-history refreshes resume missing entries and retry failures while
  reusing successful cache entries. Re-fetching successful entries requires the explicit
  operator `FORCE=1` flag; the browser action cannot accidentally spend quota on a complete
  cache.

## Model labels

- The preferred covariance model is `historical_shrinkage_v1`; `proxy_covariance_v1` is the
  atomic fallback when fewer than two non-cash assets have 253 exact shared price dates.
- Historical security returns are simple returns from Tiingo split- and dividend-adjusted
  closes. They are market-price returns, not broker-verified account returns.
- Ledoit-Wolf estimates daily covariance over one observations-by-assets matrix. Covariance
  is annualized by 252 return periods; correlation, volatility, risk contribution, portfolio
  volatility, GMV, ERC, and HRP all derive from that exact annual matrix.
- Risk's correlation and covariance matrix is a presentation projection of the exact
  historical or proxy arrays used by portfolio risk and every optimizer. Correlation is
  unitless; covariance is annual decimal-return covariance, and its diagonal is annual
  variance.
- The primary labeled matrix contains at most the 20 largest modeled positions by descending
  modeled capital share with stable ties. It reports total modeled assets and the represented
  share of modeled capital. Smaller modeled positions remain in all calculations, while
  unsupported holdings remain excluded rather than appearing as zero-valued rows.
- The complete capital-ordered matrix is projected on demand from the same selected model.
  The browser virtualizes both dimensions instead of mounting every pair cell; search and
  keyboard movement change only inspection state and never recompute or mutate covariance.
- Historical evidence exposes provider, estimator, exact return dates/observations,
  annualization, shrinkage, observed/assumed inputs, limitations, and per-asset exclusions.
  It is medium confidence, not a probability score. Proxy fallback remains low confidence
  with zero historical security-return observations and its exact priors.
- Historically ineligible assets are excluded from the historical covariance and optimizer
  universe rather than mixed with proxy rows. They also remain unshocked by scenarios tied
  to that modeled universe. Weights renormalize over eligible current value, and coverage
  remains eligible value divided by total positive portfolio value.
- Security-type casing and surrounding whitespace are normalized before same-type
  correlation comparison, so equivalent values such as `Stock` and `stock` receive the same
  35% assumption.
- Position risk share is the position's contribution to modeled portfolio variance. Its
  primary capital comparator is `modeled_capital_share`, renormalized over the modeled
  universe so both shares use a like-for-like denominator. Positive-value portfolio share
  remains a separate coverage value; neither comparison is a probability or expected loss.
- `risk_share_delta` is `risk_contribution - modeled_capital_share`.
  `weighted_average_correlation` excludes the position's self-correlation and renormalizes
  the remaining modeled capital weights. Modeled diversification benefit is
  `1 - modeled portfolio volatility / weighted average volatility prior`; it is an
  assumption-based comparison with perfect co-movement, not an observed benefit.
- The current-snapshot scenarios remain independent of the selected covariance estimator
  and contain exactly three instantaneous assumptions:
  `largest_position_down_30` applies -30% to the largest modeled positive-value non-cash
  holding, `top_three_down_20` applies -20% to the largest up to three, and
  `modeled_non_cash_down_15` applies -15% to all modeled positive-value non-cash holdings.
- Shock percentage impact is `sum(current market value * assigned shock) / total positive
  portfolio value`; dollar impact is the numerator. Unsupported positive-value holdings are
  unshocked but remain in the denominator, and cash is unshocked. Each scenario projects
  `key`, `label`, `kind`, `shock`, `affected_symbols`, `affected_weight`,
  `portfolio_impact`, `value_impact`, `ending_value`, and `detail`; `ending_value` is total
  positive portfolio value plus `value_impact`.
- Deterministic shocks have no separate availability state. They are attached only when
  proxy risk is available and at least one modeled non-cash holding exists; otherwise the
  scenario list is empty. They never imply a forecast, probability, confidence interval,
  VaR, worst-case bound, or trade instruction.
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
- Comparative rolling beta uses explicit 126- and 252-observation windows. Comparative
  rolling sample volatility and rolling Sharpe use 126 observations and the existing
  252-period annualization convention; labels never translate those counts into calendar
  months or years without a governed exchange-session calendar.
- Volatility-matched growth is an ex-post diagnostic. It scales each aligned strategy return
  by `benchmark sample volatility / strategy sample volatility`, leaves benchmark returns
  unchanged, and is unavailable for insufficient or constant histories. The log-growth view
  uses a positive wealth index on a true log axis.
- Cumulative daily active return is the arithmetic sum of aligned `strategy - benchmark`
  daily returns. Monthly active return is the geometric wealth ratio
  `(1 + strategy) / (1 + benchmark) - 1`; neither is substituted for the existing full-
  interval geometric active-return metric.
- Paired calendar-year rows use only the shared report interval, visibly mark partial years,
  and emit a multiplier only when it is finite. Shared-bin monthly comparisons exclude the
  conservatively partial first and final months.
- The configured Tiingo benchmark is a dividend- and split-adjusted ETF total-return proxy,
  not the exact return of an index and not a claim that the proxy is uniquely appropriate
  for the portfolio.
- Positive-period rates, streaks, payoff ratios, and profit factors describe return
  observations, not trades. Time in market is not derived from account values.
- Strategy drawdown-period highlighting ranks the five deepest episodes. It is not relabeled
  from a duration-ranked list; ongoing episodes retain their unrecovered status.
- First and final calendar periods remain conservatively partial in V1 because no market-
  calendar completeness contract exists; they are shown but excluded from complete-period
  distributions and averages.
- Sortino, Omega, rolling Sortino, time in market, Kelly, risk of ruin, and other target-,
  exposure-, or trade-dependent outputs remain unavailable until their typed evidence
  contracts exist.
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
- Tiingo benchmark and security-history refreshes run at lifecycle mutation points or
  through explicit mutations. Dashboard GET requests never call the provider. Provider,
  credential, quota, payload, and coverage failures leave the affected capability
  unavailable or on its explicit fallback without blocking the dashboard.
