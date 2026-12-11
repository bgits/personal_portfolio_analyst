# Reliability and analytical guardrails

## Data gates

- Snapshot metrics require a positive, reconciled portfolio value.
- Financial values must be finite at ingestion and model boundaries. `NaN` and either infinity
  are rejected rather than propagating into an available analysis.
- Supported portfolio, Activity, reviewed-flow, daily-value, and monthly-history fields resolve
  independently of capitalization and column order. Common separator/currency presentation drift,
  UTF-8 BOMs, preambles where supported, and additive unknown columns are tolerated. Duplicate
  normalized headers, multiple aliases for one canonical financial field, missing required
  fields, and malformed data-row widths fail closed instead of selecting or shifting a value.
- BalanceHistory wrapper nesting is unconstrained, and its `balances`, observation `date`, and
  observation `value` fields are case- and common-separator-insensitive. Observation order is
  normalized by date; exact duplicate JSON fields and ambiguous normalized fields are rejected.
- Duplicate brokerage rows may be explicitly aggregated and reported at ingestion; a validated
  portfolio snapshot rejects any remaining case-insensitive duplicate symbol identity.
- Adjusted-close series require finite positive values and unique observation dates.
- Missing cost basis is unknown, never zero.
- An unvalued nine-character CUSIP-like position may be excluded under the temporary V1
  policy only when the exclusion is disclosed; its value is not inferred or recorded as zero.
  Other unvalued symbol-like positions remain blocking.
- Unsupported holdings remain visible and are excluded with a reason.
- Performance estimates require contiguous period inputs and positive denominators.
- Daily return histories require unique positive daily values, explicit completion of
  external-flow review, date-aligned flows, and positive flow-adjusted denominators.
- Account-balance CSV export is limited to the current revision of a non-demo portfolio with an
  available stored daily series. It emits each normalized valuation date and account value once,
  in ascending order, without interpolation, return reconstruction, or raw-JSON recovery.
- Daily-performance CSV export requires an available reviewed or explicitly hypothetical daily
  series. Its base row set is the portfolio valuation calendar; benchmark, tear-sheet, rolling,
  and passive-replica values join on exact dates only and remain blank when no matching point
  exists.
- Complete analysis packages serialize typed normalized projections rather than tables or raw
  inputs. Every focused CSV has a stable header, unavailable datasets are header-only, and the
  manifest records exact portfolio revision, evidence status, demo lineage, schema version, and
  included members. An unknown revision fails with 404 instead of falling back to current data.
- Archived packages use only the immutable dashboard envelope saved for that revision. Current-
  only normalized factor profiles and a recalculated complete risk matrix remain absent and must
  not be substituted from a later model. Current packages request the full modeled-universe matrix
  through the same typed analytics path as the on-demand Risk inspector.
- `needs_review` activity blocks the complete daily series and all derived metrics.
- Raw Fidelity activity is classified conservatively at the ingestion boundary. Transfers,
  journals, deliveries, adjustments, ambiguous distributions, sign mismatches, and
  symbol-bearing cash phrases require an explicit per-candidate resolution; a blanket
  coverage checkbox cannot resolve them.
- Raw Activity overlap identity uses a stable canonical field order, not CSV column position, so
  an export-column reorder cannot turn the same overlapping row into a second cash-flow candidate.
- Verified TWR is reserved for provider-calculated returns or valuations around
  external cash flows.
- Reviewed-evidence imports are atomic: no portfolio is created unless every positions and
  reviewed cash-flow CSV plus the pasted BalanceHistory JSON parses
  successfully, the activity review is explicitly confirmed, and the complete daily series
  is available. Portfolio creation and reusable exact reviewed-flow decisions then commit in
  one SQLite transaction or roll back together.
- Existing-portfolio updates have a separate preflight/apply gate. Apply must repeat the exact
  normalized evidence fingerprint and expected current revision returned by preflight. The
  prior dashboard archive, normalized input replacement, revision increment, reviewed-decision
  upserts, and stale snapshot-analysis removal share one SQLite transaction; any conflict or
  failure preserves the prior current revision.
- Cash-flow decision reuse is fail-closed. Only an exact fingerprint of normalized date, amount,
  direction, rule, and source row can supply a prior resolution. Changed or ambiguous
  candidates remain `needs_review` and block the daily series.
