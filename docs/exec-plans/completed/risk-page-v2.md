# Risk interpretation and deterministic stress scenarios

Status: Completed
Started: 2026-07-14
Completed: 2026-07-14

## Outcome

Make the Risk view help a self-directed investor answer four questions without
overstating the evidence:

1. Which positions dominate modeled portfolio risk?
2. Is each position's modeled risk share proportionate to its capital share inside the
   modeled universe?
3. Why does the proxy model rank the position that way?
4. What would three explicit current-snapshot shocks do to portfolio value?

The release preserves the intended `proxy_covariance_v1` assumptions and canonical-input
results while correcting case-sensitive same-type comparison. It improves decision
usefulness and model transparency by exposing the existing modeled volatility, effective
risk contributors, coverage, position weights, annual volatility priors, and risk
contributions; comparing modeled-universe capital share directly with modeled risk share
while keeping positive-value portfolio share separately visible; and presenting typed
low-confidence assumption evidence beside every result.

It also adds three deterministic, instantaneous shock calculations over current normalized
market values. They are assumptions for understanding concentration, not forecasts,
probabilities, historical estimates, VaR, worst-case bounds, advice, or trade instructions.

## Non-goals

- Changing the intended covariance assumptions or risk-contribution math in
  `proxy_covariance_v1`, apart from normalizing security-type casing before same-type
  comparisons
- Calling the current model historical, realized, licensed, Barra, or factor risk
- Estimating security covariance from account-level NAV returns or the configured benchmark
- Adding per-security price histories, shrinkage covariance, or estimator calibration in
  this release
- Adding sector, industry, style-factor, macro-factor, or benchmark-relative position
  decomposition in this release
- Forecast probabilities, expected loss, VaR, CVaR, Monte Carlo simulation, or tail-frequency
  claims
- Inferring historical portfolio exposures from current holdings or cost basis
- Personalized investment advice, trade generation, or executing a scenario as an order
- Changing the Rebalance Lab optimizers or their transition policy
- Persisting scenario results or introducing a new provider or browser network request
- Treating unsupported holdings as zero-risk or silently assigning them a shock

## Evidence and constraints

- `packages/analytics/portfolio_analyst/analysis/risk.py` currently assigns annual
  volatility priors of 40% to stocks and other modeled holdings, 22% to ETFs, 18% to mutual
  funds, 8% to bonds, and 1% to cash.
- The same model assumes 35% correlation between modeled holdings of the same non-cash type,
  25% between different non-cash types, and 0% between cash and other holdings.
- `packages/analytics/portfolio_analyst/analysis/engine.py` already calculates modeled
  portfolio volatility, effective risk contributors, modeled-value coverage, holding
  weight, volatility prior, and risk contribution.
- `apps/web/src/pages/RiskPage.tsx` currently exposes coverage and ranked risk contribution
  but not the existing decision metrics or the full assumption evidence.
- Position risk contribution is a share of modeled portfolio variance. It is not a
  probability of loss and does not establish company-specific risk.
- Most individual stocks receive identical volatility and correlation assumptions. Their
  current risk ranking is therefore primarily a concentration signal.
- Volatility lookup already normalizes security-type casing, but the starting same-type
  correlation comparison did not normalize casing or surrounding whitespace. `Stock` and
  `stock` must receive the same 35% same-type assumption without otherwise changing
  canonical existing results.
- The configured Tiingo integration supplies one benchmark series. It does not supply
  governed adjusted histories for every holding, and account-level daily returns cannot
  identify the covariance of securities held through a changing portfolio.
- Analytics remains deterministic and independent of FastAPI, SQLite, React, and providers.
  Scenario calculations belong in `packages/analytics`; service and UI layers project and
  render typed outputs without recreating analytical results independently.
- Shock calculations use current normalized market values. Raw brokerage inputs remain
  discarded, no new financial source data is persisted, and committed tests use only
  synthetic holdings.
- Unsupported positive-value holdings remain visible, unshocked, and included in the total
  positive portfolio-value denominator. Risk coverage and each scenario's affected
  positive-value portfolio share remain separately visible.
