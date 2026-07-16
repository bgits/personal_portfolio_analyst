# Historical efficient frontier in Rebalance Lab

Status: Implemented
Started: 2026-07-15
Completed: 2026-07-15

## Outcome

Add a responsive, evidence-labeled efficient-frontier workspace to Rebalance Lab so an
investor can compare the current modeled portfolio with a long-only minimum-variance
portfolio and an ex-post maximum-Sharpe portfolio. The chart must make the risk/return
tradeoff inspectable, link each selected scenario to its allocation changes, and preserve the
product boundary that a historical fit is neither an expected-return forecast nor an
investment recommendation.

The frontier is available only when the existing historical security-risk gate succeeds.
It uses the exact shared Tiingo adjusted-close return matrix that feeds Ledoit-Wolf covariance,
annualized arithmetic mean security returns from that same window, the existing fixed 4.00%
annual risk-free assumption, and the optimizer's governed long-only position caps. A proxy-
covariance portfolio can still use the existing risk-only paths, but it does not receive a
plausible-looking return frontier or maximum-Sharpe result.

## Non-goals

- Predicting future security returns or presenting a capital-market forecast
- Inferring returns from current holdings, market values, cost basis, account performance, or
  the configured portfolio benchmark
- Treating the maximum-Sharpe fit, minimum-variance allocation, or any frontier point as a
  recommendation, suitability determination, order, or executable trade instruction
- Adding shorting, leverage, taxes, tax lots, transaction costs, spreads, liquidity, or
  user-authored constraints
- Reimplementing optimization, covariance, or expected-return calculations in JavaScript
- Persisting frontier scenarios or making provider calls from dashboard reads

## Evidence and constraints

- Historical eligibility already requires at least two non-cash holdings with 253 exact shared
  adjusted-close dates, a recent as-of price, finite simple returns, and a valid Ledoit-Wolf
  covariance estimate.
- The frontier reuses that exact observations-by-assets matrix. Security return estimates are
  annualized arithmetic means (`mean daily return * 252`), which are linear in portfolio
  weights but particularly sensitive to the selected historical window.
- Sharpe uses `(annualized arithmetic return - 4.00%) / modeled annual volatility`. The 4.00%
  value is an explicit fixed assumption and not sourced live market data.
- Feasible portfolios are fully invested, long-only, and use the existing diversified position
  cap. The current portfolio remains visible even when it falls outside that feasible policy
  set.
- The curve starts at the constrained global minimum-variance portfolio and samples minimum-
  variance portfolios across increasing target returns. Failed or non-finite solves are omitted;
  the surface is unavailable rather than silently substituting weights when the complete curve
  cannot be established.
- Analytics owns observations, expected returns, solves, metrics, weights, labels, and gates.
  React renders the typed projection and owns only selection and chart inspection state.

## Interface contract

Rebalance Lab's Risk targets mode opens with one dominant frontier workspace rather than a
metric-card grid. A compact scenario rail selects Current portfolio, Minimum variance, or
Maximum Sharpe. The selected point, metrics, and allocation change list update together.

The chart includes:

- annualized modeled volatility on the horizontal axis and annualized historical arithmetic
  return on the vertical axis;
- a continuous efficient-frontier line with visible minimum-variance and maximum-Sharpe marks;
- a distinct current-portfolio mark connected to the selected scenario by a restrained guide;
- pointer and keyboard inspection of sampled frontier portfolios with exact risk, return, and
  Sharpe values;
- an adjacent explanation of the selected point, historical window, observation count,
  covariance estimator, risk-free assumption, cap, coverage, and exclusions;
- responsive chart sizing, large tap targets, non-color labels, print-safe output, and reduced-
  motion behavior.

Below the plot, a linked allocation comparison shows the largest current-to-target weight and
dollar changes for the selected scenario. The full target is shown, not the existing 27%
transition path, and its one-way turnover is explicit. Current portfolio selection shows no
proposed changes.

When historical-return evidence is unavailable, the page keeps the existing covariance-only
risk paths and adds a clear frontier gate explaining that a return axis and maximum-Sharpe
portfolio cannot be derived from proxy assumptions.

## Milestones

- [x] Audit the governing product, architecture, design, security, reliability, Rebalance,
  risk-model, optimizer, API, and frontend seams.
- [x] Review the PyPortfolioOpt plotting reference and retain its useful full-frontier,
  minimum-variance, and tangency-portfolio concepts without copying its static rendering.
- [x] Record the visual, content, interaction, evidence, and solver contract in this plan.
- [x] Extend historical risk output with the aligned return matrix required by the frontier,
  without exposing raw price history to the browser.
- [x] Add typed constrained frontier, current/minimum-variance/maximum-Sharpe scenarios,
  return methodology, and explicit unavailable gates.
