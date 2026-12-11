# Ulcer-index mix optimizer

Status: Completed
Started: 2026-12-11
Completed: 2026-12-11

## Outcome

Let an investor ask which starting mix of a hypothetical demo's assets (held assets plus admitted
candidates) would have had the shallowest, shortest drawdowns over the active analysis window,
and see that mix both inside the Performance page's what-if panel and as a named, off-frontier
preset on the Rebalance frontier.

## Non-goals

- Persisting found mixes or turning them into new demo portfolios.
- Searching account portfolios, whose history is their evidence rather than a simulation.
- Forecasting, or presenting a hindsight-fitted mix as a recommendation.
- Adding the found mix to the stored dashboard payload or to `frontier.portfolios`.

## Evidence and constraints

- The ulcer index is path-dependent, so it cannot come from the mean-variance frontier's
  covariance. The objective is the quarterly-rebalanced simulation the what-if panel already
  uses, restated in numpy (`analysis/ulcer_mix.py`) and proven equal to the governed simulator
  and tear sheet by a parity test; reported figures are always recomputed through the governed
  pipeline on the rounded weights.
- The search is a deterministic multistart (equal weight, the current mix, each capped vertex,
  three fixed spreads) through SLSQP under long-only bounds, a position cap, and a 100% total.
  The answer is never worse than the best start, weights are reported at 0.1% resolution, and
  the result carries the start count, simulated-path count, and convergence flag.
- The Rebalance frontier point is computed on the frontier's own symbol axis, expected returns,
  and covariance (the same model the Black-Litterman route rebuilds), so it plots on the same
  axes and can be compared with the nearest frontier mix at the same volatility, including that
  mix's own simulated ulcer index.
- Stability is a second solve on the most recent half of the same price matrix; nothing is
  fetched. The what-if route reports the benchmark's ulcer index and return per unit of ulcer
  (CAGR divided by ulcer index) so all three table columns come from the same server math.

## Milestones

- [x] `optimize_ulcer_mix` with parity, determinism, cap, and infeasible-cap tests.
- [x] `POST /api/portfolios/{id}/what-if-mix/optimize` returning weights, found and stored
  outcomes, stability, the frontier point, left-out candidates, and an unlevered what-if result;
  tests prove nothing is persisted and that the found ulcer index replays through the what-if route.
- [x] Option A: search card in the what-if panel with objective toggle, position cap, filled and
  highlighted weights, ulcer rows, a drawdown-from-peak chart view, and a Rebalance link.
- [x] Option B: Smoothest ride chip on the Rebalance frontier, drawn off-frontier with a guide to
  the frontier at the same volatility, with an outcome table, objective toggle, stability line,
  and the allocation table filled from the found weights.
- [x] Spec, README, reliability, tests, contract fingerprint.

## Acceptance criteria

- Weights respect the cap and total 100%; an infeasible cap or short window fails with a reason.
- A dashboard read after a search is unchanged.
- `make check` passes.

## Progress log

- 2026-12-11: Built analytics, route, both panels, tests, and docs in one pass.
- 2026-12-11: Verified in the browser on the 75% SPY demo (Jan 2023 – Dec 2026, 988 days):
  the Performance search found a 0.9% ulcer index against 2.5% stored (12 starts, 3,823 paths,
  stability shift 9.8%) and filled the weights; the Rebalance chip plotted the mix off-frontier
  at 5% volatility with the frontier guide, outcome table, and filled allocation.

## Decision log

- 2026-12-11: Leverage stays out of the search request; the found mix fills the what-if weights
  and the existing leverage controls apply on top.
- 2026-12-11: "Return per unit of ulcer" is CAGR divided by the ulcer index, defined here since
  the governed tear sheet reports no such ratio.
- 2026-12-11: Cross-page links are plain page links; the receiving page starts fresh and the
  user re-runs the search there, since nothing is persisted.

## Validation commands

```bash
uv run pytest tests/test_ulcer_mix.py tests/test_what_if_mix_optimize_api.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx src/components/performance/WhatIfMixPanel.test.tsx
make check
```

## Remaining external inputs

None.
