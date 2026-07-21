# Bundled complete demo history

Status: Completed
Started: 2026-07-19
Completed: 2026-07-19
Archived: 2026-07-19

## Outcome

Make both illustrative demo accounts complete on the first local application start without a
market-data credential or runtime network request, while preserving the real historical behavior
of their securities and SPY. The repository carries one narrow, versioned matrix of daily adjusted
returns for the fixed demo holdings, SPY, and the governed passive-proxy catalog, plus the public
Kenneth R. French FF5 and momentum returns needed by the passive-replica fit.

Startup reconstructs normalized price indices from those returns and runs the existing quarterly-
rebalanced hypothetical-portfolio, performance, historical-risk, Rebalance, benchmark-stress, and
passive-replica pipelines. The security and benchmark returns are observed; the portfolio weights,
quarterly rebalancing, and ending holdings are hypothetical. Data sourced by Tiingo.

## Non-goals

- Publishing raw provider responses, volumes, fundamentals, credentials, or a broad securities
  dataset
- Changing provider-backed evidence for user-imported portfolios
- Presenting the constructed portfolios as observed accounts, representative results, forecasts,
  or recommendations
- Weakening exact-calendar, solver, fingerprint, or dashboard-read-only gates

## Evidence and constraints

- Git intentionally excludes SQLite state, so a complete clone cannot depend on a prefilled local
  database.
- The reviewed local Tiingo cache contains one complete 758-date matrix from July 3, 2023 through
  July 10, 2026 for all 15 required public symbols.
- The repository owner explicitly approved packaging this narrow demo-only derived return snapshot
  on 2026-07-19. A 2026-07-21 licensing review clarified that this product decision does not
  establish upstream permission to redistribute even the narrow snapshot; provider permission or
  replacement data remains tracked in
  `docs/exec-plans/inactive/third-party-data-redistribution.md`.
- Raw provider payloads remain discarded. The committed market file stores normalized simple daily
  returns only and is attributed to Tiingo.
- Passive comparison additionally requires public factor returns. The bundled FF5-plus-momentum
  source ends May 29, 2026; the frozen proxy performance path can extend through July 10 afterward.
- User-imported accounts retain the existing Tiingo or normalized-provider behavior.

## Milestones

- [x] Add a reviewed export harness for the fixed observed market-return and public factor-return
  snapshots.
- [x] Validate the exact 758-date, 15-symbol market matrix and reconstruct normalized price indices
  under an isolated `tiingo_demo_snapshot` provider namespace.
- [x] Prepare both demo passive replicas from bundled observed proxy returns and bundled public
  factor returns before the first dashboard read.
- [x] Preserve the two teaching outcomes: the primary demo beats SPY on return and Sharpe, while
  the concentrated demo beats SPY on return with a lower Sharpe ratio.
- [x] Verify SPY returns 76.58% cumulatively and approximately 20.72% annualized on the exact demo
  interval.
- [x] Replace synthetic-market copy with observed-input/hypothetical-portfolio lineage and Tiingo
  attribution.
- [x] Add clean-database, no-provider, provenance, scenario-separation, return-sanity, and passive-
  readiness tests.
- [x] Update product, architecture, design, security, reliability, operations, and repository-map
  documentation.
- [x] Run `make check`.

## Acceptance criteria

- A clean clone followed by the default startup exposes both demos with complete performance,
  benchmark, risk, Rebalance, benchmark-stress, and passive-comparison evidence.
- Startup and dashboard reads make no external request for demo evidence, even when
  `TIINGO_API_KEY` is unset.
- Bundled returns are deterministic, exact-calendar, versioned, attributed, and loaded only under
  the `tiingo_demo_snapshot` provider namespace.
- The observed SPY result is regression-tested against the exact frozen start/end return.
- All demo-facing lineage distinguishes observed security/benchmark returns from the hypothetical
  portfolio construction.
- User portfolios retain the existing provider-backed behavior and evidence gates.
- Repeated startups are idempotent and do not refit unchanged passive replicas.

## Progress log

- 2026-07-19: Initially implemented generated synthetic paths to satisfy offline completeness.
  Product review caught that the 11.40% synthetic SPY CAGR materially disagreed with the observed
  interval and therefore did not meet the intended real-history demo contract.
- 2026-07-19: Confirmed the observed cache has 758 identical dates for every required symbol. SPY's
  normalized path ends at 176.5804 from a 100 starting index, producing 76.58% cumulative return
  and 20.72% CAGR.
- 2026-07-19: Replaced the generated paths with bundled observed daily returns, added the public
  factor snapshot, restored hypothetical-historical copy, and added source attribution.
- 2026-07-19: Completed `make check` with the Python/frontend suites, production build,
  publication safety, API-contract alignment, and real-browser dashboard smoke passing.

## Decision log

- 2026-07-19: Store normalized daily returns rather than raw adjusted-close provider payloads. The
  application reconstructs a 100-based price index, preserving every return calculation while
  keeping the snapshot narrow and purpose-bound.
- 2026-07-19: Record the repository owner's explicit approval to publish this small demo-only
  Tiingo-derived snapshot and include the required attribution. Broader data packaging remains out
  of scope.
- 2026-07-19: Reuse the production analytics and passive-replica pipelines rather than storing
  precomputed metrics or weights, so every demo workspace remains exercised end to end.
- 2026-07-19: Retain `hypothetical_historical` lineage because observed security returns do not
  turn ex-post selected weights and quarterly rebalancing into an observed account.

## Validation commands

- `uv run pytest`
- `pnpm --dir apps/web test -- --run`
- `make lint`
- `make check`

## Remaining external inputs

None. Demo completeness does not depend on credentials, runtime network access, a provider account,
or a copied local database.