- Benchmark alignment requires a positive, unique adjusted close on or before every
  portfolio valuation date. It never looks forward, rejects as-of gaps greater than four
  calendar days, and fails the whole benchmark capability instead of emitting partial
  relative metrics.
- The paired benchmark report is atomic. Its metric rail, calendar table, and comparative
  charts all use the validated aligned return pair and shared report interval; provider-cache
  availability alone cannot enable any comparison surface.
- Dashboard input loading uses one SQLite transaction for the portfolio revision, holdings,
  history, issues, benchmark inputs, factor evidence, passive replica, and latest job states.
  Dashboard composition therefore cannot combine independently timed database snapshots.
- Historical security risk requests at most five calendar years ending at the snapshot and
  never consumes a later cached price. Two securities must establish a standard core with 757
  positive unique adjusted closes each, a latest close within seven calendar days, and 757 exact
  shared dates. The qualifying pair with the greatest combined current value is selected first;
  shared-date count and lexical symbols provide deterministic tie-breakers, making the result
  independent of input ordering. A shorter-history holding can join only when it is at least 10% of total positive
  portfolio value, has at least 90% of the 757-price standard, and leaves at least 85% of the
  core's exact shared dates. The exception is typed and disclosed by symbol, weight, raw prices,
  standard prices, shared prices, and reason. The model uses the longest resulting common span
  within the five-year cache. Prices and returns are never forward-filled or zero-filled.
- Per-security Tiingo synchronization is sequential, cache-first, and request-budgeted.
  Provider, credential, symbol, quota, payload, and partial-refresh failures do not block the
  dashboard; they remain visible through proxy fallback evidence and asset exclusions.
- Automatic security-history acquisition is a separate revision-bound durable job. It persists
  cached, fetched, failed, processed, and active-symbol progress plus a worker lease. A local or
  upstream quota limit pauses before the current symbol is marked failed, records
  `next_retry_at`, and resumes the same checkpoints after that time or an API restart.
- Acquisition lifecycle and analytical eligibility are independent. `queued`, `running`, and
  `paused` always reflect unfinished collection. `not_eligible` is projected only after the job
  completes and the historical engine still cannot establish its exact-shared-date core; the
  specific gate remains visible and no waiting ETA is shown.
- User-triggered security-history refreshes resume missing entries and retry failures while
  reusing successful cache entries. Re-fetching successful entries requires the explicit
  operator `FORCE=1` flag; the browser action cannot accidentally spend quota on a complete
  cache.

## Browser route and workspace-state guardrails

- Once the current portfolio catalog is known, an explicit canonical route is the source of
  truth. Saved workspace state is only a fallback for the unscoped root. Unknown portfolio IDs
  fall back visibly and replace the invalid URL instead of rendering another portfolio under it.
- Route parsing accepts only the seven governed view keys and bounded query catalogs. Holding
  symbols are normalized and checked against the current holdings before an inspector opens;
  invalid query values are removed by replace-navigation.
- Portfolio requests use request identity and cancellation so page-only history changes do not
  refetch data, and a late response for a prior portfolio cannot replace the current route's
  dashboard.
- The browser-local profile is versioned, schema-validated, catalog-filtered, size-capped, and
  ignored in full when unreadable. Saved factor-policy drafts are portfolio-scoped and retain
  snapshot/model metadata; loading one clears prior scenario output and requires a fresh solve.
- Performance range is a dated-chart presentation filter. It never changes or relabels the
  full-evidence report interval, key statistics, calendar tables, or precomputed diagnostics.

## Historical risk model labels

- The preferred covariance model is `historical_shrinkage_v1`; `proxy_covariance_v1` is the
  atomic fallback when fewer than two non-cash assets can establish the 757-price standard core.
- Material near-history exceptions never establish the core themselves. They are admitted only
  after the core passes and only under the 10% portfolio-weight, 90% observation-coverage, and
  85% shared-date-retention gates. Failed candidates remain explicit exclusions.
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
- Current-holdings benchmark stress is independent of the selected covariance estimator. It
  consumes current positive holdings, normalized adjusted-close security histories, and the
  separately configured benchmark ETF proxy. Each supported non-cash holding uses the latest at
  most 252 exact matching simple-return intervals and requires at least 126, observations no more
  than seven calendar days from the snapshot, non-degenerate benchmark variance, a finite least-
  squares beta, and absolute beta no greater than 5. It never substitutes account-level beta,
  factor scores, or type-based covariance priors.
