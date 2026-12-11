# V1 dashboard product specification

## Outcome

A user can manually paste daily account-value JSON already in their possession and select current
positions and reviewed activity files already on the device, then reach a trustworthy portfolio overview with
cash-flow-reviewed daily returns. The application does not access an authenticated Fidelity
session or obtain files for the user. A legacy positions/monthly-history
API remains available for snapshot-only integrations, but it is not the dashboard's primary
manual setup path. An accepted reviewed import or update automatically starts a durable
compilation that can acquire a versioned style-factor profile for the current portfolio;
a normalized CSV remains an advanced reviewed-
evidence path. Either path can enable weighted factor exposure, and governed completion
sleeves can additionally enable constrained rebalance guardrails, without changing the
portfolio's return evidence status.

When a reviewed daily return series has sufficient history, the application also prepares a
historical factor-loading passive replica from a small governed catalog of standard U.S.
equity ETF proxies. This is a held-out research comparison for the active-versus-passive
decision, not a custom index, current-holdings reconstruction, product recommendation, or
trade workflow.

The product's broader decision goal is to help a self-directed investor determine whether
active stock picking has outperformed a comparable passive benchmark on a risk-adjusted
basis by enough to justify the additional time, effort, concentration, and downside risk.
When comparable benchmark evidence is available, direct active return and risk-adjusted
comparisons lead the performance hierarchy; absolute returns and deeper diagnostics support
that decision rather than obscuring it.

## Supported V1 accounts and holdings

- Personal brokerage, IRA, Roth IRA, and HSA exports
- Long-only stocks, ETFs, mutual funds, and cash
- One to 250 normalized positions

Options, shorts, bonds, CDs, annuities, private holdings, and multi-currency
positions may be displayed but are not promised full model coverage.

## Inputs

### Illustrative demo evidence

A fresh local database includes two visibly illustrative portfolios so the complete interface can
be explored before private evidence is imported. Each portfolio maps to a fixed, versioned
scenario covering July 3, 2023 through July 10, 2026. The repository includes 758 exact-date daily
adjusted returns for every demo holding, SPY, and all governed passive proxies, plus the public FF5
and momentum factor returns available through May 29, 2026. Data sourced by Tiingo. Declared
starting weights are rebalanced after the first observed date of each calendar quarter. The same
matrix derives daily values, ending model holdings, benchmark comparison, risk, Rebalance,
Black-Litterman, benchmark stress, and the automatically prepared passive replica. Internal
`hypothetical_historical` typing keeps the constructed portfolio separate from cash-flow-reviewed
account history; the interface labels it `Hypothetical history`.

SPY returned 76.58% cumulatively, or approximately 20.72% annualized, over the exact bundled
interval. `demo high sharpe + return` illustrates stronger return and Sharpe than that SPY path.
`Demo High Return Low Sharpe` illustrates a concentrated portfolio with at least three percentage
points more annualized return than SPY and a Sharpe ratio at least 0.15 lower. The security and
benchmark returns are observed, but the weights were selected ex post for teaching and are not
representative results, an investor account, a forecast, or a recommendation.

Demo startup is local, cache-backed, idempotent, and atomic per scenario. It requires no credential
or network request. Every declared security and SPY must share the complete exact bundled window;
one missing observation makes the affected price-derived analysis unavailable rather than mixing
sources. Dashboard reads remain cache-only and never generate or acquire evidence.

### Demo analysis window

When a market-data key is configured, a hypothetical demo portfolio can be re-simulated over a
different date span. The Performance and Overview headings replace the fixed period chip with a
From/To calendar control. Applying a span fetches dividend- and split-adjusted daily closes for
every scenario fund and SPY from the configured source into a separate local cache, keeps only
the dates every series shares, and persists the trimmed span with the record's snapshot date set
to its last day. The control reports the requested and effective dates, the number of shared
trading days, and any price records left out because not every series shared them.

A span must leave at least 30 shared trading days, otherwise the previous window is kept and the
reason is shown. Shorter spans still show performance; the risk model, frontier, and other gates
that need three years of history state that they are unavailable. Frontier candidates are
refetched over the new span, and the passive replica is recompiled when its inputs change.
Resetting returns the demo to its fixed bundled span and bundled evidence. Account portfolios
keep their imported history and cannot change their window.

### What-if mix

On the Performance page of a hypothetical demo, a what-if panel lists every held asset at
today's modeled weight plus any candidate assets admitted on the Rebalance page at 0%. Editing the
starting weights re-simulates the quarterly-rebalanced portfolio over the active analysis window
after a 450 ms pause once the weights total 100%, and shows cumulative return, CAGR, volatility,
Sharpe, maximum drawdown, and information ratio for the stored mix, the what-if mix, and SPY,
with all three cumulative paths on one chart. A leverage control (25% to 300% exposure, default
100%) and an annual borrow rate (0% to 30%, default 6%, labeled an illustrative assumption) apply
the same constant-daily-exposure financing model as the Passive comparison workbench to the
what-if path: borrowing above 100% is charged the per-period rate on the borrowed share, cash
below 100% earns nothing, and the panel shows each asset's effective exposure, the borrowed share,
and the financing drag against a zero-cost levered path. A day that would wipe out the position
fails with a reason rather than a clamped number. Results are ephemeral: nothing is persisted, the
stored demo is unchanged, and the panel states that the scenario is not an account record, a
forecast, or a recommendation and that margin calls, changing rates, and liquidation are not
modeled.

### Loading indicators

Every wait on the local analysis server is visible and names what is happening. A portfolio
switch, a header refresh, or an analysis-window change keeps the current page mounted and
dimmed under a progress bar and a status card, so scroll position and what-if inputs survive;
the refresh control spins and is disabled meanwhile. The what-if panel dims its previous result
behind a status card while re-simulating and shows placeholder rows before the first result.
Export controls switch to a "Preparing…" state while the file is produced and report a failure in
place. The revision list shows placeholder rows while loading and an explicit failure with a
retry control, never a silent fallback. On the Rebalance page, adding or removing a candidate
asset shows the symbol as a pending row, names the step under way (fetching history, refitting
the frontier), and dims the portfolio map under a pinned status card until the new frontier
lands; the Smoothest ride search and a return-view update dim the summary strip, map, and
allocation table under a progress bar and a card that says what is being simulated, with
placeholder rows in the search panel before the first answer; a factor scenario run shows a
progress bar and dims the previous scenario until the solver returns. Busy regions carry
`aria-busy`, and animation stops under reduced-motion preferences.

### Remembered results

Nothing is recomputed while its inputs are unchanged. The server remembers each dashboard
analysis under a fingerprint of every input it was built from (holdings, history, candidate
assets, analysis window, factor model, passive replica), so dashboard reads, what-if runs,
smoothest-mix searches, risk matrices, and exports reuse one build until something changes.
What-if simulations and smoothest-mix searches are remembered the same way, keyed by that
fingerprint plus the request, so switching the search objective back and forth returns at
once. The browser keeps the results it has already received for the current analysis, by
request, and shows them without a round trip. Preparation status and job progress are never
cached. Nothing is persisted; the memory lives in the running server and page only.

