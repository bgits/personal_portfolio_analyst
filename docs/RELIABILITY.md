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
- A factor-profile CSV requires unique symbols, `holding` or `completion_sleeve` profile
  kinds, complete text classifications, and finite style exposures between -5 and +5. Its
  model ID must use `style_factor_proxy_vN`; source and score-convention metadata cannot call
  the output licensed, official, historical, MSCI, or Barra data. V1 allows at most 250 holding
  rows and 25 governed `Diversified core` completion sleeves.
- Weighted factor scores require matching holding profiles for 100% of positive portfolio
  value and an exposure date no more than 31 calendar days from the holdings snapshot. Any
  missing holding or stale profile rejects replacement before persistence and blocks every
  weighted score while preserving the exact coverage and exclusion detail. Any negative-value
  holding blocks the long-only factor capability rather than disappearing from the denominator.
- A factor guardrail scenario requires available weighted exposure evidence and at least one
  covered completion sleeve. Missing or stale evidence and incomplete positive-value coverage
  block the scenario before the solver runs.
- Automated factor compilation requires an explicit user mutation, a deterministic fingerprint
  of the requesting holdings snapshot, one configured governed provider, and a complete
  response that passes the same model, freshness, long-only, classification, and 100%-coverage
  gates as advanced evidence. A provider result is rejected if the fingerprint changes before
  attachment.
- Generated holding profiles require a canonical instrument kind. Raw brokerage security types
  remain source evidence and do not determine stock-only sector/theme constraint routing.
- Provider transport, authorization, quota, payload, entitlement, reference-universe, fund-
  coverage, and fingerprint problems terminate as blocked or failed compilations with sanitized
  issue codes. They never produce partial factor scores or clear a prior valid model.
- Analysis readiness requires only a complete valid current-holding model. Rebalance readiness
  separately requires at least one governed completion sleeve and the existing scenario gates.
  The absence of sleeves cannot disable otherwise valid current-holding analysis.

## Model labels

- The current covariance model is `proxy_covariance_v1`.
- Risk contribution and optimization results are modeled, not historical.
- The current style-factor exposure model is `style_factor_proxy_v1`. Its ten supported
  characteristics are beta, size, momentum, residual volatility, liquidity, value, growth,
  quality, leverage, and dividend yield.
- Style-factor scores are holding-weighted, approximately benchmark-centered exposure units.
  They are not licensed MSCI Barra data, official z-scores, historical factor returns,
  expected returns, factor premia, or factor-risk shares.
- Factor directions and default bands are explicit. Zero is a reference point, not the
  optimization objective; a modest intentional tilt may remain inside a policy band.
- Sector, theme, and country summaries are current capital weights using supplied
  classifications. Economic themes are not standardized style factors.
- Factor-risk and specific-risk attribution remain unavailable until the evidence contract
  contains a factor covariance matrix and security-specific risk forecasts. Governed factor
  returns remain a separate external input.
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
- Sortino, Omega, rolling Sortino, time in market, Kelly, risk of ruin, and other Performance
  outputs dependent on target-return, exposure, or trade evidence remain unavailable until
  their typed contracts exist.
- Maximum-Sharpe and expected-return optimization are outside V1.

## Solver behavior

- Results include solver success and the assumptions used.
- Targets must be long-only, sum to one, and respect destination caps.
- Transition portfolios report one-way turnover.
- Failed solvers do not silently fall back to plausible-looking weights.
- The factor solver minimizes one-way turnover over covered current holdings and supplied
  completion sleeves. It applies direct-security or fund/sleeve caps, whitespace- and
  case-normalized direct-stock sector and theme caps, a diversified-core minimum, factor bands,
  and a one-way turnover budget.
- Existing holdings marked unsupported by portfolio analytics remain fixed at current weight
  in a factor scenario. Every factor scenario is post-validated for normalization, nonnegative
  weights, destination bounds, factor bands, sector and theme caps, core minimum, and turnover.
- An infeasible solve or any post-solve violation returns no target weights and no target
  factor projection.
- Estimated factor-scenario gains use aggregate cost basis proportionally on modeled sales,
  floor losses at zero, report basis coverage, and become unavailable when any modeled sale
  lacks basis. They omit lots, holding periods, spreads, liquidity, and product selection and
  are not tax-aware.

## Operational behavior

- SQLite writes are short and centralized in the API process.
- Health checks do not mutate state.
- The illustrative demo is idempotently seeded only when the database is empty.
- Every imported portfolio receives a stable identifier and source label.
- Codex-led imports are recalculated at the API boundary rather than trusting a precomputed
  return file.
- Factor uploads are validated and normalized at the API boundary. The raw CSV is discarded;
  normalized model lineage and profile rows are replaced atomically in SQLite.
- Factor compilation runs only after an explicit mutation. Its lifecycle is stored separately
  from the normalized factor model so status survives reloads and a failed refresh can preserve
  the previous valid model. Dashboard GET requests return cached state and never contact the
  factor provider.
- Active compilations carry expiring leases. API startup, status reads, and new compilation requests convert
  only expired queued or running work to failed at its last stage with a retryable
  `worker_lease_expired` issue. Conditional state transitions and completion prevent a late worker
  from resurrecting a terminal row or attaching evidence after lease recovery. Only a ready
  compilation reaches `complete`; blocked and failed records retain the problem stage.
- Manual and automated factor-model replacements are serialized in the same SQLite write
  boundary. Manual evidence receives HTTP 409 while a job is queued or running, and status
  projections compare compilation ID with the attached model so a later manual replacement
  marks the prior ready run superseded instead of presenting stale lineage as current.
- Provider requests have both HTTP operation timeouts and an end-to-end wall-clock deadline,
  are size-bounded, do not follow redirects, and discard raw responses after validation.
  Complete provider evidence is attached only in one short SQLite transaction after the
  holdings fingerprint is rechecked.
- A missing factor-provider configuration, or an environment with only the Tiingo EOD
  benchmark adapter, is an expected blocked state. Price history alone is not substituted for
  complete point-in-time fundamentals, a versioned normalization universe, fund evidence, or
  completion sleeves.
- Tiingo refresh runs at startup, after reviewed imports, or through an explicit mutation.
  Dashboard GET requests never call the provider. Provider, credential, quota, payload, and
  coverage failures leave the benchmark unavailable without blocking the dashboard.