- Proxy covariance remains unavailable unless at least two supported positive-value
  holdings exist. The scenario list is empty whenever proxy risk is unavailable or there is
  no modeled non-cash holding; scenarios do not introduce a second availability or
  unavailable-reason contract.

## Current-release analytical contract

### Position interpretation

For every modeled position, expose `modeled_capital_share` as a share of positive value
inside the modeled universe, modeled risk contribution as a share of modeled portfolio
variance, the difference between those two like-for-like shares, its annual volatility
prior, weighted average correlation to the rest of the modeled portfolio, security type, and
model inclusion state. Keep the position's positive-value portfolio share separately
visible so partial model coverage is never hidden. The primary chart compares modeled
capital share with modeled risk share for the same sorted positions, while an exact table
remains the drill-down layer.

### Decision metrics and assumption evidence

The Risk report exposes modeled annual volatility, effective risk contributors, largest
modeled contributor and its risk share and risk-share delta, diversification benefit,
modeled-value coverage, model identifier, and an explicit `Low confidence · proxy
assumptions` evidence label.

The API projects typed risk evidence with `status`, `confidence`,
`security_return_observations`, and ordered `observed_inputs`, `assumed_inputs`, and
`limitations` lists. React must not contain a second copy of the evidence or model-assumption
copy. The page states that the model observes current values and security types, assumes
type-level volatility and constant-correlation rules, and lacks security-specific adjusted
return histories, empirical covariance, sector metadata, and factor returns.

The low-confidence label is categorical and tied to the evidence contract. It is not a
numeric statistical confidence score. Coverage remains a separate measurable percentage.

### Deterministic current-snapshot shocks

Project exactly these three deterministic assumptions when proxy risk is available:

1. `largest_position_down_30`: shock the largest supported positive-value non-cash
   holding by -30%; all other holdings are unchanged.
2. `top_three_down_20`: shock the largest up to three supported
   positive-value non-cash holdings by -20%; all other holdings are unchanged.
3. `modeled_non_cash_down_15`: shock every supported positive-value non-cash holding by
   -15%; cash and unsupported holdings are unchanged.

Each result contains only the typed scenario projection required by the dashboard: `key`,
`label`, `kind`, `shock`, `affected_symbols`, `affected_weight`, `portfolio_impact`,
`value_impact`, `ending_value`, and `detail`. `affected_weight` uses total positive portfolio
value. `portfolio_impact` is `sum(current market value * assigned shock) / total positive
portfolio value`; `value_impact` is the numerator; and `ending_value` is current total
positive value plus that impact. Losses are negative. When proxy risk is unavailable or no
modeled non-cash holding exists, the scenario array is empty.

No scenario has a probability, forecast horizon, confidence interval, expected-return
interpretation, or action. The UI uses `if`, `shock`, `instantaneous`, and `current snapshot`
language and explicitly says the results are not forecasts, probabilities, VaR, worst-case
bounds, or trade instructions.

## Milestones

- [x] Audit the current product, architecture, design, security, reliability, active-plan,
  analytics, API, UI, and test seams.
- [x] Create this execution plan and cross-link it from the active V1 plan.
- [x] Project one typed, testable assumption-evidence contract and normalize security-type
  casing for same-type correlation without changing canonical `proxy_covariance_v1` results.
- [x] Add pure typed position-explanation and deterministic-shock projections in
  `packages/analytics`, including explicit exclusions and partial states.
- [x] Extend the dashboard Pydantic and TypeScript contracts while preserving coverage,
  availability, and unsupported-holding evidence.
- [x] Rebuild Risk as a summary-to-detail report with a decision-metric rail,
  modeled-capital-versus-modeled-risk comparison, per-position explanation, three
  deterministic shocks, and assumption evidence.
- [x] Add analytics, API-serialization, frontend-component, unavailable-state, responsive,
  print, and regression coverage.
- [x] Update the governing product, architecture, design, reliability, security, quality,
  Data & Methodology, and active V1 documentation to match the implemented contract.