### Smoothest mix search

The what-if panel can search the same universe for the starting mix with the lowest ulcer index
(root mean square of daily drawdowns) or the best return per unit of ulcer index (CAGR divided by
ulcer index) over the active window, under a per-asset position cap. The search fills and
highlights the weight inputs, reports how many starting mixes and simulated paths were tried,
whether the search converged, which candidates were left out and why, and how far the answer
moves when re-run on the most recent half of the window. On the Rebalance page the same search
appears as a "Smoothest ride" preset for adjustable demos: it is plotted off the frontier on the
frontier's own return and risk model with a guide to the frontier at the same volatility, fills
the allocation table, and shows ulcer index, maximum drawdown, CAGR, and volatility against the
current mix. The copy says the mix is fitted to one window in hindsight and is not a
recommendation. Nothing is persisted.

### Required positions CSV collection

The manual path accepts one or more current-snapshot CSVs for the same account boundary.
The parser recognizes common Fidelity labels for symbol, description, quantity,
price, current value, cost basis, security type, and price date. It tolerates a
preamble and currency formatting, validates every file independently, and explicitly
aggregates duplicate symbols across the collection. Rows that cannot be safely interpreted
become validation issues.

Recognized headers are independent of capitalization and column order. Common presentation
variants in whitespace, underscores, hyphens, camel case, and currency suffixes normalize to a
small governed alias catalog; a UTF-8 byte-order mark and additive unknown columns are tolerated.
Duplicate normalized labels or two recognized aliases for one financial field are rejected as
ambiguous rather than selected implicitly. A semantic rename outside the catalog, a missing
required field, or a malformed holding row fails closed with a schema error.

As a temporary V1 policy, a nine-character alphanumeric CUSIP-like row with no
parseable current value is excluded with a visible warning. Its value remains unknown
and is never inferred or treated as zero. Other symbol-like rows with missing current
value remain blocking errors.

### Legacy optional monthly history CSV

Required columns:

`period_end, beginning_value, ending_value, contributions, withdrawals`

Optional columns:

`fees, benchmark_return`

History produces Modified Dietz estimates. It does not claim exact TWR. This input remains
supported by the legacy `POST /api/portfolios/import` boundary but is not interchangeable
with the three inputs required for reviewed daily returns.

### Reviewed daily-return setup

Manual import is the only supported Fidelity setup path. It accepts a pasted BalanceHistory
response JSON already in the user's possession, one or more current positions CSVs, and either
raw Fidelity Activity & Orders exports or privacy-minimized cash-flow candidate CSVs with:

`date, flow_amount, direction, status`

Optional `timing_weight` values must be between zero and one. Every
`needs_review` candidate blocks output, and the caller must explicitly confirm that
the complete activity period has been reviewed. No-flow dates use daily valuation
returns. Dated external flows use a daily Modified Dietz estimate unless valuations
immediately around the flow are available.

Raw Activity exports are normalized in memory using the same conservative rules as the
repository cash-flow skill. Explicit incoming and outgoing cash phrases with consistent
signs are accepted; transfers, journals, deliveries, adjustments, and ambiguous
distributions appear in a local preview and require an explicit external-deposit,
external-withdrawal, or non-external decision. The browser sends those decisions with the
unchanged raw files on final import so the API can recalculate and validate the complete
series atomically. Raw rows and review previews are not persisted. After an accepted import,
the local database may retain only an exact, description-free fingerprint of a reviewed
candidate and its resolution. A later update can reuse that decision only when date, amount,
direction, rule, and source row all match; otherwise the candidate requires review again.

Raw Activity and reviewed cash-flow CSV fields use the same case-, separator-, and order-
independent resolution. Activity requires only run date, action, symbol, and amount; currently
exported description, type, and settlement date fields are optional overlap-identity evidence.
Overlapping rows deduplicate on a stable canonical field order, so merely reordering export
columns does not double count a flow. Ambiguous headers, non-finite amounts, and transaction rows
whose width no longer matches the identified header are rejected.

The dashboard sends the pasted BalanceHistory response, user-selected positions and
Activity/reviewed-flow CSV collections, plus candidate resolutions to the loopback API. The API
recalculates the series, rejects any blocking issue atomically, and persists normalized holdings,
normalized daily account values, and the validated derived daily series. The raw JSON and uploads
are discarded. Setup requires an explicit complete-flow-review attestation.

For a non-demo portfolio with accepted daily evidence, Data & assumptions provides an account-
balance history CSV for the current revision. It contains exactly `date,account_balance`, ordered
by normalized valuation date. The export uses persisted normalized account values from the pasted
JSON; it does not retain or reproduce the raw response, add returns or cash flows, interpolate
missing dates, or present illustrative demo values as an investor account history.

The same view also provides a unified daily-performance CSV when reviewed investor evidence or an
explicitly hypothetical demo daily series is available, an expanded current-holdings CSV, and a
complete analysis ZIP for the current revision. Superseded revision cards provide their own exact-
revision ZIP. These exports serialize the normalized and derived dashboard contracts; they never
reproduce raw Fidelity inputs or query a provider.

No supported application, CLI, repository skill, or documentation uses an AI assistant, browser
session control, or another third-party tool to obtain Fidelity account information. Any future
automated Fidelity integration requires Fidelity's written authorization or an approved Fidelity
Access integration.

### Existing portfolio updates and revisions

When a non-demo portfolio is selected, the primary data action updates that portfolio rather
than creating another one. The complete three-part evidence bundle is parsed and analyzed in
memory first. Preflight shows the current and proposed date ranges, new valuation dates,
holdings added, removed, or changed, prior cash-flow decisions reused, and any snapshot-bound
factor or passive-replica output that will be invalidated.

Apply requires both the current revision number and the deterministic fingerprint returned by
preflight. A mismatch returns a conflict and writes nothing. A successful apply keeps the
portfolio ID, archives the prior normalized dashboard as an immutable revision, atomically
replaces current normalized holdings and daily-return inputs, increments the revision number,
and clears prior factor and passive-replica outputs whose input snapshot no longer matches.
The current revision and every superseded revision remain available through portfolio-scoped
revision APIs. Raw evidence is never added to revision history.

### Configured daily benchmark

The backend can use `TIINGO_API_KEY` to cache one configured Tiingo end-of-day benchmark,
defaulting to the `SPY` S&P 500 ETF proxy. It derives a dividend- and split-adjusted return
series from `adjClose`, aligns prices backward to the reviewed portfolio valuation dates,
never looks forward, and blocks the entire benchmark capability when an as-of observation
is more than four calendar days old. The benchmark is a comparison proxy; it does not alter
the portfolio's return methodology or evidence status.