- The request shock is a finite decline from -1% through -60%. Holding response is `beta * shock`
  with a -100% long-position loss floor. Dollar and portfolio impacts use current normalized market
  values and total positive portfolio value. `portfolio_beta` is total-positive-value weighted;
  `relative_impact` is portfolio impact minus benchmark shock. Cash and excluded holdings remain
  unchanged rather than receiving an invented zero beta.
- An aggregate benchmark-stress result requires qualifying beta evidence for at least 90% of
  positive non-cash value. Ready means complete non-cash coverage; partial coverage means the 90%
  threshold passes with explicit exclusions. Lower coverage, missing or stale benchmark history,
  no non-cash capital, and invalid portfolio value return typed unavailable gates without portfolio
  impact, dollar impact, ending value, or relative result. Available and unavailable projections
  retain exact coverage, total modeled and unchanged weights, minimum observations, holding-level
  evidence, exclusions, and limitations.
- The dashboard attaches a deterministic -30% default. `POST
  /api/portfolios/{id}/benchmark-stress` recomputes another valid shock from the same cache-only
  inputs, performs no provider call or database write, and returns no probability or confidence
  interval. React aborts stale interactions and only formats typed results.
- The current-snapshot scenarios remain independent of the selected covariance estimator
  and contain exactly three secondary instantaneous position assumptions:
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

## Factor and passive-replica data gates

- Passive-replica generation requires an available reviewed daily series or the explicitly typed
  hypothetical historical demo series, plus at least 252 common finite portfolio, candidate, and
  factor intervals. The demos use the bundled public FF5-plus-momentum snapshot. The earliest 75%
  is the
  training interval; the later 25% is a holdout of at least 63 observations. Exact common
  dates, full-rank regressions, factor-source freshness, and finite positive adjusted closes
  are mandatory. No holdout observation may influence subset selection or weights.
- Demo startup reconstructs the versioned `tiingo_demo_snapshot` holding and candidate paths from
  bundled adjusted returns, loads the bundled public factor returns, binds the run to the derived
  series fingerprint, and skips a current ready result. No configured provider or network fallback
  participates. Missing bundled symbols block visibly. Dashboard reads never create, resume, or
  refit a replica.
- Passive-replica comparison statistics use only the stored held-out cumulative paths. SPY,
  replica, and portfolio cumulative return, annualized volatility, maximum drawdown, and
  correlation-to-portfolio share identical dates. They remain separately labeled from the
  full-period tear-sheet statistics.
- Leveraged passive scenarios require a ready replica with at least 20 complete full-path returns
  and a positive finite portfolio and selected-source wealth path. Exposure is bounded to
  `[0.25, 3.00]`; annual-effective margin rate is bounded to `[0.00, 0.30]`. The source is the
  stored benchmark proxy path or frozen replica path on the same dates. Missing benchmark values,
  constant volatility, path mismatch, or a scenario return at or below -100% fails explicitly.
- The volatility-match exposure is portfolio sample volatility divided by selected-source sample
  volatility, clamped to the exposure bounds with an explicit limited flag. Net period return is
  `exposure * source return - max(exposure - 1, 0) * ((1 + annual margin rate)^(1/252) - 1)`.
  The path compounds those net returns and resets exposure each observation. Financing drag is
  the zero-financing leveraged ending return minus the financed ending return; tracking error is
  the 252-period annualized sample deviation of portfolio minus scenario returns. No interest is
  credited below 100% exposure.
- What-if mix leverage uses that same financing formula and bounds from
  `analysis/constant_exposure.py`, applied to the quarterly-rebalanced what-if daily returns before
  the tear sheet is computed. Account values, cumulative return, drawdown, and volatility are
  rebuilt from the financed returns; a financed daily return at or below -100% fails explicitly.
- Export downloads are fetched in the page so the control can show progress; a non-2xx response
  surfaces on the control instead of a browser error page, and the plain link remains as a
  fallback for modified clicks. A failed revision-history read is shown with a retry control
  rather than rendering the current revision as if it were the whole history.
