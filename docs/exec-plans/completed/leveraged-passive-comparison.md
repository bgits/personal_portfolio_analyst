# Leveraged passive comparison

Status: Completed
Started: 2026-07-19
Completed: 2026-07-19

## Outcome

Add a request-scoped Passive comparison workbench that lets an investor choose either the
configured broad-market ETF proxy or the frozen replica index, vary its constant daily exposure,
match the reviewed portfolio's realized volatility in one action, and apply an explicit annual
margin-rate assumption to borrowing above 100% exposure.

The result should show whether a risk-scaled passive path came close to the portfolio's historical
return path without calling the residual true alpha, changing stored evidence, recommending
leverage, or hiding the financing assumption.

## Non-goals

- Recommending leverage, a fund, a margin provider, or a trade.
- Modeling maintenance requirements, margin calls, liquidation, taxes, spreads, fund fees,
  rebalance turnover, changing broker rates, or interest earned below 100% exposure.
- Persisting user assumptions or results in SQLite or browser storage.
- Replacing the configured benchmark, refitting the replica, or changing the governed
  Performance report.
- Calling the remaining return difference alpha, skill, or expected outperformance.

## Evidence and constraints

- The scenario requires a ready passive replica with a complete portfolio/replica/benchmark path.
  This preserves one exact comparable date axis and avoids browser-side reconstruction.
- Deterministic analytics owns cumulative-to-period conversion, realized volatility, constant
  exposure, financing drag, drawdown, and tracking error. React submits bounded assumptions and
  renders typed results; it does not recalculate returns.
- Exposure is bounded from 25% to 300%. The volatility-match action uses the portfolio-to-source
  realized-volatility ratio and visibly reports when the bounded range limits the match.
- Margin rate is bounded from 0% to 30% annual effective. The per-observation financing rate is
  `(1 + annual margin rate)^(1/252) - 1`, charged only on `max(exposure - 1, 0)`.
- Net scenario return for each aligned observation is
  `exposure * source return - borrowed share * per-observation margin rate`. Exposure is reset on
  every observation; a period that would reduce wealth to zero or below fails visibly.
- ETF mode uses the configured adjusted-return proxy path. Replica mode uses the frozen,
  constant-weight daily-rebalanced synthetic path and retains the fitted-backcast versus holdout
  boundary in the chart and copy.
- The initial 6% annual margin value is an editable illustrative assumption, not a live rate.
- The feature is local and request-scoped. It makes no provider request and writes no analytical
  or assumption state.

## Milestones

- [x] Add typed scenario request, result, point, and pure analytics contracts with formula tests.
- [x] Add a cache-only, request-scoped portfolio API and matching web transport declarations.
- [x] Place a focused replication workbench at the top of the validated Passive comparison result,
  before technical weights and loading diagnostics.
- [x] Add source selection, volatility-match action, exposure and margin controls, a responsive
  path chart, outcome metrics, loading/error states, and adjacent methodology disclosure.
- [x] Update product, architecture, design, reliability, security, and documentation-index sources.
- [x] Pass focused tests, the API-contract update, `make check`, and responsive smoke validation.

## Acceptance criteria

- A ready full-path replica can run ETF-proxy and replica-index scenarios over identical dates.
- At 100% exposure, a 0% margin rate reproduces the selected source path within numerical
  tolerance; no borrowing cost is charged at or below 100%.
- Above 100%, the result reports borrowed share and a lower ending return than the otherwise
  identical zero-financing path when the annual margin rate is positive.
- The match action selects the bounded exposure nearest to portfolio realized volatility and the
  displayed modeled volatility reconciles to that exposure.
- The result returns total return, annualized volatility, maximum drawdown, annualized tracking
  error, financing drag, and portfolio-minus-scenario return gap from one deterministic path.
- Replica mode marks the in-sample backcast and independent holdout boundary; ETF mode does not
  imply that the ETF is the exact index or uniquely correct comparator.
- Invalid exposure, margin rate, missing benchmark values, insufficient history, non-positive
  wealth, and unavailable replicas fail explicitly without fallback numbers.
- The workbench is keyboard-operable, usable at 390 pixels, and does not persist assumptions.
- UI copy describes a historical what-if, does not label residual return alpha, and states major
  omitted implementation risks next to the result.
- `make check` passes.

## Progress log

- 2026-07-19: Mapped the dedicated Passive comparison route, phase-aware replica result, complete
  common path, request-scoped benchmark-stress precedent, analytics dependency boundary, and
  existing matched-volatility diagnostic. Chose the validated replica result as the component
  seam so the what-if stays prominent but separate from the governed Performance report.
- 2026-07-19: Implemented the pure leveraged-path model, typed request/result contracts,
  cache-only endpoint, source and assumption controls, one-action volatility match, phase-aware
  chart, outcome diagnostics, disclosures, and explicit failure handling.
- 2026-07-19: Added formula, API, transport, component, clean-startup demo, and methodology tests;
  refreshed the API contract; and updated the product, architecture, design, reliability,
  security, and repository-map documentation.
- 2026-07-19: Completed `make check` (283 Python tests and 164 web tests), a production build,
  browser smoke validation, and isolated real-browser checks at desktop and 390-pixel viewport
  widths with no console errors or horizontal overflow.

## Decision log

- 2026-07-19: Use one linked exposure control with immediate modeled-volatility feedback and a
  portfolio-volatility match action. This keeps leverage and risk intuition connected without
  presenting two competing inputs.
- 2026-07-19: Run the scenario in deterministic analytics through a cache-only POST. Assumptions
  are request inputs, not evidence or saved portfolio state.
- 2026-07-19: Use daily-reset constant exposure and a constant annual-effective financing
  assumption. This is reproducible and understandable, while more realistic margin rules remain
  explicit non-goals.
- 2026-07-19: Lead with portfolio-minus-scenario return gap and tracking error rather than an alpha
  label. A historical leveraged proxy comparison does not establish true alpha.

## Validation commands

```bash
uv run pytest tests/test_passive_leverage.py tests/test_api.py
pnpm --dir apps/web test -- --run src/components/passive-replica/PassiveLeverageLab.test.tsx \
  src/pages/PassiveComparisonPage.test.tsx src/api.test.ts
uv run python scripts/check_api_contract.py --write
make check
```

## Remaining external inputs

None. The feature uses the existing local, normalized comparison path and user-authored scenario
assumptions. It requires no new provider, credential, customer data, or licensing claim.