Provider refresh happens in background work at application startup, after a successful reviewed
import or update, or through the explicit refresh harness/API. The import response does not wait
for acquisition. Dashboard reads use only the normalized cache and remain available when Tiingo
is unavailable.

### Automated style-factor compilation

The Factors view is titled `Style & exposures` and leads with a plain-language current-lean
narrative, the three largest scored tilts, their top holding drivers, evidence state, and exact
missing coverage. Reviewed onboarding and update mutations automatically create a durable
compilation for the current normalized holdings snapshot. When no automatic run exists, the view
retains an `Analyze style exposures` action; completed results retain an explicit refresh action,
and the interface follows the compilation's
`queued`, `running`, `paused`, `ready`, `blocked`, or `failed` state across `queued`,
`provider_preflight`, `provider_request`, `validation`, `persistence`, and `complete` stages.
Dashboard reads expose only persisted status and never start provider work. A compilation is
bound to a deterministic holdings fingerprint so a result cannot be attached after the
portfolio changes.

The no-body `POST /api/portfolios/{portfolio_id}/factor-compilations` returns HTTP 202 with
the persisted record. The portfolio-scoped latest-status boundary returns that record or
`null`, and the compilation-ID boundary supports polling. Only ready results reach the
`complete` stage; blocked and failed results retain the stage that could not finish. Active
records carry expiring leases. Startup, status reads, and new compilation requests close only expired work as
retryable `worker_lease_expired` failures, and conditional transitions prevent a late worker from
resurrecting a terminal record or attaching its evidence.

Only one factor-model replacement path may be active for a portfolio. A normalized CSV attach
returns HTTP 409 while an automated compilation is queued, running, or paused. After a ready run, a later
manual attachment is allowed, but the completed run projects `current_model: false` and is
shown as superseded rather than implying that its model is still attached. Formula lineage is
shown only after validated provider output; preflight blockers explicitly say it was not
acquired.

Each validated public-source holding price range checkpoints the same compilation with
prepared/total and reused/fetched counts. A local Tiingo deferral or upstream 429 changes the
run to `paused`, releases its worker lease, and records `next_retry_at` without setting a terminal
completion time. The API-process coordinator resumes due work automatically with the same ID,
including after restart. A completed holding remains pinned to its still-covering validated
range for that run even when ordinary cache freshness expires. The Factors action shows a clock,
the automatic retry time, and remains locked instead of asking the investor to generate again.

The backend prefers a configured normalized factor-provider endpoint and otherwise uses the
in-process public-source compiler when backend `TIINGO_API_KEY` is present. A remote provider
uses backend-only `PORTFOLIO_FACTOR_PROVIDER_URL` and `PORTFOLIO_FACTOR_PROVIDER_TOKEN` values.
The URL requires HTTPS except for loopback development and cannot contain credentials, a
fragment, or a query string. A token is required outside loopback. Its outbound payload
contains only normalized symbol, display name, current brokerage security type, and requested
as-of date, plus non-financial protocol metadata. It never sends quantities, weights, values,
cost basis, account identity, returns, transactions, filenames, or private paths. Provider
credentials remain backend-only. Redirects are disabled, transport and response-size limits
are enforced, a separate end-to-end deadline stops slow-drip responses, and raw responses are
discarded after typed validation.

Generated profiles enter a versioned per-factor evidence contract and add a canonical
instrument kind where the Tiingo universe or an unambiguous brokerage type supports it. Each
estimate is `direct_characteristic`, `returns_based`, or `unavailable` and carries source,
date, observation, formula, and reason lineage. The service validates the model, recomputes
the holdings fingerprint, and atomically replaces normalized evidence. Timeouts, malformed
payloads, a changed snapshot, or a run with no usable factor leave the prior model unchanged.

The public-source compiler uses Tiingo adjusted closes, raw closes, volume, distributions,
and split factors for beta, 12-minus-1 momentum, residual volatility, dollar-volume
liquidity, and trailing dividend yield. When a direct characteristic is unavailable, a
versioned Kenneth R. French FF5-plus-momentum regression may provide beta, size, value,
quality, momentum, or residual-volatility loadings after identical-interval, observation,
full-rank, and 62-calendar-day freshness gates. CMA is not relabeled growth, leverage is not
inferred from returns, and growth or leverage remains unavailable without governed direct
evidence. Scores are robust z-scores relative to comparable covered holdings in the current
portfolio, not a market or benchmark universe. The typed dashboard projection retains each
source manifest's version, eligible effective date, and retrieval time, but Factors does not
repeat that implementation-heavy lineage in a page footer.

Compilation reports analysis readiness and strict full-model rebalance readiness separately. A factor with
positive evidence coverage may show a covered-holdings-only score with exact direct,
returns-based, and unavailable portfolio weight. Partial scores receive no policy-band state.
The dashboard also projects scoped-scenario configurability. A scoped transition requires
100% evidence for every factor the user enables and a compatible destination explicitly
approved by the user. Eligible destinations are current supported fund or cash holdings or
reviewed completion profiles. Strict `rebalance_ready` retains the full-ten-factor and reviewed-
sleeve meaning. Neither readiness state implies factor covariance, specific risk, factor
returns, or factor-risk attribution.

### Historical factor-loading passive replica

Reviewed onboarding and updates automatically create the initial passive-replica run when the
daily series is eligible. The dedicated Passive comparison view follows that separate durable
run and retains an explicit refit action after completion. When a validated result exists, the
risk-scaled historical test appears immediately after the page heading, followed by a compact
expandable explanation and supporting diagnostics; the build/refit surface moves to the bottom.
The full comparison heading remains on Performance, where no interactive risk test replaces it.
Without a validated result,
the required build surface remains first. The run is bound to the exact reviewed daily-return
series and catalog version. It does not
use the current portfolio-relative factor z-scores as ETF targets. Instead, the analytics
layer compounds portfolio and proxy returns to identical public-factor observation dates,
estimates Market, Size, Value, Profitability, Investment, and Momentum loadings over an early
training interval, selects a long-only mix of at most five governed proxies, and freezes the
weights before evaluating later observations. Factor dates define the fit and freeze boundary;
after that boundary, selected-proxy prices and reviewed portfolio returns can extend the
holdout through the portfolio end date without later factor observations.

An explicitly typed illustrative demo is also eligible. Application startup reconstructs its
hypothetical portfolio and proxy paths from bundled observed returns, loads the bundled public
factor returns, and ensures every demo has a current fingerprint-bound replica before it is viewed.
No provider fallback is used for demo evidence. The result retains `hypothetical_historical`
lineage and appears through the same Passive comparison and Performance contracts. Dashboard reads
never initiate the fit.

