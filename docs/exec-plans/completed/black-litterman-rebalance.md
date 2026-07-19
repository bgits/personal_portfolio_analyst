# User return views with Black-Litterman allocation

Status: Completed (superseded by `black-litterman-frontier-integration.md`)
Started: 2026-07-16
Completed: 2026-07-16
Archived: 2026-07-19

## Outcome

Add a third Rebalance Lab mode that lets an investor enter an annual expected-return view for
any historically modeled holding, state confidence in each entered view, and generate a
transparent long-only target allocation from Black-Litterman posterior returns and covariance.
The workflow must make the user's assumptions visibly separate from historical evidence and
must never present the result as the application's forecast, a recommendation, or an executable
trade instruction.

V1 uses absolute views only: examples include `AAPL will return 12%` or `XYZ will return -8%`.
Blank rows mean that the user has no direct view on that holding. Black-Litterman propagates the
entered subset through the same exact historical covariance matrix already governed for Risk and
the historical frontier. The prior is a neutral return equal to the product's fixed 4.00% annual
risk-free assumption because the application does not have a complete market-cap equilibrium
universe and must not mislabel current portfolio weights as market weights. View uncertainty uses
the Idzorek confidence mapping and `tau = 0.05`. Posterior estimates feed the existing capped,
fully invested, long-only maximum-Sharpe solver.

## Non-goals

- Generating, recommending, or auto-filling expected returns
- Calling user-entered assumptions historical returns, product forecasts, or provider research
- Supporting relative views, basket views, market-cap priors, shorting, leverage, or custom
  covariance in V1
- Persisting views, scenario results, or a reusable investment policy
- Adding tax lots, taxes, fees, spreads, liquidity, market impact, or trade execution
- Running Black-Litterman against proxy covariance or holdings that failed the historical
  adjusted-return gate
- Reimplementing posterior estimation, covariance, or optimization in React

## Evidence and constraints

- The mode is available only when `historical_shrinkage_v1` has at least two aligned modeled
  assets and the exact return matrix remains available through the existing local cache.
- Inputs are annual decimal total-return assumptions. The browser presents percentages and sends
  normalized decimals.
- At least one view is required. A view must be between -100% and +300%; confidence must be
  between 1% and 99%. Symbols must be unique and belong to the current modeled universe.
- The prior is 4.00% for every modeled asset. It is a neutral no-excess-return baseline, not a
  market-implied return estimate.
- The picking matrix contains one identity row per entered absolute view. Omitted assets receive
  no direct row but may receive a posterior update through covariance with viewed assets.
- Idzorek uncertainty is `omega_i = tau * ((1 - confidence_i) / confidence_i) *
  P_i Sigma P_i^T`, matching the PyPortfolioOpt Black-Litterman contract.
- Posterior return and covariance use the Black-Litterman linear solves. Failed, singular,
  non-finite, underfilled, or cap-breaking results return an explicit unavailable state and no
  plausible target weights.
- Results are ephemeral request/response data. They are not written to SQLite and must not appear
  in logs.

## Visual thesis

A calm belief-entry ledger: one continuous analytical sheet where current weights, user views,
confidence, posterior returns, and target weights read left to right without a dashboard-card
mosaic. Green marks the generated target, graphite anchors the current portfolio, and warm
warning copy keeps assumptions distinct from evidence.

## Content plan

1. Mode orientation and historical-model readiness
2. Compact assumption strip for modeled assets, entered views, neutral prior, and position cap
3. Editable per-asset ledger with blank-by-default annual-return inputs and confidence controls
4. Explicit `Build allocation` action with validation and dirty-result state
5. Posterior portfolio metrics, current-to-target allocation changes, evidence, exclusions, and
   analytical boundary

## Interaction thesis

- Switching into Return views uses the existing short page entrance and preserves the other
  Rebalance modes' state.
- Editing any return or confidence immediately marks the prior result stale and removes target
  values until the user explicitly rebuilds the allocation.
- A completed solve reveals posterior and target columns together with a restrained fade-and-rise;
  inputs remain editable for fast comparison.

## Interface contract

Rebalance Lab adds `Return views` beside `Risk targets` and `Factor guardrails`. The working
surface lists every historically modeled symbol in current-weight order. Each row includes:

- symbol and holding name;
- current modeled weight;
- optional annual expected-return percentage;
- confidence select with plain-language levels and exact percentages;
- after a successful solve, the Black-Litterman posterior return, target weight, and signed
  modeled-value change.

Blank expected-return inputs are labeled `No view`. Confidence is disabled for blank rows. The
primary action states how many views will be used and remains disabled when no valid view exists.
The surface reports input errors adjacent to the action without issuing a request.

A successful result leads with posterior expected return, modeled volatility, posterior Sharpe,
and full-target one-way turnover. The same ledger then reveals posterior and allocation output.
The evidence footer names the historical dates, exact shared observations, Ledoit-Wolf
covariance, 4.00% neutral prior, `tau = 0.05`, Idzorek confidence, position cap, and excluded
holdings. It states that the scenario omits taxes, costs, lots, liquidity, and execution.