- The tear sheet's rolling daily statistics (return, volatility, Sharpe, beta) are computed in
  one vectorized pass over trailing windows rather than day by day; a test holds every day's
  value equal to its sample-statistic definition, including the undefined-window guards.
- The smoothest-mix search (`analysis/ulcer_mix.py`) restates the quarterly-rebalanced simulator
  in numpy for speed and is held equal to the governed simulator and tear sheet by a parity test.
  It is a deterministic multistart SLSQP under long-only bounds, a position cap, and a 100% total,
  supplied with the exact gradient of the ulcer index and of return per unit of ulcer (held equal
  to central finite differences by a test), as are the variance, risk-parity, and frontier
  solvers, so no solver estimates gradients numerically;
  the result is never worse than the best start, weights are rounded to 0.1% within the cap, and
  every reported figure is recomputed through the governed simulator on the rounded weights. The
  Rebalance frontier point uses the frontier's own expected returns and covariance. An infeasible
  cap, fewer than 60 shared trading days, or a non-finite path fails explicitly.
- `POST /api/portfolios/{id}/passive-leverage` reads the atomic dashboard projection and returns
  authoritative typed points and metrics without acquisition, refitting, or persistence. Replica
  mode retains the stored freeze boundary; the remaining return gap is descriptive and never
  promoted to alpha.
- While exposure is changing, the browser may reconstruct only a transient scenario chart path
  from the latest authoritative source points under the exact `constant_exposure_margin_v1`
  contract. The preview requires matching source, bounded finite assumptions, positive source
  wealth, and every financed period return above -100%; otherwise it returns no preview. It is
  coalesced to animation frames, never persisted, never supplies summary metrics, and is replaced
  or removed by the matching backend response. Fixed cross-runtime vectors cover exposure below,
  at, and above 100% including financing cost.
- A factor-profile CSV requires unique symbols, `holding` or `completion_sleeve` profile
  kinds, complete text classifications, and finite style exposures between -5 and +5. Its
  model ID must use `style_factor_proxy_vN`; source and score-convention metadata cannot call
  the output licensed, official, historical, MSCI, or Barra data. V1 allows at most 250 holding
  rows and 25 governed `Diversified core` completion sleeves.
- Reviewed provided-model scores require matching holding profiles for 100% of positive
  portfolio value and an exposure date no more than 31 calendar days from the holdings
  snapshot. Generated tiered evidence instead reports coverage independently for every factor.
  A partial score divides the covered holdings' weighted contribution by covered value, is
  labeled covered-holdings-only, and receives no policy-band state. Any negative-value holding
  blocks the long-only factor capability rather than disappearing from the denominator.
- A factor guardrail scenario requires at least one factor with complete current-holding
  evidence and at least one compatible user-approved destination. Eligible destinations are
  supported current funds or cash, or reviewed completion profiles. A selected destination
  must contain every enabled factor. Missing or stale evidence for any enabled factor blocks
  the scenario before the solver runs.
- Automated factor compilation requires an explicit user mutation, deterministic holdings
  fingerprint, and either backend Tiingo configuration or a configured normalized provider.
  Every positive holding receives all ten typed factor keys; missing source evidence is a
  reasoned `unavailable` estimate, never zero. A result is rejected if the fingerprint changes.
- Generated profiles require canonical instrument kinds only before constraint routing. Raw
  brokerage types remain source evidence; an ambiguous kind may support partial analysis but
  cannot determine stock-only sector/theme constraints.
- Returns-based estimates require at least 252 identical intervals, a full-rank design, and a
  latest aligned interval no more than 62 calendar days before the holdings snapshot. The
  source manifest uses the latest source observation eligible for that snapshot, not the tail
  of a newer downloaded archive.
- Authentication, terminal transport, malformed payload, no-usable-factor, and fingerprint
  problems terminate as blocked or failed runs without clearing a prior model. Tiingo quota
  deferral instead pauses the same nonterminal run with its retry time and validated holding
  checkpoints. Symbol-specific history, regression, and mapping gaps remain visible as
  unavailable factor weight in an otherwise valid partial analysis.