Catalog `us_equity_index_proxies_v1` contains SPY, IWM, IVE, IVW, QUAL, MTUM, USMV, and VYM.
Catalog identity, sponsor, exposure-purpose text, and official product URL are versioned code;
the application does not store or imply live fee, yield, rating, liquidity, or suitability
claims. Candidate prices reuse the normalized adjusted-close cache. A fresh complete range
causes no Tiingo request, and symbols refresh sequentially when stale or incomplete. Missing
ranges lead stale correction-tail refreshes. Successful symbols are checkpointed to the durable
compilation, so its later retries never reacquire them even when the ordinary cache TTL expires.

Tiingo requests across benchmark, security history, public-source factor prices, and replica
prices share a persisted hourly/daily request ledger. A replica that exhausts local capacity or
receives an upstream 429 becomes `paused`, exposes completed/total, reused/fetched counts and a
retry time, then resumes automatically as the same compilation after the cooldown. A paused run
remains the portfolio's one active replica mutation; another build click cannot create a
competing run. Validated public-factor price fields are also range-cached and their adjusted
closes seed the normalized benchmark/replica cache.

At least 252 common public-factor intervals are required. The earliest 75% form training and
the latest 25% form a holdout of at least 63 observations. Selected weights are long-only,
sum to one, have a 5% minimum positive weight, and are capped at five instruments. Performance
shows proxy weights, factor-loading differences, holdout tracking error, correlation,
R-squared, geometric residual return, and cumulative portfolio/replica/SPY paths. The default
path spans the complete comparable history. A labeled freeze boundary changes the replica from
a muted dashed in-sample backcast to a solid out-of-sample holdout; a holdout-only control shows
the validation path rebased to zero. The synthetic mix is constant-weight and daily rebalanced.
Performance Key Statistics adds the passive replica beside SPY and the portfolio over the same
complete comparable dates and explicitly labels the replica's mixed backcast/holdout scope. A
separately dated table retains holdout-only comparison metrics. Residual return is not alpha or
an expected-return estimate. Failed acquisition, alignment, or solving preserves the prior
validated replica and exposes the sanitized problem state.

The no-body `POST /api/portfolios/{portfolio_id}/passive-replica-compilations` is the only
generation trigger. Portfolio-scoped latest status and compilation-ID polling endpoints are
read-only. Dashboard reads use stored results and never contact Tiingo or the public-factor
source. Stored replicas created before the holdout table derive those statistics from their
persisted cumulative paths on read, without provider access. Stored full-path replicas that
predate replica-volatility matching likewise derive the matched account path in memory, so the
SPY/Replica index selector does not require a refit or mutate the stored model.

### Leveraged passive historical scenario

A ready full-path passive replica unlocks a request-scoped workbench on Passive comparison. The
user chooses the configured broad-market ETF proxy or the frozen replica index, selects 25% to
300% constant daily exposure, can snap that exposure to the reviewed portfolio's realized
volatility, and supplies a 0% to 30% annual-effective margin rate. The initial 6% value is visibly
illustrative and editable, not a sourced market rate.

Analytics reconstructs aligned period returns from the stored complete cumulative paths. For each
observation, net scenario return is `exposure * passive return - borrowed share * periodic margin
rate`, where `borrowed share = max(exposure - 1, 0)` and
`periodic margin rate = (1 + annual margin rate)^(1/252) - 1`. Exposure resets on each observation;
cash below 100% earns no interest. A result that would reduce wealth to zero or below fails rather
than applying a loss floor.

The response contains the portfolio, unlevered source, and financed scenario paths; source,
portfolio, and scenario volatility; bounded volatility-match exposure; total return; maximum
drawdown; annualized tracking error; financing drag; and portfolio-minus-scenario return gap. The
replica path retains the in-sample backcast versus independent holdout boundary. The ETF path is
labeled as a proxy, not the exact index. The return gap is descriptive and is not called alpha.

While the exposure slider is moving, the scenario line follows with a transient chart-only
preview derived from the latest response's selected-source points under the declared formula
version. Preview work is limited to one update per animation frame. The summary and diagnostic
metrics remain visibly tied to the last verified response; a debounced request checks the final
assumption and replaces the preview. Unsupported formulas, mismatched sources, invalid bounds,
non-positive source wealth, and scenario losses at or below -100% produce no preview.

`POST /api/portfolios/{portfolio_id}/passive-leverage` is cache-only and request-scoped. It does
not contact a provider, refit the replica, mutate SQLite, or place assumptions or results in
browser storage. Margin calls, maintenance requirements, forced liquidation, varying rates,
taxes, spreads, fund fees, and rebalance turnover are not modeled.

### Versioned style-factor profile

As an advanced evidence path, the Factors view accepts one normalized CSV prepared by Codex,
an analyst, or a governed provider. Each current-security row uses
`profile_kind=holding`; optional scenario destinations use
`profile_kind=completion_sleeve`. Required columns are:

`symbol, name, profile_kind, sector, theme, country, beta, size, momentum,`
`residual_volatility, liquidity, value, growth, quality, leverage, dividend_yield`

An optional `instrument_kind` column may supply `equity`, `fund`, `cash`, `fixed_income`,
`derivative`, or `unknown`. A complete generated model requires a non-unknown canonical kind
before rebalancing; a partial analysis may retain `unknown` rather than infer from an ambiguous
brokerage label. The advanced disclosure links a visibly synthetic CSV template with the exact
import schema.

The attachment also requires a model ID, source label, exposure date, centering benchmark,
and score convention. Model IDs use `style_factor_proxy_vN`; source and score-convention text
cannot label the proxy licensed, official, historical, MSCI, or Barra output. Symbols must be
unique, text classifications must be present, and factor values must be finite between -5 and
+5. V1 accepts up to 250 holding rows and 25 completion sleeves. Completion sleeves use
`Diversified core` for both sector and theme so a concentrated candidate cannot evade caps.

Reviewed provided-model scores are enabled only when the evidence date is no more than 31
calendar days from the holdings snapshot and matching profiles cover 100% of positive value.
Generated evidence emits one profile for every positive holding and reports coverage per
factor. Its partial score divides the covered holdings' weighted contribution by that factor's
covered portfolio weight, remains visibly scoped to covered holdings, and has no band state.
Any negative-value position blocks this long-only capability. Sector, theme, and country
summaries are case-normalized security-level classifications, not fund look-through.
Factor-risk and specific-risk attribution remain unavailable because this contract contains
neither a factor covariance matrix nor security-specific risk forecasts.

The raw CSV is parsed in memory and discarded. After portfolio-specific coverage and freshness
validation, the API atomically replaces normalized model lineage and normalized profiles so
subsequent dashboard reads and factor scenarios remain deterministic. A factor scenario
additionally requires at least one approved destination with evidence for every enabled factor.
Current funds and cash are eligible but are not approved automatically; unapproved current
funds cannot receive increased weights. Reviewed `completion_sleeve` profiles may be preselected
because attaching them is already an explicit governed action. The solver minimizes one-way
turnover subject to editable long-only direct-security, fund/sleeve, approved-destination,
turnover, and enabled factor-band constraints. Direct-sector and direct-theme caps are
independent switches and are unavailable when an editable equity has a placeholder
classification. It emits no target portfolio when the solver fails or post-solve validation
finds a violation.