- [x] Run the complete repository harness and browser-validate the final Risk view.

## Acceptance criteria

- Risk visibly shows modeled annual volatility, effective risk contributors, the largest
  modeled contributor and share and delta, diversification benefit, model coverage, model
  version, and low-confidence proxy evidence.
- Typed evidence exposes `status`, `confidence`, `security_return_observations`, and ordered
  `observed_inputs`, `assumed_inputs`, and `limitations` lists without inventing a numerical
  confidence score.
- The primary comparison places `modeled_capital_share` and modeled risk share beside one
  another for the same sorted positions and provides exact values in an accessible table.
- A user can inspect each modeled position's modeled capital share, positive-value portfolio
  share, risk share, difference between the like-for-like modeled shares, annual volatility
  prior, weighted average correlation, security type, and inclusion state.
- The page states that equal type priors cannot distinguish company-specific volatility and
  that the current result is primarily a concentration signal.
- Observed inputs, assumed inputs, and limitations come from the typed analytics/API
  contract; React does not contain a second copy of that evidence.
- Baseline modeled volatility and position risk contributions reconcile exactly with the
  existing `proxy_covariance_v1` implementation, and available risk contributions sum to one
  within numerical tolerance.
- Security-type comparison is case- and whitespace-normalized, so `Stock` and `stock`
  receive the same-type 35% correlation assumption while canonical existing inputs retain
  their prior results.
- Effective risk contributors equals `1 / sum(risk_contribution^2)` and is visibly distinct
  from the number of holdings.
- Available proxy risk with at least one modeled non-cash holding returns exactly
  `largest_position_down_30`, `top_three_down_20`, and `modeled_non_cash_down_15`; unavailable
  proxy risk or a modeled cash-only universe returns an empty scenario array.
- Every scenario's `shock`, `affected_symbols`, `affected_weight`, `portfolio_impact`,
  `value_impact`, and `ending_value` reconcile to the fixed current-value formula and the
  affected modeled non-cash holdings.
- Unsupported positive-value holdings are neither dropped from the denominator nor silently
  shocked. Their unshocked treatment and effect on coverage remain adjacent to results.
- No-supported-holding, one-supported-holding, cash-only, and partial-coverage states remain
  explicit. The page never substitutes a plausible-looking result for an unavailable one.
- Scenario labels do not use expected, likely, forecast, historical, probability, VaR,
  worst-case, or trade-instruction language.
- The page has no document-level horizontal overflow at 390 px, tables remain usable,
  assumption and scenario labels survive print, and the browser console is clean.
- All committed financial fixtures are synthetic, and `make check` passes.

## Progress log

- 2026-07-14: Reviewed `docs/product-specs/v1-dashboard.md`, `ARCHITECTURE.md`,
  `docs/DESIGN.md`, `docs/SECURITY.md`, `docs/RELIABILITY.md`,
  `docs/exec-plans/inactive/v1-mvp.md`, `docs/exec-plans/completed/codex-fidelity-import.md`,
  `docs/QUALITY_SCORE.md`, and `docs/references/harness-engineering.md`.
- 2026-07-14: Traced the current model through `risk.py`, `engine.py`, dashboard Pydantic and
  TypeScript types, the Risk page, chart component, position inspector, and frontend fixture.
- 2026-07-14: Confirmed that modeled volatility, effective-contributor, holding-weight, and
  volatility-prior values exist but are not all presented on Risk.
- 2026-07-14: Confirmed that no governed per-security adjusted-history or factor source
  currently supports a historical covariance or factor-risk claim.
- 2026-07-14: Created this execution plan and synchronized the governing documents with the
  locked implementation contract while implementation remained in progress.
- 2026-07-14: Implemented typed model evidence, modeled-universe position explanations,
  deterministic current-snapshot shocks, explicit unavailable and exclusion states, and the
  case- and whitespace-normalized same-type correlation fix.