- Analysis readiness requires at least one valid current-holding factor score. Strict full-
  model rebalance readiness requires 100% coverage for all ten factors, canonical routing, at
  least one governed completion sleeve, and the existing scenario gates. Scoped-scenario
  configurability separately requires one fully covered factor and one compatible eligible
  destination. The solver independently repeats factor, destination, and routing gates before
  constructing constraints.

## Factor model labels

- Reviewed style-factor evidence begins at `style_factor_proxy_v1`; generated tiered public-
  source evidence is `style_factor_proxy_v3`. Both use beta, size, momentum, residual
  volatility, liquidity, value, growth, quality, leverage, and dividend yield keys.
- Generated scores are holding-weighted, portfolio-relative robust normalized units within
  comparable covered holdings. Reviewed model centering follows its supplied lineage. Neither
  is licensed MSCI Barra data, official z-scores, historical factor results, expected returns,
  factor premia, or factor-risk shares.
- Tiingo direct formulas require fresh validated observations and factor-specific minimums.
  FF5-plus-momentum loadings require at least 252 identical daily intervals and a full-rank
  design. CMA is not growth and returns do not establish leverage.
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
- With a complete passive replica, matched growth may instead scale each aligned portfolio
  return by `replica sample volatility / portfolio sample volatility`. The chosen target is
  explicit; both SPY and replica-index return paths remain unchanged reference series, and an
  unavailable or constant target cannot enable the selector.
- Stored full-path replicas created before this matched-growth field existed derive it from
  their persisted portfolio and replica cumulative paths on cache-only dashboard reads. The
  compatibility projection does not refit weights, contact a provider, or rewrite stored state.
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
- The UI's active-case readout is favorable only for a positive full-period geometric active
  return, a higher Sharpe ratio, available paired downside-risk evidence, and no worse
  available maximum drawdown or annualized volatility. Conflicting, equal-Sharpe, or
  incomplete risk evidence keeps a positive return edge explicitly mixed; equality in
  drawdown or volatility is neutral rather than labeled better.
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
- Candidate assets widen only the frontier universe. Dashboard reads load candidate prices from
  the local cache and never contact a provider; a candidate that is unfetched, rejected by the
  source, missing shared dates, or already held is listed with a reason and never imputed. If the
  widened frontier has no stable solution, the holdings-only frontier returns with every candidate
  listed as excluded, and the Black-Litterman route uses the same admitted set.
- The Rebalance efficient frontier is available only when `historical_shrinkage_v1` succeeds
  with at least two assets and the exact aligned simple-return matrix remains finite. Proxy
  covariance never receives invented expected returns or a maximum-Sharpe result.
- The return input is the same-window annualized arithmetic mean of each security's adjusted-
  close simple returns: `mean(daily returns) * 252`. It is labeled historical and ex-post, not
  expected or forecast return. The curve and scenario points reuse the exact annualized Ledoit-
  Wolf covariance matrix from Risk.
- Frontier, feasible-cloud, and target portfolios are fully invested, long-only, and use the existing governed
  position cap: `min(100%, max(35%, 1 / asset_count + 5 percentage points))`. Current modeled-
  universe weights remain an uncapped comparison point and may sit outside that feasible set.
- The curve begins at constrained global minimum variance and requests 41 minimum-variance
  solves across monotonically increasing target arithmetic returns through the capped maximum-
  return portfolio. Failed, non-finite, underfilled, cap-breaking, or target-mismatched solves
  are omitted; fewer than half the requested points makes the complete surface unavailable.
- Maximum Sharpe maximizes `(annualized arithmetic return - 4.00%) / annualized modeled
  volatility` under the same long-only cap and fixed risk-free assumption used elsewhere in the
  product. It is a historical tangency fit, not a forward-looking recommendation. Insufficient
  return dispersion or solver failure produces a typed unavailable gate.
- The Maximum-Sharpe Black-Litterman view editor is available only when the same
  `historical_shrinkage_v1` matrix passes. The application accepts one unique absolute annual
  return view per modeled symbol, from -100% through +300%, plus confidence from 1% through 99%.
  It never auto-fills a view or accepts an excluded symbol.
- The Black-Litterman prior is a neutral 4.00% annual return for every modeled asset. This avoids
  mislabeling current portfolio weights as market weights when a complete market-cap equilibrium
  universe is unavailable. View uncertainty uses the Idzorek mapping with fixed `tau = 0.05`;
  omitted assets receive no direct picking-matrix row but may move through covariance.
