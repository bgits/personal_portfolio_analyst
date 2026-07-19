# Historical market-data demo

Status: Completed
Started: 2026-07-18
Completed: 2026-07-19
Archived: 2026-07-19

## Outcome

Upgrade the illustrative portfolio from independently generated return paths to one versioned
hypothetical historical scenario whenever a complete local Tiingo adjusted-close snapshot is
available. The scenario uses a fixed public symbol manifest, fixed initial weights, a disclosed
quarterly-rebalancing convention, and one exact price matrix to derive the model portfolio's
daily values, ending holdings, broad benchmark, historical risk, and Rebalance inputs. The
Dashboard therefore answers `Are you beating passive?` with coherent beta, alpha, drawdown, and
holdings evidence instead of tuned synthetic drift.

The historical scenario remains a simulation, not observed account performance. It is labeled
`hypothetical_historical`, keeps provider and date lineage, and never claims cash-flow review,
broker verification, a recommendation, or representative results. The observed matrix is now the
only demo performance source. If it is incomplete, performance and every price-derived comparison
remain unavailable rather than switching to synthetic paths.

## Non-goals

- Reconstructing a user's historical performance from current holdings, quantities, or cost basis
- Selecting symbols or weights from a private portfolio or from whichever rows happen to exist in
  one local database
- Randomizing weights at runtime or repeatedly searching weights until a preferred verdict appears
- Fetching market data during a dashboard GET
- Persisting raw Tiingo responses or committing observed provider prices to Git
- Claiming that adjusted-close model shares are broker positions or that the simulation includes
  fees, taxes, slippage, or intraday execution
- Bundling or redistributing Tiingo-derived historical prices in Git

## Evidence and constraints

- The existing demo portfolio daily returns are generated independently from the market function
  that drives its synthetic benchmark and security histories. Changing security-level beta
  coupling therefore cannot repair the primary portfolio-versus-benchmark beta.
- The normalized main database has complete three-year SPY and governed public-proxy coverage.
  Several existing illustrative symbols require an explicit cache fill before the fixed scenario
  is complete; acquisition must use the existing backend adapter, shared quota ledger, and
  normalized adjusted-close cache.
- The authoritative reviewed-account contract remains cash-flow-derived daily values. A model
  portfolio built from prices needs a separate typed evidence state throughout analytics, API,
  persistence compatibility, and React.
- The repo's security boundary permits normalized local price caching but only synthetic financial
  fixtures in Git. Public or bundled redistribution of Tiingo-derived values remains out of scope.
- Historical adjusted closes are total-return proxies. A fixed model portfolio may use them for a
  disclosed ex-post simulation, but the ending holdings are modeled exposures rather than a
  brokerage reconstruction.

## Milestones

- [x] Add the versioned scenario manifest and a deterministic pure-analytics builder for quarterly
  rebalanced hypothetical daily values and ending model holdings.
- [x] Add cache-only service loading that requires the entire scenario matrix and uses SPY through
  the standard benchmark alignment path.
- [x] Add an explicit harness mutation that fills only the fixed public demo symbol cache through
  the existing Tiingo adapter and quota coordinator.
- [x] Add `hypothetical_historical` series/point evidence states and plain-language presentation
  that distinguishes observed prices from hypothetical account performance.
- [x] Make Risk and Rebalance copy identify the observed-price illustrative scenario.
- [x] Clarify the full-period cumulative verdict and hide the unavailable-relative-measures note
  when the comparison gate is complete.
- [x] Add pure analytics, cache-completeness, API unavailable/upgrade, provider-isolation, and
  frontend evidence-copy tests using synthetic test prices only.
- [x] Validate the historical scenario against the read-only main database without emitting
  holdings, balances, weights, returns, or raw provider rows in diagnostics.
- [x] Update architecture, product, design, security, reliability, provider, and V1-plan contracts.
- [x] Run `make check`.

## Progress log

