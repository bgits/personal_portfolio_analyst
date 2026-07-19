# High-return, lower-Sharpe demo

Status: Completed
Started: 2026-07-19
Completed: 2026-07-19
Archived: 2026-07-19

## Outcome

Add a second selectable demo account named `Demo High Return Low Sharpe`. It uses observed
dividend- and split-adjusted Tiingo closes over the same July 3, 2023 through July 10, 2026
interval as the existing demo, compares against SPY, and uses the same quarterly-rebalanced
hypothetical-portfolio builder. Its fixed 30% AVGO, 50% MSFT, and 20% QQQ starting allocation
produces a higher historical return than SPY with a lower Sharpe ratio on that interval.

The scenario was selected ex post from a fixed public candidate universe to demonstrate why
absolute return and risk-adjusted return can disagree. It remains labeled
`hypothetical_historical`; it is not observed account performance, representative evidence, a
forecast, or a recommendation.

## Selection contract

- Source of truth: read-only normalized Tiingo adjusted closes in local main.
- Candidate universe: the existing public demo securities plus the governed passive-replica ETF
  catalog; no private portfolio symbols or customer evidence.
- Required coverage: one identical 758-price calendar for every candidate and SPY.
- Construction: exactly three positive positions in 10-percentage-point increments, fixed starting
  weights, a $250,000 normalized initial value, and rebalancing after the first close of each
  calendar quarter.
- Success gate: annualized return at least three percentage points above SPY and Sharpe at least
  0.15 below SPY, using the product's fixed 4% annual effective risk-free assumption.
- Runtime rule: freeze the selected manifest in code. Never rerun the screen, randomize weights, or
  tune the account when the application starts.

## Non-goals

- Claiming that ex-post selection is investable, repeatable, predictive, or free of selection bias
- Committing observed prices, raw provider responses, or provider-derived daily paths to Git
- Inferring performance from ending holdings, cost basis, or current account evidence
- Replacing SPY with the fitted passive replica; the replica remains a separately scoped comparator
- Adding runtime optimization, account-specific security selection, or trade instructions

## Milestones

- [x] Validate exact-date completeness and uniqueness for the fixed public candidate universe.
- [x] Run a reproducible three-asset grid screen and confirm the selected manifest through the
  production hypothetical-portfolio and Sharpe implementations.
- [x] Replace the single global demo manifest with a typed scenario registry and portfolio-specific
  resolution.
- [x] Seed both demo accounts idempotently, including when a database already contains the first
  demo or a user account.
- [x] Make dashboard, performance, risk, security-history, Rebalance, Black-Litterman, benchmark
  stress, and passive-replica inputs resolve the selected demo's own evidence.
- [x] Filter synthetic factor profiles to the selected scenario's actual holdings.
- [x] Prepare a fingerprint-current passive replica automatically for the new account and expose it
  through the existing Passive comparison and Performance contracts.
- [x] Add synthetic-fixture tests for manifest separation, atomic loading, startup idempotency,
  factor-profile scope, SPY lineage, and holdings/path reconciliation.
- [x] Update product, architecture, security, reliability, and historical-demo documentation.
- [x] Validate the live local account and run `make check`.

## Acceptance criteria

- `/api/portfolios` lists both canonical demo names exactly once and in a stable order.
- Selecting the second account produces only AVGO, MSFT, and QQQ modeled holdings, with ending
  quantities, prices, and market values derived from the same observed matrix as its daily path.
- Dashboard and Performance compare the second account against the observed SPY ETF proxy on the
  exact common interval.
- The second account's full-period return exceeds SPY while its Sharpe ratio is below SPY; its
  volatility and drawdown make that tradeoff intelligible.
- Both demo accounts can coexist without sharing the wrong holdings, return path, factor profiles,
  or passive-replica fingerprint.
- The second demo's passive replica is stored and ready without a user action when the required
  public caches are complete.
- Missing prices fail closed per selected scenario; no synthetic price or return fallback appears.
- Dashboard GET requests remain cache-only and `make check` passes.

## Decision log

- 2026-07-19: Use a fixed three-asset, 10%-increment screen rather than random weights. This makes
  the selection inspectable and prevents restart-to-restart drift.
- 2026-07-19: Choose AVGO/MSFT/QQQ because the manifest clears both directional gates with visible
  margins and tells a coherent concentration/volatility story.
- 2026-07-19: Keep SPY as the primary benchmark. The style-factor passive replica is still generated
  automatically, but it does not redefine the user's requested S&P comparison.
- 2026-07-19: Resolve scenarios by canonical seeded name and legacy aliases rather than adding a
  persistence migration. Demo names are system-owned, and the typed registry is the only mutation
  and routing authority.
- 2026-07-19: Reuse the existing eight-symbol cache sync because every second-scenario asset is
  already in the first scenario's fixed public manifest. Sync remains deduplicated and bounded.

## Progress log

- 2026-07-19: Confirmed every fixed candidate has 758 unique observations on the exact shared date
  axis. The ignored local audit notebook executed top to bottom and independently reconciled the
  screen with the production portfolio builder and Sharpe formula.
- 2026-07-19: Added the scenario registry, portfolio-aware evidence loading, two-account startup
  seeding, factor-profile filtering, tests, and documentation. The live API seeded the new account
  into the active database without a provider request.
- 2026-07-19: Live validation confirmed the new account beats SPY on CAGR, trails SPY on Sharpe,
  uses SPY/Tiingo lineage, reconciles its ending positions to its final daily value, and has a ready
  hypothetical-historical passive replica.