- Posterior return and covariance use stable linear solves rather than explicit matrix inversion.
  The posterior feeds 15 interactive frontier solves, 100 deterministic feasible mixes, and
  current, minimum-variance, maximum-Sharpe, and risk-parity projections under the same long-only
  full-investment position cap. Singular, non-finite, flat-signal, underfilled, cap-breaking, or
  incomplete frontier solves return no adjusted target.
- Valid browser edits debounce for 450 ms. An incrementing request identity and abort signal keep
  superseded responses from replacing newer assumptions; the last complete frontier remains
  visible while a replacement runs. Clearing all views restores history without issuing an
  invalid empty-view request.
- An active posterior frontier derives its default chart domain only from posterior points,
  feasible mixes, and named posterior portfolios. Historical points enter the chart domain only
  when the investor enables `Show historical frontier`; hiding that comparison removes both the
  dashed curve and its scale influence.
- Return-view requests and results are ephemeral. They do not change the dashboard projection,
  historical evidence, stored portfolio, or provider cache.
- Return-view CSV requires unique headers and symbols, the `symbol`, `expected_return_pct`, and
  `confidence_pct` columns, no more than 250 modeled rows or 100 direct views, expected returns
  from -100% through +300%, and confidence from 1% through 99%. Blank returns remain no-view rows;
  blank confidence on a direct view uses 60%. Unknown, duplicate, malformed, oversized, or
  partially valid files fail before browser drafts change.
- Codex handoffs use the same validated CSV contract, a two-hour expiry, an owner-only temporary
  directory, a portfolio-scoped UUID, and a random completion token whose digest is stored.
  Status remains pending until one authenticated complete file passes validation. A second
  completion, wrong portfolio, wrong token, remote callback origin, expired handoff, or malformed
  file cannot create a ready draft. Ready drafts do not run analytics until the investor applies
  them.
- Equal-risk-contribution risk parity minimizes dispersion in each asset's normalized variance
  contribution under the same fully invested, long-only model. It is a covariance allocation,
  not an expected-return forecast, and remains distinct from the hierarchical-risk-parity
  fallback path.
- Analytics deterministically samples 160 feasible portfolios across sparse and diversified
  subsets of the capped simplex. Every point carries backend-computed risk, historical return,
  Sharpe, turnover, and a compact weight vector aligned to the shared symbol axis; React only
  selects and presents those values.
- Current, minimum-variance, maximum-Sharpe, and risk-parity projections include exact modeled volatility,
  historical arithmetic return, Sharpe, full-target one-way turnover, and aligned current-to-
  target weights and modeled-value changes. Taxes, tax lots, fees, spreads, liquidity, impact,
  and execution are outside the contract.
- `historical_factor_replica_v1` is a historical loading and holdout comparison, not a custom
  index, current-snapshot factor-score match, Barra output, factor-risk attribution, alpha,
  expected return, or product recommendation. CMA is labeled Investment and is never relabeled
  Growth.

## Solver behavior

- Results include solver success and the assumptions used.
- Targets must be long-only, sum to one, and respect destination caps.
- Transition portfolios report one-way turnover.
- Failed solvers do not silently fall back to plausible-looking weights.
- Passive-replica subset selection is deterministic over a versioned eight-proxy catalog.
  It enumerates subsets up to five instruments, enforces long-only weights that sum to one and
  a 5% minimum for every selected proxy, freezes the chosen training weights, and calculates
  tracking error, correlation, R-squared, residual return, and cumulative paths only afterward.
  The fit continues to require aligned public factor observations, but the frozen performance path
  does not: it uses only comparable selected-proxy returns and portfolio returns after the freeze.
  Full-history output labels the pre-freeze segment an in-sample backcast and applies the fixed
  weights as a constant-weight daily-rebalanced synthetic mix. A solver or post-solve failure emits
  no new replica.
- The factor solver minimizes one-way turnover over covered current holdings and selected
  reviewed completion profiles. It applies direct-security and fund/sleeve caps, an approved-
  destination minimum, enabled factor bands, and a one-way turnover budget. Sector and theme
  caps are independent switches that require governed labels for every editable direct equity;
  `Unclassified`, `Unknown`, and similar placeholders are never treated as one real group.