- [x] Add deterministic analytics and API tests for feasibility, curve shape, point metrics,
  evidence lineage, proxy fallback, and solver failure.
- [x] Implement the responsive accessible frontier workspace, scenario selection, linked
  allocation comparison, and evidence inspector.
- [x] Add frontend regressions for ready and unavailable states, selection, chart semantics,
  and exact evidence copy.
- [x] Synchronize the active V1 scope, product design, reliability, security, quality, and
  methodology disclosures.
- [x] Run `make check`; browser-validate desktop, mobile, keyboard, overflow, responsive
  transitions, and the console; and inspect the reduced-motion and print style contracts.

## Acceptance criteria

- An eligible historical model returns a finite constrained frontier with monotonically
  nondecreasing target return, a minimum-variance first point, and typed scenario portfolios.
- Every frontier weight vector is long-only, sums to one within tolerance, and respects the
  governed cap. Point volatility and return reconcile to the exact covariance and annualized
  mean-return inputs.
- Minimum variance has no higher modeled volatility than any sampled frontier point. Maximum
  Sharpe has no lower sampled Sharpe than the plotted frontier within solver tolerance.
- The current point uses current modeled-universe weights and is never forced into the
  frontier's allocation caps.
- Proxy covariance, insufficient history, non-finite inputs, and solver failures never emit a
  plausible-looking maximum-Sharpe portfolio or return frontier.
- The browser performs no covariance, expected-return, or optimization calculation.
- Scenario selection updates the emphasized point, exact metrics, explanatory copy, and
  current-to-target weight/dollar changes without a network request.
- The surface names historical arithmetic return, the fixed 4.00% risk-free assumption,
  historical date range, observations, covariance estimator, modeled coverage, exclusions,
  and long-only cap next to the result.
- The page states that full targets are ex-post analytical scenarios and omits taxes, costs,
  lots, liquidity, and execution.
- The plot remains legible without color, is keyboard and touch operable, respects reduced
  motion, has no document-level overflow at 390 px, prints clearly, and produces no console
  errors or warnings.
- All committed financial fixtures remain synthetic and `make check` passes.

## Decision log

- 2026-07-15: Gate the return frontier on the governed historical security-return model. Do
  not invent expected returns for `proxy_covariance_v1`.
- 2026-07-15: Use same-window annualized arithmetic means because portfolio expected return
  must remain linear in weights; label the result historical and ex-post throughout.
- 2026-07-15: Reuse the product's fixed 4.00% annual risk-free assumption so Sharpe semantics
  do not vary across Performance and Rebalance.
- 2026-07-15: Keep the solve in Python/SciPy and use Recharts only as a responsive rendering
  and inspection layer.
- 2026-07-15: Show full scenario targets and exact one-way turnover in the frontier drill-down;
  retain the older 27% risk-only transition paths as an explicit fallback surface.

## Progress log

- 2026-07-15: Extended the governed historical-risk result with its aligned observation matrix
  and added deterministic constrained minimum-variance, maximum-return, maximum-Sharpe, and
  target-return solves. A 41-point solve is requested; individual unstable points are omitted
  and the complete surface is gated when too few stable points remain.
- 2026-07-15: Added typed API projections for the current portfolio, minimum variance, maximum
  Sharpe, sampled frontier points, full allocation changes, exact one-way turnover, historical
  window, risk-free assumption, cap, modeled coverage, exclusions, and explicit unavailable
  reasons.
- 2026-07-15: Rebuilt Risk targets as a chart-led Rebalance workspace with three linked scenario
  tabs, exact metrics, pointer and keyboard curve inspection, allocation rails, responsive
  stacking, horizontal mobile scenario navigation, reduced-motion behavior, and print styling.
  Proxy-only accounts retain the prior risk-only paths and receive no synthetic return axis.
- 2026-07-15: A synthetic live model produced 319 aligned returns and 40 stable frontier points.
  Browser checks verified selection and linked metrics, Arrow-key curve inspection, no console
  warnings or errors, no document overflow at 390, a 354 by 350 px mobile chart, a scrollable
  touch scenario rail, compact navigation at 1280, and the full two-column chart/evidence layout
  at 1440 px.
- 2026-07-15: `make check` passed with 181 Python tests and 86 frontend tests, plus lint, type,
  documentation, architecture, and production-build validation.

## Validation commands

```bash
uv run pytest tests/test_optimization.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run
make check
make dev
```

Live browser validation covered Rebalance at 390, 1280, and 1440 px, scenario selection,
keyboard curve inspection, linked allocations, document overflow, and the console. Targeted
frontend regressions cover ready and unavailable evidence states, exact labels, scenario and
scrubber state, while the stylesheet supplies touch, reduced-motion, and print behavior.