- 2026-07-19: Extended the single manifest into a typed two-scenario registry for
  `Demo High Return Low Sharpe`. Each seeded demo now resolves its own holdings and observed path,
  while the sync deduplicates their shared public symbols. The selection and multi-demo acceptance
  details live in `docs/exec-plans/completed/high-return-low-sharpe-demo.md`.
- 2026-07-19: Runtime testing showed the worktree API had no local price cache and therefore drew
  the synthetic fallback even though local main contained the complete observed matrix. Imported
  only the fixed normalized public-symbol rows into the active database, verified the live API now
  reports SPY/Tiingo/`hypothetical_historical`, and removed synthetic performance fallbacks from
  the service contract.
- 2026-07-19: Verified that the live ending holdings reconcile both to their observed ending prices
  and to the final hypothetical portfolio value. Completed `make check` with 268 Python tests, 160
  frontend tests, production build, publication safety, API-contract alignment, and real-browser
  smoke passing.
- 2026-07-18: Filled the fixed eight-symbol local cache through the quota-coordinated Tiingo
  adapter, validated the cache-only historical scenario against the main database without
  printing financial values, and confirmed its benchmark beta passes the realistic demo gate.
- 2026-07-18: Completed the implementation with 270 Python tests, 160 frontend tests, production
  build, publication safety, API-contract alignment, and the real-browser smoke journey passing
  under `make check`.

## Acceptance criteria

- A complete fixed cache produces the same deterministic model portfolio on every request and
  restart, with no dashboard-time provider request or cache write.
- Portfolio daily values, ending holdings, benchmark, historical covariance, efficient frontier,
  and benchmark stress all use the same fixed observation window and normalized price matrix.
- The historical demo's portfolio beta is calculated from the model portfolio and SPY paths rather
  than from unrelated generators.
- The historical demo is visibly labeled as a hypothetical historical simulation using observed
  adjusted-close market prices; it is never labeled cash-flow reviewed or presented as actual
  investor performance.
- The fixed manifest, weight sum, date range, full-matrix requirement, and quarterly rebalance
  convention are validated and covered by tests. Missing one symbol or required observation causes
  one atomic unavailable state across portfolio performance, SPY comparison, historical risk,
  Rebalance, Black-Litterman, and benchmark stress.
- A clean empty database seeds the illustrative interface but makes no return or benchmark claim
  until the complete observed matrix is available.
- The explicit sync harness is sequential, quota-coordinated, backend-only, cache-normalized, and
  privacy-safe. Raw provider responses and credentials never enter output or Git.
- The Dashboard verdict calls the return edge cumulative/full-period, and the relative-measures
  warning appears only when comparison evidence is actually unavailable.
- Only synthetic financial values appear in committed tests and `make check` passes.

## Decision log

- 2026-07-18: Use observed historical adjusted closes but call the resulting portfolio a
  hypothetical historical simulation. Real securities and prices do not turn constructed weights
  into observed account performance.
- 2026-07-18: Freeze symbols, initial weights, dates, and quarterly rebalancing in a versioned
  manifest. Do not use runtime randomness, current database contents, or end-of-period holdings to
  choose historical exposure.
- 2026-07-18: Reuse the existing illustrative symbol set, excluding the post-start listing and cash
  from the price-driven sleeve, so the scenario has one complete three-year matrix without relying
  on private portfolio symbols.
- 2026-07-18: Require the full scenario cache before upgrading. Initially preserve the
  deterministic synthetic implementation as an atomic fallback until observed-price
  redistribution is licensed.
- 2026-07-18: Add an explicit cache-fill command rather than allowing a dashboard GET to contact
  Tiingo.
- 2026-07-19: Supersede the synthetic-fallback decision. Runtime evidence showed that visibly
  illustrative labeling did not prevent a generated path from looking like a holdings
  reconciliation error. Observed adjusted closes are now the only source for demo performance;
  missing history remains explicitly unavailable.