### Benchmark-comparison Performance report

When the configured benchmark passes the complete alignment gate, Dashboard opens with the
active-versus-passive decision summary rather than a strategy-only snapshot. Paired
strategy/benchmark return panels, the governed key-statistics list, the primary cumulative-
return chart, a qualified active-case readout, and read-only benchmark/evidence context lead
the default route. The existing current-portfolio snapshot follows in a visibly separate
section and never supplies or explains the historical return evidence. The paired return
panels show CAGR when both values are available and otherwise fall back to cumulative return;
they never manufacture a benchmark ending balance from account values and external flows.

Performance is the detailed paired report. A compact masthead and section index lead
into the full chart stack, with the standard linear cumulative-performance chart restored as
the first Growth view. A complete, always-visible `Metric | Benchmark | Strategy` catalog sits
beside the charts and contains the governed key statistics, supporting diagnostics, and
explicit unavailable-input reasons in stable decision-first order. The catalog appears once;
Methodology explains the contracts and gates without repeating it. Paired calendar-year rows,
benchmark coverage, and worst strategy drawdowns remain in the deeper report.

The supported comparison charts are cumulative wealth, true log wealth, ex-post
volatility-matched growth, paired calendar-year returns, a shared-bin complete-month
distribution, cumulative arithmetic daily active return, 126- and 252-observation rolling
beta, and 126-observation rolling volatility and rolling Sharpe. Strategy drawdown periods,
the underwater plot, and horizon quantiles remain strategy-only. The monthly active-return
heatmap uses the geometric wealth ratio between the aligned strategy and benchmark. Labels
use observation counts rather than calendar-month names because V1 does not have a governed
exchange-session calendar.

The comparison is atomic: `comparison_available` governs paired values and comparative
claims inside the Dashboard decision summary, the paired metric catalog, and comparative
charts. When the gate fails, Dashboard may still render the decision surface as an explicit
unavailable state, but no partial comparison appears unless the same aligned return pair
supports it. Benchmark evidence never upgrades the portfolio series from its reviewed daily-
valuation or date-level Modified Dietz status. Sharpe-family outputs retain the fixed 4.00%
annual effective risk-free assumption. Target-return-, trade-, exposure-, Sortino-, Omega-,
Kelly-, and risk-of-ruin-dependent outputs remain unavailable under their existing gates.

Key statistics use an explicit decision order rather than alphabetical order or accidental
API construction order: return edge versus benchmark (`active_return`, full-period
geometric), annualized alpha, Sharpe, maximum drawdown, annualized volatility, information
ratio, and beta. CAGR or cumulative return is already prominent in the paired return panels;
Calmar and the remaining relationship, rolling, tail, period-behavior, assumption, and
unsupported metrics follow as supporting diagnostics. The order remains stable when a
leading metric is unavailable so a missing benchmark or insufficient history stays visible
as a blocker to the primary decision. Genuine absolute return and risk measures may show
paired benchmark and strategy values. Alpha, beta, information ratio, active return, and
other relative measures are single strategy-versus-benchmark outputs; their merged comparison
context identifies the configured proxy as the reference and never implies an independent
benchmark-side relative metric.

Dashboard decision-statistic values use favorable, unfavorable, and neutral tones only when
the comparison has an analytical direction. Positive return edge, alpha, and information ratio
are favorable; higher Sharpe, shallower maximum drawdown, and lower annualized volatility than
the paired benchmark are favorable, with the inverse results unfavorable. Exact ties and beta
are neutral. Missing or gated evidence remains unavailable rather than receiving a directional
tone.

The Performance catalog includes a presentation-only metric-view builder. A bounded
fuzzy search matches metric names, keys, groups, and definitions; choosing a result pins it as
a removable, reorderable chip. One or more pins reduce the table to those metrics; their chip
order is the selected table order, while values, evidence statuses, and benchmark semantics
remain unchanged. Each chip exposes a pointer/touch grip and equivalent keyboard movement.
Every row in a pinned view exposes the same movement controls; row dragging provides a lifted
card that follows the pointer, leaves a stable source placeholder, animates displaced rows, and
shows a visible before/after insertion boundary. Dropping updates chip order immediately. The
grip remains inside the table boundary at wide and narrow widths. Drag completion does not
depend on the reordered source handle retaining pointer capture: global release, cancellation,
Escape, window blur, and document visibility loss all clear the floating state. Query text discovers metrics
but does not itself redefine the table. Removing the final pin or choosing `Clear all` restores
the complete catalog in governed decision order. The selected metric keys and their order are
stored in the versioned browser-local workspace profile for that portfolio. The view is not
named, API-backed, or synchronized; transient search text is not stored. Search and row-order
controls do not print, while the selected table view prints in user-authored order. This refinement is tracked in
`docs/exec-plans/completed/performance-metric-view-filters.md`.

The application supplies qualified evidence for judging whether active management earned
its keep; it does not quantify the user's time, taxes, concentration, or effort, claim that
the configured ETF proxy is the uniquely correct passive alternative, infer a monthly win
rate, or present returns as net of fees. Report-period text remains the static full-evidence
coverage label. Performance may add `range=all|1y|3y|5y` as a presentation filter over dated
Growth chart paths only; full-period metrics and precomputed tables remain unchanged and the
distinction is disclosed beside the control. The current Dashboard and tear-sheet page-role refinement is
tracked in `docs/exec-plans/completed/dashboard-decision-first-metrics-workspace.md`.

The active-case readout is favorable only when full-period geometric active return is
positive, strategy Sharpe is higher, paired drawdown or volatility evidence is available,
and neither available maximum drawdown nor annualized volatility is worse. A positive edge
with lower, equal, unavailable, or contradicted risk-adjusted evidence is labeled mixed and
uses a neutral treatment. A negative edge does not favor the active case. This is a summary
of observed performance evidence, not a measurement of effort or personalized advice.

When a complete passive replica is attached, cumulative wealth and true log wealth add one
continuous clay `Replica index` series across the full comparable interval; phase styling
remains in the dedicated replica workspace. Volatility-matched growth adds the same unchanged
replica path and a compact selector. SPY is the default target, and the user may instead scale
portfolio returns to replica-index realized volatility. SPY and the replica index remain
unscaled reference paths in either mode.

## Capability gates

