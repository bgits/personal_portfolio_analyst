# Demo passive replica

Status: Completed
Started: 2026-07-19
Completed: 2026-07-19
Archived: 2026-07-19

## Outcome

Every eligible illustrative historical portfolio should open with a validated passive
factor-loading replica already attached. The replica uses the existing governed ETF-proxy
catalog, six-factor historical regression, deterministic subset selection, frozen weights, and
chronological holdout. It remains separate from SPY and from current-snapshot style scores.

The demo portfolio return series is derived from its fixed observed adjusted-close matrix rather
than persisted as reviewed account evidence. The passive-replica lifecycle must therefore accept
that explicitly typed `hypothetical_historical` series without weakening the reviewed-account
contract. Startup is the mutation boundary; dashboard GET requests remain cache-only.

## Non-goals

- Treating the hypothetical portfolio as an observed account or cash-flow-reviewed history
- Matching the current portfolio-relative style-score display directly to ETF scores
- Replacing SPY with the fitted replica
- Bundling provider prices, factor observations, or fitted demo weights in Git
- Calling the replica a recommendation, custom index, buy-and-hold portfolio, or forecast

## Milestones

- [x] Resolve demo daily returns through the fixed historical-scenario loader.
- [x] Let the existing compiler consume an explicit typed series while retaining fingerprinting,
  train/holdout gates, persistence, and prior-result preservation.
- [x] Reuse a complete fixed proxy cache without credentials; require a configured provider only
  when proxy rows are missing.
- [x] Ensure every eligible demo portfolio has a current replica during application startup and
  skip duplicate runs with the same series fingerprint.
- [x] Update demo copy so preparation is automatic and the completed result appears through the
  existing Passive comparison and Performance consumers.
- [x] Add backend cache-only automatic-preparation and frontend hypothetical-demo regressions.
- [x] Complete the full validation harness and live browser acceptance.

## Acceptance criteria

- An eligible demo with complete candidate prices produces a ready persisted replica without a
  manual build action or a market-data credential.
- The result uses `historical_factor_replica_v1`, the governed eight-proxy catalog, six historical
  factor loadings, an earlier training interval, and a later holdout.
- The stored result retains `hypothetical_historical` lineage and never claims reviewed-account
  performance.
- Repeated startups with an unchanged input fingerprint do not refit or fetch factors again.
- Missing demo return or proxy history yields a typed blocker; it never fabricates a replica.
- Passive comparison and Performance receive the same stored result through `DashboardData`.
- Dashboard GET requests perform no provider request, factor fetch, or database mutation.
- Only synthetic financial values appear in committed tests, and `make check` passes.

## Decision log

- 2026-07-19: Reuse the historical factor-loading replica rather than inventing a second
  snapshot-style matching model. It already provides common-date factors, deterministic proxy
  selection, and independent holdout evidence.
- 2026-07-19: Treat an explicitly labeled hypothetical historical daily series as eligible model
  input while preserving the stricter reviewed-account boundary for ordinary portfolios.
- 2026-07-19: Prepare demo replicas at startup so sample accounts are complete on first view;
  retain explicit POST/refit support and cache-only dashboard reads.
- 2026-07-19: A fixed historical demo may reuse complete stale cache rows without credentials
  because its observation end is immutable. Missing rows still require the provider mutation.

## Progress log

- 2026-07-19: Loaded the governed proxy ranges from the normalized local-main cache into the
  active worktree database and completed the live demo fit without provider calls. The ready
  result retains hypothetical lineage, a chronological holdout, six loading differences, and a
  complete comparison path for Passive comparison and Performance.
- 2026-07-19: Completed `make check` with 269 Python tests, 160 frontend tests, production build,
  publication safety, API-contract alignment, and real-browser smoke passing. The live dashboard
  projects the stored result as ready and current.