- 2026-07-14: Rebuilt Risk around four decision metrics, a paired modeled-capital-versus-risk
  chart, an accessible exact table and position inspector, backend-driven stress scenarios,
  and a complete evidence and confidence section. Updated Data & Methodology and governing
  documentation to the same contract.
- 2026-07-14: `make check` passed with 73 Python tests and 22 frontend tests, plus Python and
  web lint, TypeScript, docs, architecture, and production-build checks.
- 2026-07-14: Browser-validated the current branch at 1440 px and 390 px. The mobile document
  remained within the viewport while the exact table scrolled internally; stress switching,
  keyboard-opened position explanation, modal focus trapping and restoration, and print-media
  scenario/evidence preservation passed. A clean browser session reported zero errors and
  zero warnings.

## Decision log

- 2026-07-14: Improve usefulness immediately without implying that the proxy covariance has
  become empirically more accurate.
- 2026-07-14: Preserve the intended `proxy_covariance_v1` assumptions while normalizing
  security-type casing so semantically identical types receive the same-type correlation.
- 2026-07-14: Make modeled-universe capital share versus modeled risk share the primary
  interpretation so both measures use the same denominator; keep positive-value portfolio
  share separately visible to disclose partial coverage.
- 2026-07-14: Use a categorical low-confidence evidence label and exact coverage instead of
  inventing a numeric statistical-confidence score.
- 2026-07-14: Project fixed scenario assumptions from analytics so UI copy cannot drift from
  calculations, without adding a separate scenario-catalog version field.
- 2026-07-14: Use three simple concentration shocks: largest modeled non-cash -30%, top
  up-to-three modeled non-cash -20%, and all modeled non-cash -15%.
- 2026-07-14: Leave unsupported holdings unshocked but in the portfolio denominator rather
  than guessing their behavior or overstating scenario coverage.
- 2026-07-14: Keep shocks deterministic, stateless, instantaneous, and local. They add no
  provider, persistence, probability, forecast, VaR, or trade contract.
- 2026-07-14: Reserve historical covariance for governed per-security adjusted histories,
  security identity and corporate-action handling, explicit evidence gates, shrinkage and
  fallback behavior, and out-of-sample validation.
- 2026-07-14: Reserve sector and factor decomposition for separately sourced, licensed, and
  governed metadata and return contracts.

## Validation commands

```bash
uv run pytest tests/test_risk.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run
make check
make dev
```

Browser validation covers Risk at approximately 1440 px and 390 px, document overflow,
keyboard-readable exact values, visible partial and unavailable states, print hierarchy and
methodology, and a console with no errors or warnings.

## Later milestone: governed historical shrinkage risk

This is a separate future release and requires its own execution plan. It begins only after
the governed external inputs exist. It must add per-security split- and dividend-adjusted
histories; stable identity across symbol changes, mergers, and delistings; corporate-action,
calendar-alignment, observation-count, freshness, and missingness gates; a shrinkage
estimator with the proxy as an explicit target or fallback; estimator and fallback lineage;
and rolling out-of-sample validation of predicted versus realized volatility, risk-rank
stability, and window sensitivity before any historical model becomes the default.

Incomplete histories must fall back to or blend with the proxy under a disclosed rule. Raw
sample covariance must not silently replace `proxy_covariance_v1`, and partial coverage must
not masquerade as a complete historical model.

## Later milestone: governed sector and factor decomposition

This is also a separate future release. It requires effective-dated security-to-sector and
industry mappings plus sourced and licensed factor-return series with exact definitions,
units, exposure windows, minimum observations, missing-data rules, residual risk, and
coverage. Sector concentration, statistical factor exposure, and proxy-ETF exposure must
remain separate concepts in analytics and UI labels.

## Remaining external inputs

- Provider and licensing decision for per-security adjusted-price history
- Stable security identity policy for renamed, merged, delisted, cash-like, fund, and
  unsupported holdings
- Governed minimum-history, freshness, calendar-alignment, missingness, and corporate-action
  policies
- A sourced and licensed sector and industry metadata contract
- A sourced and licensed factor-return contract with documented definitions and units
- Market-data redistribution review before any public hosting