When historical evidence is unavailable, Return views shows a locked surface explaining that
forward assumptions still require governed historical covariance. It does not fall back to
`proxy_covariance_v1`.

## Milestones

- [x] Audit the product, reliability, security, Rebalance, historical-risk, optimization, API,
  and frontend seams.
- [x] Review the PyPortfolioOpt Black-Litterman prior, absolute-view, Idzorek-confidence,
  posterior-return, and posterior-covariance contracts.
- [x] Record the visual, interaction, analytics, privacy, and solver contract in this plan.
- [x] Add typed view requests, posterior rows, result metrics, evidence, and unavailable gates.
- [x] Implement deterministic Black-Litterman posterior estimation and capped long-only
  allocation in analytics.
- [x] Add a local API endpoint that loads the same cached historical inputs without persisting
  or logging the submitted views.
- [x] Implement the responsive accessible Return views ledger and explicit solve interaction.
- [x] Add Python, API, frontend, documentation, responsive, reduced-motion, and print coverage.
- [x] Run targeted tests, `make check`, and browser validation.

## Acceptance criteria

- One or more absolute views produce finite posterior returns and covariance aligned to the
  complete modeled symbol axis.
- Higher confidence moves the directly viewed asset's posterior return closer to the submitted
  return than a lower-confidence version of the same view, all else equal.
- Omitted assets are accepted and can change only through covariance propagation; the API never
  invents or auto-fills a direct view.
- Successful target weights are finite, long-only, sum to one, respect the governed position
  cap, and reconcile portfolio metrics and modeled-value changes.
- Proxy covariance, insufficient history, unknown or duplicate symbols, invalid percentages,
  singular posterior systems, and solver failures never return plausible target weights.
- The browser performs no covariance, posterior, or optimization calculation.
- Editing a submitted view clears the prior result and requires an explicit rebuild.
- Desktop and mobile layouts keep every input and output legible without document overflow.
- The UI states the neutral prior, confidence semantics, historical covariance window,
  exclusions, position cap, and non-recommendation boundary beside the result.
- Submitted views and results are not persisted, logged, or sent to any provider.
- All committed financial fixtures remain synthetic and `make check` passes.

## Decision log

- 2026-07-16: Add Return views as a third explicit Rebalance mode so forward assumptions never
  alter or relabel the historical Risk targets surface.
- 2026-07-16: Support absolute per-asset views and per-view confidence in V1. Relative and basket
  views remain future scope.
- 2026-07-16: Use a neutral 4.00% prior rather than current weights, historical means, or a
  fabricated market-cap prior. The product does not currently hold the equilibrium-universe data
  required to make a market-implied claim.
- 2026-07-16: Use `tau = 0.05` and Idzorek confidence uncertainty to match the documented
  PyPortfolioOpt semantics. Since tau cancels under this uncertainty construction, keep it fixed
  and visible rather than exposing a low-value tuning control.
- 2026-07-16: Feed posterior returns and posterior covariance into the existing capped long-only
  maximum-Sharpe solver. Do not use unconstrained `bl_weights`, which can conflict with the
  product's diversification and long-only rules.
- 2026-07-16: Keep views request-scoped and ephemeral. No database schema or scenario persistence
  is added.

## Progress log

- 2026-07-16: Completed repository and documentation audit, selected the neutral-prior and
  Idzorek-confidence contract, and scoped the return-view ledger plus typed backend seam.
- 2026-07-16: Added typed absolute-view requests, Black-Litterman allocation responses,
  deterministic posterior return and covariance linear solves, stable unavailable gates, a local
  POST endpoint, and analytics/API coverage for confidence sensitivity, partial views, unknown
  symbols, historical gating, capped weights, and ephemeral results.
- 2026-07-16: Added Return views to Rebalance Lab with blank-by-default per-asset annual-return
  inputs, per-view confidence, stale-result clearing, posterior metrics, target weights,
  modeled-value changes, evidence, exclusions, privacy copy, responsive paired rows, reduced
  motion, and print behavior.
- 2026-07-16: Browser validation used a synthetic three-asset, 799-return historical model.
  Three explicit views at 80%, 60%, and 40% confidence produced a 200 response, posterior metrics,
  capped long-only targets, and linked dollar changes. Editing a submitted view removed every
  stale output. The 390 px layout had equal document scroll and client widths, and desktop and
  mobile consoles had zero warnings or errors.
- 2026-07-16: `make check` passed with 193 Python tests and 90 frontend tests, plus Ruff,
  formatting, TypeScript, ESLint, documentation, architecture, and production-build validation.

## Validation commands

```bash
uv run pytest tests/test_black_litterman.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx
make check
make dev
```

## Remaining external inputs

- Cross-browser and assistive-technology review before claiming production accessibility
- Product or legal review before presenting user-authored forward-return scenarios in a hosted
  consumer release
- A governed market-cap equilibrium universe if a future version should offer a market-implied
  prior instead of the explicit neutral prior