| Capability | Required evidence |
|---|---|
| Allocation and concentration | Valid positions and positive total value |
| Historical risk and transitions | At least two non-cash holdings establish a 757-price exact-shared core; a shorter-history holding may join only at 10%+ portfolio weight, 90%+ standard-history coverage, and 85%+ core-date retention; otherwise it is excluded or the model falls back |
| Historical efficient frontier | Successful historical risk gate, finite same-window annualized arithmetic mean returns, sufficient return dispersion, and complete constrained solves |
| Deterministic current-snapshot shocks | Available proxy risk and at least one modeled non-cash holding |
| Automated factor compilation | Explicit user mutation, exact holdings fingerprint, backend Tiingo or configured normalized provider, typed source evidence, and atomic validation |
| Weighted style-factor exposure | Fresh reviewed complete profiles, or generated per-factor evidence with positive coverage and exact missing weight |
| Factor guardrail transition | Complete evidence for every user-enabled factor, canonical routing, at least one compatible user-approved current fund/cash or reviewed completion profile, valid available classification switches, and a post-validated feasible solve |
| Factor-risk attribution | Not implemented; requires factor covariance and security-specific risk forecasts |
| Performance estimate | Valid contiguous monthly history |
| Daily return history | Valid daily values, completed flow review, and no blocking issues |
| Detailed Performance | Complete reviewed daily return history |
| Paired benchmark report | Detailed Performance plus a completely aligned configured benchmark |
| Verified performance | Not implemented; requires provider return or exact valuation evidence |
| Tax-aware transition | Not implemented; requires lot-level cost basis |

### Risk interpretation and deterministic shocks

Risk compares each position's `modeled_capital_share`, renormalized within the modeled
universe, with its share of modeled portfolio variance. Positive-value portfolio share
remains separately visible so unsupported value and partial coverage are not hidden. The
view also exposes modeled annual volatility, effective risk contributors, largest modeled
contributor, modeled-value coverage, modeled diversification benefit, per-position
volatility priors, risk-share gaps, weighted average correlations, and typed observed-input,
assumed-input, limitation, and per-asset exclusion evidence. When data gates pass, it labels
`historical_shrinkage_v1` as medium-confidence historical adjusted-return evidence: up to
five calendar years of Tiingo `adjClose`, exact shared dates, simple daily returns,
Ledoit-Wolf shrinkage, and 252-return-period annualization. These are market-price returns,
not broker-verified account returns. If fewer than two assets pass, the complete
`proxy_covariance_v1` model remains a low-confidence fallback.

Risk also projects the exact selected-model correlation and annual decimal-return covariance
arrays that feed portfolio risk and the optimizers. The interface defaults to correlation and can
switch to covariance without recalculation. To keep portfolios of up to 250 positions
legible, the primary matrix includes at most the 20 largest modeled positions by modeled
capital share and discloses the total modeled-asset count and represented capital share.
`Show all` requests the complete ordered matrix on demand and opens a searchable,
two-dimensionally virtualized inspector. Omitted default-display positions remain in all
portfolio-risk, stress, and optimizer calculations; unsupported and historically ineligible
holdings never appear as invented zero-valued rows.
The matrix retains the selected model's provider, estimator, date window, observation count,
coverage, exclusions, or explicit low-confidence proxy fallback beside the values.

When exclusions identify missing or failed security history, Risk exposes one
portfolio-scoped `Fetch missing history` action beside the exclusion count. It resumes the
sequential cache fill, reuses successful entries, retries failures, reports aggregate
fetched/reused/failed/deferred counts, and reloads the dashboard projection. A normal browser
refresh never re-downloads successful assets; full re-fetch is an explicit operator-only
action.

Reviewed onboarding and updates create a durable security-history child for the current
revision. Collection state is distinct from historical-risk eligibility: a provider limit shows
`Waiting for market-data capacity`, processed/total securities, automatic resume time, and a
quota-aware estimate. The same child resumes from its symbol checkpoints after the reset or an
API restart. `Not eligible` appears only after collection completes and the exact-shared-date
gate still fails, with that gate stated visibly and no waiting estimate. Compatible fresh
adjusted-close ranges produced by factor preparation are reused before another request.
The global preparation surface is shown only while at least one task is non-ready. Once every
task is ready it disappears, while the existing compact ready notification can link to the newly
available result.

Snapshot Stress leads with a user-configurable decline from 1% through 60% in the configured
adjusted-close ETF proxy. For every supported positive-value non-cash holding, analytics estimates
beta with an intercept from the latest at most 252 exact matching daily security and benchmark
return intervals, requiring at least 126 and a fresh observation no more than seven calendar days
from the snapshot. The holding response is `beta * benchmark shock`, floored at -100% for a long
position, then current-value weighted over total positive portfolio value. Cash and missing
holdings remain unchanged. An aggregate result requires qualifying beta evidence for at least 90%
of positive non-cash value and exposes non-cash coverage, total modeled value, unchanged capital,
minimum observations, per-holding beta and impact, and every exclusion. The default dashboard
projection uses -30%; valid changes call a cache-only request-scoped backend endpoint and are not
persisted. The result is a one-step linear current-holdings sensitivity estimate, not a forecast,
probability, historical drawdown replay, VaR, worst-case bound, advice, or trade instruction.

Three fixed current-position shocks remain secondary concentration diagnostics: the largest
modeled non-cash holding at -30%, the largest up to three modeled non-cash holdings at -20%, and
all modeled non-cash holdings at -15%. Impacts use total positive portfolio value as the
denominator. Unsupported holdings remain unshocked and stay in that denominator. Position shocks
are attached only when risk is available and at least one modeled non-cash holding exists;
otherwise the scenario list is empty. They retain their instantaneous deterministic boundary.

### Historical efficient frontier

Rebalance Lab uses the same exact shared adjusted-close return matrix as
`historical_shrinkage_v1` (refit over the same dates when candidate assets are added; see
below) to compare the current modeled portfolio with fully invested,
long-only minimum-variance, maximum-Sharpe, and equal-risk-contribution risk-parity targets,
41 sampled minimum-variance portfolios across increasing historical arithmetic returns, and
160 deterministic feasible portfolios below the efficient boundary. Security mean simple
returns are annualized by 252 and remain linear in portfolio weights. Sharpe uses the disclosed
fixed 4.00% annual risk-free assumption. Every generated target respects the existing
diversified position cap; the current portfolio remains visible even when one of its weights
exceeds that policy or it falls below the boundary.

The interface labels the vertical axis `historical return`, never expected return or forecast
return. Clicking any feasible or frontier point updates exact risk, return, Sharpe, one-way
turnover, explanation, and full current-to-target weight and modeled-value changes. It also
exposes return and covariance methodology, window dates, shared observations, coverage, and
exclusions. The targets are ex-post analytical scenarios and omit taxes, tax lots, fees,
spreads, liquidity, market impact, and execution.

The allocation drill-down shows the 10 largest absolute changes by default and can expand every
modeled position in the same sorted ledger. The expanded list is internally scrollable and
keyboard focusable; the surface reports excluded holdings separately because the historical
model cannot assign them target weights.

A material holding with slightly less than the standard three-year history can remain in the
historical model only after two other holdings establish the standard core. The holding must be
at least 10% of total positive portfolio value, have at least 90% of the 757-price standard, and
retain at least 85% of the core's exact shared dates. The exception is shown by symbol and reason
beside the model evidence; it is not imputed or relabeled as a full three-year series.

