# Complete Rebalance Lab in the illustrative demo

Status: Completed
Started: 2026-07-17
Completed: 2026-07-17
Archived: 2026-07-19

## Outcome

Make the bundled illustrative portfolio demonstrate Rebalance Lab's complete Risk targets
workspace on a fresh local installation. The demo must pass the same governed three-year
security-return gate as a user portfolio so the page renders the portfolio map, efficient
frontier, feasible mixes, Current, Minimum variance, Maximum Sharpe, and Risk parity presets,
and the Maximum-Sharpe return-view editor.

The fix belongs in the synthetic demo evidence, not in the analytical gate. Deterministic
security-level adjusted-close paths will be generated in process for the demo's non-cash
holdings, aligned through the demo snapshot, and passed through the existing Ledoit-Wolf,
frontier, feasible-sampling, and Black-Litterman code paths. Synthetic paths must stay outside
the shared Tiingo cache and remain visibly illustrative in API evidence and Rebalance UI copy.

## Root cause

The demo already seeds synthetic holdings, account-level daily returns, monthly performance,
and factor profiles. It does not seed security-level adjusted-close series. Historical risk
therefore falls back to `proxy_covariance_v1`, correctly suppressing the efficient frontier and
Maximum-Sharpe workflow because fewer than two holdings pass the 757-price exact-shared gate.

## Non-goals

- Weakening the 757-price exact-shared-history requirement or solver gates
- Deriving security returns from current values, cost basis, account returns, or the benchmark
- Persisting synthetic demo prices in SQLite or mixing them with normalized Tiingo cache rows
- Fetching Tiingo data for the demo, depending on a credential, or changing user portfolios
- Changing optimizer constraints, risk-free assumptions, return-view behavior, or trade limits
- Presenting synthetic paths as observed market history, forecasts, recommendations, or trades

## Data and analytical contract

- Generate one deterministic weekday adjusted-close path for every supported positive-value
  non-cash demo holding over more than 757 exact shared dates ending at the demo snapshot.
- Use distinct drift, market-cycle, and idiosyncratic components with bounded finite daily
  changes so the covariance estimate is stable and the annualized return cross-section has
  enough dispersion for the constrained frontier.
- Scale each path to the demo holding's snapshot price without changing its return series.
- Mark every series with a synthetic-demo provider identifier and translate that provenance
  into explicit observed-input, methodology, limitation, and provider labels.
- Route demo dashboards and demo Black-Litterman requests through those in-memory series.
  Dashboard reads for user portfolios remain cache-only and unchanged.
- Short-circuit provider synchronization for demo portfolios so lifecycle startup and explicit
  refreshes cannot fetch or overwrite synthetic evidence.

## Visual thesis

Preserve the existing restrained, chart-led Rebalance workspace and add only one unmistakable
illustrative-data signal. The efficient frontier remains the dominant visual; synthetic
provenance appears as utility evidence rather than a competing panel.

## Content plan

1. Existing Rebalance Lab heading and Risk targets / Factor guardrails mode switch
2. A visible `Illustrative data` marker in the complete portfolio-map workspace
3. Existing Current, Minimum variance, Maximum Sharpe, and Risk parity scenario rail
4. Existing frontier, feasible cloud, exact metrics, evidence, and allocation drill-down
5. Synthetic provider, methodology, and limitation text adjacent to the modeled evidence
6. Existing Maximum-Sharpe return-view editor and analytical boundary

## Interaction thesis

- Selecting a named preset, feasible mix, or frontier point keeps driving the shared metrics,
  chart guide, and allocation ledger with no new interaction pattern.
- Selecting Maximum Sharpe continues to open the return-view inspector and uses the same
  debounced request, stale-response protection, and clear-to-baseline behavior.
- The illustrative marker remains stable across selections so users can explore freely without
  mistaking scenario changes for observed or recommended allocations.

## Milestones

- [x] Trace the unavailable UI state through the API, historical-risk gate, and demo seed.
- [x] Record the data, provenance, visual, interaction, and no-provider-call contract.
- [x] Add deterministic aligned demo security-price generation.
- [x] Route demo dashboard, risk-matrix, and Black-Litterman reads through in-memory demo prices.
- [x] Prevent demo lifecycle synchronization from calling the market-data provider.
- [x] Add explicit synthetic evidence and a visible Rebalance illustrative-data marker.
- [x] Add backend regressions for gate passage, frontier completeness, deterministic provenance,
  cache isolation, and the demo Maximum-Sharpe request.
- [x] Add frontend regression coverage for the complete demo portfolio map and model selector.
- [x] Synchronize product, architecture, security, reliability, and active V1 documentation.
- [x] Run focused tests, `make check`, and browser validation of the demo Rebalance page.

## Acceptance criteria

- A fresh database's demo dashboard returns `historical_shrinkage_v1` with more than 750 shared
  return observations and an available efficient frontier.
- The demo frontier contains 41 efficient points, 160 feasible portfolios, and Current, Minimum
  variance, Maximum Sharpe, and Risk parity presets with finite reconciled metrics and weights.
- Selecting Maximum Sharpe in the demo exposes the return-view editor, and a valid demo view
  produces an available request-scoped posterior frontier.
- Demo paths are deterministic, finite, positive, exactly aligned, snapshot-bounded, and end at
  the synthetic holding prices.
- No demo price is written to the Tiingo cache, no demo refresh calls a provider, and user
  portfolio history loading remains unchanged.
- Risk and Rebalance surfaces visibly identify the data as illustrative and never identify the
  synthetic paths as Tiingo observations.
- The historical gate, optimizer policy, proxy fallback, and unavailable states remain covered
  and unchanged for non-demo portfolios.
- `make check` passes and the demo Rebalance page has no browser console errors or overflow at
  desktop and narrow widths.

## Decision log

- 2026-07-17: Fix the demo evidence rather than bypassing or weakening analytical gates.
- 2026-07-17: Keep synthetic security paths in process and outside the provider cache so shared
  symbols such as VTI, MSFT, and QQQ cannot contaminate a user portfolio's Tiingo evidence.
- 2026-07-17: Exercise the production historical-risk, frontier, feasible-sampling, preset, and
  Black-Litterman paths instead of returning a handcrafted demo frontier projection.
- 2026-07-17: Preserve the existing Rebalance composition and interactions; add only the
  provenance needed to keep the complete demo truthful.

## Progress log

- 2026-07-17: Added eight deterministic 790-price synthetic security paths ending at the demo
  snapshot prices. The unchanged historical-risk gate produces 789 shared returns, 95% modeled
  value coverage after the disclosed cash exclusion, a complete 41-point efficient frontier,
  160 feasible portfolios, and all four named presets.
- 2026-07-17: Routed demo dashboard, full risk-matrix, refresh, and Black-Litterman requests
  through in-memory demo series. Integration coverage proves that startup and explicit refresh
  do not call a provider and that no synthetic row enters the Tiingo security cache.
- 2026-07-17: Added illustrative portfolio-map, synthetic-return, synthetic-window, and
  synthetic-baseline language while preserving historical labels for user portfolios. Desktop
  and 390 px browser checks covered the complete map, scenario rail, Maximum-Sharpe editor,
  responsive stacking, and a console with zero errors or warnings.
- 2026-07-17: `make check` passed with 227 Python tests, 23 repository-skill checks, 109 frontend
  tests, lint, formatting, TypeScript, ESLint, documentation, architecture, publication safety,
  and the production build.

## Validation commands

```bash
uv run pytest tests/test_api.py tests/test_analysis.py tests/test_security_history.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx
make check
make dev
```