- A current fund or cash holding may receive an increased weight only after the user approves
  it as a destination. An unapproved current fund may be held or reduced but cannot silently
  fill the completion allocation.
- Existing holdings marked unsupported by portfolio analytics remain fixed at current weight
  in a factor scenario. Every factor scenario is post-validated for normalization, nonnegative
  weights, destination bounds, enabled factor bands, enabled sector and theme caps, approved-
  destination minimum, and turnover.
- An infeasible solve or any post-solve violation returns no target weights and no target
  factor projection.
- Estimated factor-scenario gains use aggregate cost basis proportionally on modeled sales,
  floor losses at zero, report basis coverage, and become unavailable when any modeled sale
  lacks basis. They omit lots, holding periods, spreads, liquidity, and product selection and
  are not tax-aware.

## Operational behavior

- SQLite writes are short and centralized in the API process.
- Health checks do not mutate state.
- Every configured illustrative scenario is idempotently seeded even when other portfolios already
  exist. Startup loads its versioned bundled observed-return evidence before any dashboard read.
  The loader requires the same exact 758-date July 3, 2023 through July 10, 2026 axis for every
  declared security and SPY. A complete cache deterministically constructs quarterly-rebalanced
  hypothetical daily values and ending model holdings, then reuses that matrix for benchmark
  alignment, risk, Rebalance, Black-Litterman, and benchmark stress. Startup also prepares each
  passive replica from bundled observed proxy returns and public factors. Reads make no provider
  call or cache write. Missing one input leaves that scenario's price-derived paths unavailable;
  no dashboard mixes sources or silently loads another demo's manifest.
- A demo analysis window chosen by the investor is served from a separate local cache namespace
  fetched once per span through the provider quota gate; bundled rows are never spliced or
  overwritten. The loader keeps only dates shared by every fund and SPY, requires at least 30 of
  them, and persists the trimmed span and snapshot date only after the evidence loads. Dashboard
  reads stay cache-only; a failed fetch or short span keeps the previous window and reports why.
- Analysis results are memoized in the server process under a content fingerprint of every
  input the build read, never under a portfolio id or a timer, so a changed input can never
  serve a stale result and an unchanged one never triggers a rebuild. Preparation status and
  job progress are layered on afresh each read. The memo is bounded, per application instance,
  and never persisted. Loaded price inputs (demo evidence, candidate and held-security history)
  are memoized the same way under a stamp of the price tables (row count and latest fetch time),
  so any sync or refresh is seen on the next read; their content digest is computed once at load
  and reused in the analysis key. Demo dashboards are built once at startup so the first visit
  reads from memory, and responses over a kilobyte are gzip-compressed.
- Every imported portfolio receives a stable identifier and source label.
- Every accepted update preserves that stable identifier, increments a monotonic revision,
  archives the superseded dashboard, and requires factor and passive-replica regeneration for
  the new snapshot. An accepted update removes prior-revision child rows inside the replacement
  transaction; a late worker cannot attach because its row, lease, and input fingerprint no
  longer match. Account evidence is never blocked behind automatically started analysis.
- Manual Fidelity imports are recalculated at the API boundary rather than trusting a
  precomputed return file. The supported boundary begins with user-selected local files and
  never accesses an authenticated Fidelity session. Any future automated Fidelity integration
  requires Fidelity's written authorization or an approved Fidelity Access integration.
- Tiingo benchmark and security-history refreshes run at lifecycle mutation points or
  through explicit mutations. Dashboard GET requests never call the provider. Provider,
  credential, quota, payload, and coverage failures leave the affected capability
  unavailable or on its explicit fallback without blocking the dashboard.
- Factor uploads are validated and normalized at the API boundary. The raw CSV is discarded;
  normalized model lineage and profile rows are replaced atomically in SQLite.
- Factor compilation runs only after a reviewed import/update or explicit refresh mutation. Its
  lifecycle is stored separately
  from the normalized factor model so status survives reloads and a failed refresh can preserve
  the previous valid model. Dashboard GET requests return cached state and never contact the
  factor provider.