When only `proxy_covariance_v1` is available, the application does not invent a return axis or
maximum-Sharpe portfolio. It keeps the existing covariance-only minimum-variance, equal-risk-
contribution, and hierarchical-risk-parity transition paths with an adjacent historical-return
gate.

### Candidate assets

Rebalance Lab lets the investor add tickers that the portfolio does not hold as candidate assets
for the historical frontier. Candidates are stored per portfolio, capped at 12, and fetched once
from the configured market-data source over the same window as the frontier (the demo window for
demo portfolios; the configured lookback for account portfolios). Dashboard reads use only the
local cache and never contact the source.

A candidate joins the modeled universe at exactly 0% current weight only when it shares every
date of the holdings' exact shared return window. Candidates missing dates, already held, not yet
fetched, or rejected by the source are listed by symbol with a plain-language reason and never
imputed. When at least one candidate is admitted, the frontier, feasible cloud, preset targets,
and Black-Litterman posterior are all solved over the widened universe, and the covariance is
refit over the same shared dates. The Risk page, concentration analysis, and risk-only
optimizations keep the holdings-only model; the current-portfolio point keeps its weights and
return, and its modeled volatility can therefore differ slightly from the Risk page, which the
frontier explainer states. If the widened problem has no stable solution, the holdings-only
frontier is shown and each candidate is listed as excluded with the solver message.

Candidate results are what-if scenarios, not recommendations to buy any asset. Removing every
candidate restores the original frontier. A portfolio update that makes a candidate a holding
removes it from the candidate list.

### User return views

When the historical security-return gate passes, selecting Maximum Sharpe opens a searchable
Black-Litterman return-view inspector beside the efficient-frontier chart. The investor can enter
an absolute annual expected-return assumption for any subset of modeled assets and select
confidence for every entered view. Rows start blank, and blank assets have no direct view.

Analytics combines those views with a neutral 4.00% annual prior using Black-Litterman posterior
return and covariance. The neutral prior is explicit because the application does not hold a
complete market-cap equilibrium universe and does not relabel current portfolio weights as market
weights. Confidence uses the Idzorek uncertainty mapping with fixed `tau = 0.05`. The posterior
feeds a complete fully invested, long-only posterior frontier under the same diversified position
cap. The interactive response contains 15 sampled frontier targets, 100 deterministic feasible
mixes, and posterior current, minimum-variance, maximum-Sharpe, and risk-parity projections.

Valid changes automatically update after a 450 ms pause. The browser aborts superseded requests,
guards against stale responses, and retains the last complete curve while a replacement is
running. Clearing every view immediately restores the original historical frontier without an
empty request. The chart draws the active posterior frontier, feasible cloud, presets, metrics,
and allocation drill-down from typed backend results. Historical comparison is off by default so
its wider return range cannot compress the posterior curve. A `Show historical frontier`
checkbox adds the dashed reference and expands the chart domain to both models. Return and Sharpe
labels change from historical/ex-post to posterior/expected while views are active.

The inspector shows current weight, user view, confidence, and latest posterior return for every
modeled asset; the existing allocation ledger shows target weight and modeled-value change for the
active selected portfolio. Submitted views and results are ephemeral and are not saved. They are
user assumptions, not application forecasts, provider research, recommendations, or trade
instructions.

For large modeled universes, the inspector can export a complete `return-views.csv` worksheet and
import the completed file. The portable columns are symbol, name, current-weight percent,
expected-return percent, confidence percent, rationale, source URL, and as-of date. Only expected
return and confidence enter analytics. Blank expected-return cells remain no-view rows. Import
validates the complete file against the active modeled universe before replacing browser drafts;
it never partially applies valid rows from an invalid file.

`Work in Codex` creates an explicit two-hour local handoff containing the same CSV, then opens
Codex desktop with an editable prefilled prompt. The prompt asks Codex to work with the investor,
forbids invented returns, and contains a scoped localhost completion request plus instructions for
returning to Rebalance Lab. The original browser polls only while that handoff is pending. A
completed file appears as `Codex draft ready` and still requires the investor to click Apply before
the existing debounced Black-Litterman request runs. Codex cannot approve or apply assumptions.

### Portfolio exports

Data & assumptions exposes four portable outputs without changing portfolio or model state:

- `Export balance history` emits `date,account_balance` only for the current revision of a
  non-demo portfolio with accepted daily account values.
- `Export daily performance` emits one row per normalized valuation date and exact-date joins for
  account values, reviewed external flows, portfolio returns, benchmark returns, tear-sheet paths,
  rolling diagnostics, and passive-replica comparisons. Optional evidence is blank rather than
  forward-filled, interpolated, or reconstructed.
- `Export holdings` emits the complete normalized holding snapshot plus portfolio weight and
  available holding-level risk fields.
- `Download full analysis` emits a ZIP containing a manifest and focused CSVs for portfolio and
  allocation summaries, holdings, performance and diagnostics, risk and stress evidence, factor
  evidence and compilation lineage, passive-replica evidence and compilation lineage,
  optimizations and frontier points, capabilities, preparation tasks, and validation issues.
  Every member retains a stable header when its dataset is unavailable.

For the current revision, the package requests the complete modeled-universe risk matrix through
the existing typed analytics projection. Archived packages retain the matrix saved in the
immutable dashboard envelope because the current-only price inputs are not part of revision
history; that saved projection may be compact when more than 20 assets were modeled.

The ZIP manifest identifies schema version, portfolio, exact revision, export and analysis times,
evidence status, demo lineage, and every included member. Current packages include current
normalized factor profiles when present. Archived packages contain only the typed dashboard
projection saved with that revision, so current-only evidence is represented by a header-only file
rather than silently borrowed from a later revision. Formula-shaped text is neutralized for
spreadsheet use; dates and numbers use stable locale-independent forms. The package is an
analytical handoff, not a statement, tax report, trade file, recommendation, or raw provider-data
export.

## Views

Every view is addressable under the selected portfolio and participates in browser history:

- `/portfolios/:portfolioId/home`: Dashboard
- `/portfolios/:portfolioId/performance`: Performance
- `/portfolios/:portfolioId/risk`: Risk
- `/portfolios/:portfolioId/exposures`: Factors
- `/portfolios/:portfolioId/passive-comparison`: passive-replica evidence
- `/portfolios/:portfolioId/transition`: Rebalance Lab
- `/portfolios/:portfolioId/data`: Data & assumptions

The explicit route wins over saved workspace state. The unscoped root restores a valid last
portfolio and view, then falls back to the first current API portfolio. Bounded query state is
inspectable: Risk accepts `holding`, Performance accepts `range`, and Data accepts `section`.
Invalid portfolio IDs and unsupported query values are visibly and canonically replaced.

