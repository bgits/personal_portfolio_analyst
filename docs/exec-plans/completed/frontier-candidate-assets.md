# Frontier candidate assets

Status: Completed
Started: 2026-12-10
Completed: 2026-12-10

## Outcome

Let an investor add tickers they do not hold as candidate assets in Rebalance Lab and see how the
historical efficient frontier, preset targets, and Black-Litterman posterior change when the
optimizer may use them. Candidates widen only the frontier universe; the holdings risk model,
concentration analysis, and risk-only optimizations are untouched.

## Non-goals

- Forecasting candidate returns, recommending any candidate, or ranking candidates.
- Changing the Risk page covariance, proxy risk model, or factor analysis for candidates.
- Fetching provider data during dashboard reads, or bundling fetched candidate prices.
- Candidates for portfolios without historical return evidence (the frontier gate must pass).
- Factor profiles for candidate funds; factor scenarios keep their existing universe.

## Evidence and constraints

- `build_historical_risk_model` already produces the exact shared-date return matrix; candidates
  are admitted only when they cover every shared date, so no imputation enters the frontier.
- Adding assets at zero weight changes the Ledoit-Wolf refit, so the current point's modeled
  volatility can differ slightly from the Risk page. The frontier detail and the UI disclose this
  rather than reusing the holdings covariance for a mixed universe.
- Dashboard composition is read-heavy; candidate prices are read from `security_prices` under the
  configured provider, and only the explicit replace route fetches through the Tiingo quota gate.
  The demo-only record-correction registry is not applied to candidates because they share the
  account holdings cache and corrections are disclosed only for demo scenarios.
- Demo portfolios use the fixed demo window; account portfolios use the configured lookback to
  the snapshot date, matching holdings history.

## Milestones

- [x] Phase 1: `extend_historical_model_with_candidates` in analytics; `candidate_prices` through
  `build_dashboard`, `_frontier_analysis`, and `analyze_black_litterman`; typed
  `candidate_symbols` and `candidate_exclusions` on `EfficientFrontierAnalysis`; solver fallback.
- [x] Phase 2: `frontier_candidates` table (migration 5), repository list/replace, symbol-level
  history sync helper, `PUT /api/portfolios/{id}/frontier-candidates`, cache-only reads in the
  dashboard and Black-Litterman routes, held-symbol rejection, cleanup on portfolio update,
  contract fingerprint and web types.
- [x] Phase 3: candidate panel on the Rebalance page with add/remove, status, and exclusion
  reasons; candidate tags in the allocation ledger and explainer; CSV export flag; product spec and
  README updates; web and API tests.

## Acceptance criteria

- With no candidates, dashboard output is identical to before (ignoring generation time).
- Adding candidates leaves `risk` and `optimizations` byte-identical and keeps the current point's
  weights and return; the frontier symbol axis gains candidates at 0% current weight.
- Candidates missing shared dates, already held, unfetched, or rejected by the source appear in
  `candidate_exclusions` with a reason and never in `symbols`.
- Dashboard and Black-Litterman reads never call the provider; only the replace route fetches.
- Return views can target an admitted candidate; base and posterior frontiers share one axis.
- Removing all candidates restores the original frontier points.
- `make check` passes.

## Progress log

- 2026-12-10: Built all three phases in one pass. Analytics invariants are covered by
  `tests/test_frontier_candidates.py`; the route, cache-only reads, held-symbol rejection, and
  missing-source behavior by `tests/test_frontier_candidates_api.py`; the panel by two new
  Rebalance page tests. Contract fingerprint regenerated.
- 2026-12-10: Review pass removed the demo-only record-correction wrapper from candidate fetches,
  made the Black-Litterman route reuse the dashboard's admitted candidate set, suppressed quota
  deferrals into a visible "not fetched" state, and added a seeded-demo API case.
- 2026-12-10: Real-browser check on the custom 75% SPY demo (existing scratch database migrated to
  schema version 5): adding GLD and TLT fetched 758 cached closes each, both were admitted at 0%
  weight, `risk` and `optimizations` were byte-identical to the baseline, the current point kept
  its return (modeled volatility 12.10% to 12.21%, as disclosed), a GLD return view solved over the
  widened axis, and removing both restored the original frontier points exactly.

## Decision log

- 2026-12-10: Refit the covariance over the widened universe instead of bordering the holdings
  matrix, and disclose the small volatility shift. Mixing estimators would misstate the frontier.
- 2026-12-10: Fall back to the holdings-only frontier when the widened solve fails, listing every
  candidate as excluded with the solver message, rather than hiding the frontier.
- 2026-12-10: Reject held symbols at the API with a 422 instead of silently dropping them.

## Validation commands

```bash
uv run pytest tests/test_frontier_candidates.py tests/test_frontier_candidates_api.py \
  tests/test_analysis.py tests/test_black_litterman.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx
make check
```

## Remaining external inputs

None beyond the already configured market-data key; candidates without a configured source are
shown as unfetched rather than modeled.
