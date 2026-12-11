# What-if mix

Status: Completed
Started: 2026-12-10
Completed: 2026-12-10

## Outcome

Let an investor edit the starting weights of a hypothetical demo, including candidate assets, and
see how that mix would have performed against the stored mix and SPY over the active analysis
window, without changing the stored demo.

## Non-goals

- Persisting what-if mixes or turning them into new demo portfolios.
- What-if mixes for account portfolios, whose history is their evidence.
- Forecasting; the simulation is ex post over the same observed window.

## Evidence and constraints

- `build_quarterly_rebalanced_hypothetical_portfolio` and `calculate_strategy_tear_sheet` are
  pure functions over an exact shared price matrix, so a what-if re-simulation costs well under a
  second and needs no storage.
- Candidate assets are already cached for the frontier; a candidate joins the what-if universe
  only when its cached dates match the demo's exact date axis.

## Milestones

- [x] `POST /api/portfolios/{id}/what-if-mix` with typed request validation and a tear sheet
  result; demo-only, nothing persisted.
- [x] `WhatIfMixPanel` on the Performance page with weight inputs, scale-to-100% and reset,
  debounced auto-run with stale-response guards, a metrics comparison, and a three-line chart.
- [x] Spec, README, tests, contract fingerprint.
- [x] Leverage (25% to 300%) and annual borrow rate controls that apply the shared
  constant-exposure financing model to the what-if path, with effective exposure per asset,
  borrowed share, and financing drag.

## Acceptance criteria

- Weights that do not total 100% or name a symbol outside the universe are rejected with a reason.
- The result's window matches the stored demo's window; a later dashboard read is unchanged.
- `make check` passes.

## Progress log

- 2026-12-10: Built the route, panel, tests, and docs in one pass.
- 2026-12-10: Verified in the browser on the custom 75% SPY demo over a Jan 3, 2022 to Dec 9,
  2026 window: a 40/30/20/10 SPY/BDMIX/BPLSX/AQMIX mix simulated within the debounce and showed
  87.9% cumulative against 72.8% for the stored mix and 61.7% for SPY, with Sharpe 1.00 against
  0.59; a later dashboard read was unchanged.

- 2026-12-10: Added leverage. The financing formula moved to
  `analysis/constant_exposure.py` so the Passive comparison workbench and the what-if panel share
  one model and one set of bounds. Prefilled weights now use largest-remainder rounding so the
  untouched mix totals exactly 100% and can be levered without editing a weight. Verified in the
  browser over Jan 2, 2020 to Dec 9, 2026: the untouched mix at 150% exposure and a 6% borrow
  rate ran without editing a weight and showed 191.8% cumulative against 143.7% stored and
  145.5% SPY, with a 65.1% financing drag against a 256.9% zero-cost levered path and a -39.3%
  maximum drawdown against -27.5%.

## Decision log

- 2026-12-10: Keep results ephemeral, like return views, so the stored demo stays the single
  source of truth and no persistence or revision semantics are added.
- 2026-12-10: Prefill with today's modeled weights rather than the scenario's declared starting
  weights, since the dashboard already carries them and the panel labels them as "Today".

- 2026-12-10: Model leverage as a separate exposure multiple on a 100% mix, not weights above
  100%, so the mix validator, the scale button, and the shared financing model stay unchanged
  and the borrowed share is explicit.

## Validation commands

```bash
uv run pytest tests/test_what_if_mix_api.py
pnpm --dir apps/web test -- --run src/components/performance/WhatIfMixPanel.test.tsx
make check
```

## Remaining external inputs

None.