The browser-local workspace profile persists the last portfolio/view, Performance range,
selectable holdings columns, metric-table keys/order, and named
portfolio-scoped factor-transition policy drafts. Drafts store assumptions only and must be
rerun after loading; results, targets, dollar changes, raw inputs, values, returns, credentials,
and provider data are never stored in the browser.

## Non-goals

- Brokerage login automation
- Third-party assistance obtaining or downloading authenticated Fidelity account information
- Trading or order generation
- Application-generated forward-looking expected-return forecasts or unconstrained
  maximum-Sharpe recommendations; explicit user-authored return assumptions remain supported
- Licensed Barra claims
- Factor-risk attribution without factor covariance and security-specific risk
- Public multi-tenant hosting
- Tax advice or personalized investment advice

## Acceptance criteria

- Standard synthetic Fidelity exports import without manual mapping.
- Displayed market values reconcile to the normalized holdings sum.
- Data and model limitations are adjacent to affected results.
- Risk places modeled-universe capital share beside modeled risk share, keeps positive-value
  portfolio share separate, exposes the evidence behind each modeled position, and labels
  the model as low-confidence proxy evidence.
- Risk exposes aligned historical-or-proxy correlation and annual covariance matrices with
  exact numeric cells, defaults to correlation, reports default-display truncation,
  represented capital share, window, estimator, observation count, and exclusions, exposes
  a searchable full-universe inspector, and never labels type-level fallback assumptions as
  historical asset co-movement.
- Rebalance Lab exposes a same-window historical portfolio map only when the three-year
  security-return gate passes; current, minimum-variance, maximum-Sharpe, risk-parity, frontier,
  and feasible points reconcile to typed backend weights, while proxy fallback never emits a
  plausible-looking return curve.
- Rebalance Lab's Maximum-Sharpe return-view inspector remains blank by default, accepts only
  explicit modeled-symbol assumptions and confidence, automatically replaces stale posterior
  frontiers after a debounce, and returns no adjusted target when the historical gate, posterior
  solve, or capped frontier fails. The adjusted frontier owns the chart scale by default; the
  historical curve and combined scale appear only after an explicit comparison checkbox.
- Return-view CSV import rejects unknown or duplicate symbols, missing columns, excessive rows or
  direct views, invalid percentages, non-UTF-8 or oversized files, and never partially changes
  browser drafts. Codex handoffs accept only loopback browser origins, use an expiring scoped
  token, return a draft rather than an approved model, and write no return-view state to SQLite.
- Portfolio downloads preserve exact revision and evidence lineage. Daily-performance joins use
  exact dates, unavailable package datasets retain stable headers, spreadsheet-sensitive text is
  neutralized, and no download contains raw Fidelity inputs, account identifiers, provider bodies,
  credentials, or ephemeral return-view and factor-guardrail scenarios.
- Deterministic shocks reconcile to current normalized market values, keep unsupported
  positive-value holdings unshocked but in the denominator, and never use forecast,
  probability, VaR, or trade-instruction labels.
- Benchmark stress accepts only a -1% through -60% ETF-proxy decline, uses current-value-weighted
  betas from 126 to 252 exact aligned adjusted-close return intervals, requires 90% positive
  non-cash coverage, floors long-position loss at -100%, leaves and discloses missing capital, and
  remains a request-scoped linear sensitivity estimate rather than a forecast or historical replay.
- The full detailed Performance report appears only for complete reviewed daily returns or the
  explicitly typed illustrative demo. Sharpe-
  family metrics visibly disclose the fixed 4.00% annual effective risk-free assumption;
  paired metric rails and comparative charts appear only with completely aligned Tiingo evidence
  for imported accounts or the fixed bundled observed-return snapshot for demos; comparison
  windows are labeled accurately; target-return-, trade-,
  exposure-, Sortino-, Omega-, Kelly-, and risk-of-ruin-dependent outputs remain unavailable.
- Dashboard opens with the active-versus-passive goal and question, then presents paired
  CAGR-or-cumulative return panels, the seven governed key statistics, the primary cumulative
  chart, a qualified evidence readout, and read-only benchmark context. The current-portfolio
  snapshot follows under a visibly separate heading and is never used to infer performance.
- Performance uses a compact masthead and section index, restores the linear
  cumulative-performance chart as the first Growth view, and keeps one complete, always-visible
  `Metric | Benchmark | Strategy` catalog beside its charts. Key statistics and supporting
  diagnostics retain decision-first order and unavailable states without duplication in
  Methodology.
- Absolute paired metrics use only supported aligned-pair values. Relative metrics are
  strategy-versus-benchmark outputs and never imply a benchmark-side alpha, beta, information
  ratio, active return, or similar value.
- Full-period geometric `active_return` is never labeled annualized. The application does not
  add an unsupported date filter, passive dollar counterfactual, win rate, net-of-fees claim,
  or unconditional verdict about whether the user's effort was worthwhile.
- Passive comparison exposes ETF-proxy or replica-index constant exposure only when a complete
  comparable replica path exists. The volatility-match action, annual margin assumption,
  borrowed share, financing drag, tracking error, drawdown, and total return reconcile to the
  request-scoped backend path. A formula-version-gated chart-only preview may follow exposure
  movement, but it never supplies those metrics and is replaced by the backend result. The
  scenario is not persisted, does not alter Performance, and never labels the remaining return
  gap alpha or a recommendation.
- The prominent Performance methodology callout is removed. The technical return
  method remains explicit in analytics and API contracts, while the Dashboard presents its
  flow-adjusted estimate boundary once in plain language under Methodology instead of
  repeating a method label below charts. Benchmark proxy lineage, fixed risk-free assumptions,
  and affected analytical disclosures remain visible on screen and in print.
- Paired calendar rows contain only the shared report interval, mark partial years, and
  never fill a benchmark value from a future provider observation.
- Risk targets are long-only and sum to one within numerical tolerance.
- Historical performance never appears when history validation fails.
- Automated compilation is durable, import/update-triggered or explicitly refreshed, and
  snapshot-bound; terminal source,
  payload, and fingerprint failures preserve the prior valid model. Source-specific gaps are
  stored as unavailable estimates rather than invented defaults. Dashboard reads never call
  an upstream source.
- Reviewed models still require complete positive-value coverage. Generated partial factors
  show covered-holdings-only scores, exact missing weight, no policy status, and unlicensed
  portfolio-relative proxy labels rather than historical returns, expected returns, official
  z-scores, or factor-risk shares.
- The Factors interface distinguishes analysis-ready from rebalance-ready and keeps the
  normalized CSV available as a secondary advanced path.
- A partial generated model may expose a scoped scenario only when every enabled factor has
  complete current-holding evidence and every approved destination has those same factors.
  Omitted factors and unavailable classification caps remain explicit.
- Factor guardrail targets are long-only, sum to one, satisfy every submitted cap, core
  minimum, turnover limit, and factor band, and disappear entirely when the solver fails.
- The complete repository passes `make check`.