- Active compilations carry expiring leases. API startup, status reads, and new compilation requests convert
  only expired queued or running work to failed at its last stage with a retryable
  `worker_lease_expired` issue. Every checkpoint, stage change, pause, failure, and completion
  requires the matching worker token and an unexpired lease in the mutation itself. A late worker
  therefore cannot renew itself, resurrect a terminal row, or attach evidence after lease recovery.
  Only a ready compilation reaches `complete`; blocked and failed records retain the problem stage.
- Manual and automated factor-model replacements are serialized in the same SQLite write
  boundary. Manual evidence receives HTTP 409 while a job is queued, running, or paused, and status
  projections compare compilation ID with the attached model so a later manual replacement
  marks the prior ready run superseded instead of presenting stale lineage as current.
- Provider and public-source requests have HTTP operation timeouts and an end-to-end deadline,
  are size-bounded, do not follow redirects, and discard raw responses after validation. A
  usable complete or tiered partial model is attached only in one short SQLite transaction
  after the holdings fingerprint is rechecked.
- Missing both normalized-provider and Tiingo configuration is an expected blocked state.
  Tiingo configuration enables direct price characteristics plus eligible public return-
  loading fallbacks; it does not manufacture complete fundamentals, fund look-through,
  external-universe centering, or completion sleeves.
- `GET /api/provider-readiness` exposes only sanitized configuration booleans and affected
  capability labels. A missing key leaves normalized import available. A backend restart after
  configuration retries current-revision children that were blocked specifically because no
  provider was configured.
- Tiingo refresh runs at startup, after reviewed imports, or through an explicit mutation.
  Dashboard GET requests never call the provider. Provider, credential, quota, payload, and
  coverage failures leave the benchmark unavailable without blocking the dashboard.
- Tiingo API calls reserve capacity in one SQLite-backed Eastern hourly/daily request ledger.
  The ledger survives restarts and coordinates benchmark, security-history, public-factor, and
  replica requests across local API processes. A local limit defers before HTTP; an upstream 429
  records the authoritative cooldown when the key was also used elsewhere.
- Security-history ETA counts only unresolved symbols after successful security rows and fresh
  compatible shared adjusted-close ranges are projected. The job scans reusable ranges before
  attempting another provider request, so an early quota response cannot hide already cached
  progress. Future public factor requests use the default five-year range so one holding request
  can satisfy both factor and default historical-risk acquisition.
- Passive-replica price acquisition is sequential and cache-first. Fresh complete ranges use no
  upstream call. Missing ranges are fetched before stale complete correction tails. Each
  successful symbol is checkpointed to the compilation, so later TTL expiry cannot re-fetch it
  while that same run remains unfinished.
- A quota-limited replica becomes nonterminal `paused` work with its original compilation ID,
  sanitized issue, progress counts, public proxy checkpoints, and `next_retry_at`. It releases
  its worker lease and resumes serially after the cooldown, including after API restart. Startup
  gives due replica work a chance to resume before routine benchmark and security-history sync.
  Completion still requires every governed candidate and atomically replaces the stored result;
  terminal failures preserve any prior ready replica.
- Validated public-factor prices are cached by symbol and range. A repeated factor compilation
  reuses fresh complete rows, stale complete rows refresh only their correction tail, and every
  cached adjusted close is also available to the benchmark/replica cache.
- Each validated holding-price range advances durable factor-compilation progress with reused
  or fetched provenance. A Tiingo quota deferral leaves the same compilation `paused`, clears
  its worker lease, retains its completed-symbol checkpoints, and records `next_retry_at`.
  Due work resumes serially from the API lifespan coordinator, including after restart.
  Checkpointed ranges remain pinned for that run even if the ordinary cache TTL expires; they
  must still cover the immutable requested interval.
- Dashboard and status GET requests never start or resume provider work. A read may derive
  missing comparison statistics from a legacy ready replica's stored paths; this performs no
  network request and no database write.
- The portfolio preparation projection is a cache-only aggregation of current durable child
  states, reusable price-range metadata, benchmark/risk evidence, and a read-only quota snapshot.
  ETA simulation does not
  reserve capacity. It accounts for completed checkpoints, current hourly/daily use, configured
  reset grace, and an authoritative provider cooldown, then adds a conservative calculation
  buffer.
