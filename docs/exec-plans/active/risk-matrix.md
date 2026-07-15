# Risk correlation and covariance matrix

Status: Implemented
Started: 2026-07-14
Completed: 2026-07-14

## Outcome

This plan records the proxy-matrix foundation. Eligible portfolios now supersede its proxy
data source through [`historical-security-risk.md`](historical-security-risk.md); the same
accessible projection and interaction contract remains in use, and the proxy state remains
the governed fallback.

Add an accessible asset-relationship matrix to the Risk view so an investor can inspect
the correlation assumptions and annual covariance values that already drive
`proxy_covariance_v1`.

The surface defaults to correlation because that is the direct answer to how strongly two
modeled assets move together. A nearby control switches the same matrix to annual covariance
in decimal-return-squared units. Both views remain explicitly assumption-based proxy output:
they do not become historical merely because they are displayed as a heatmap.

## Non-goals

- Estimating covariance from current holdings, cost basis, account-level returns, or the
  configured benchmark
- Adding per-security price history, sample covariance, shrinkage, factor covariance, or
  sector relationships
- Calling the matrix historical, observed, realized, licensed, or provider-verified
- Changing the volatility priors, constant-correlation rules, risk contributions, or
  optimizer inputs in `proxy_covariance_v1`
- Rendering unsupported holdings as zero-correlation or zero-covariance assets
- Adding a charting dependency or duplicating matrix calculations in React

## Evidence and constraints

- `build_proxy_risk_model` already creates aligned `symbols`, `weights`, `volatility`,
  `correlation`, and `covariance` arrays.
- The model has zero security-return observations. Correlation is 100% on the diagonal, 35%
  for distinct non-cash holdings of the same normalized security type, 25% for different
  non-cash types, and 0% when cash is paired with another holding.
- Covariance is annualized decimal-return covariance: `volatility_i * volatility_j *
  correlation_ij`. The diagonal is annual variance, not volatility.
- V1 supports up to 250 normalized positions. A fully labeled 250-by-250 DOM table would be
  difficult to read and unnecessarily expensive for an assumption model with few unique
  correlation values.
- The matrix therefore shows at most the 20 largest modeled positions by modeled capital
  share. It labels this as a display-only limit, reports both the total modeled-asset count
  and the share of modeled capital represented by the visible rows, and states that every
  modeled asset remains in risk and optimizer calculations.
- Unsupported holdings never enter the matrix. Existing model coverage continues to report
  their exclusion relative to total positive portfolio value.
- Analytics owns ordering, truncation, and matrix values. The API serializes the typed
  projection, and React only formats and renders it.

## Implementation contract

### Analytics and API

Add a typed `RiskMatrix` projection containing aligned `symbols`, `correlation`, and
`covariance` square arrays plus `total_modeled_assets` and
`displayed_modeled_value_share`. Sort modeled assets by descending modeled capital share
with stable tie behavior, then project the first 20 rows and columns. Attach the projection
only when proxy risk is available; unavailable risk keeps it absent.

The matrix is a presentation projection of the exact covariance model already passed to the
optimizers. It does not recalculate covariance at the service or browser boundary.

### Risk interface

Place the matrix after the capital-versus-risk explanation and exact contributor table, and
before deterministic shocks. Use a plain divided section rather than a dashboard card.

The section includes:

- a `Correlation` / `Covariance` segmented control, with correlation selected initially;
- a sticky-axis, internally scrollable table whose cells always display exact numbers;
- a restrained negative-neutral-positive scale, with signed values carrying meaning in
  addition to color;
- pointer inspection and one keyboard entry point with arrow-key cell navigation;
- a live pair readout naming both assets, the selected measure, and the exact value;
- a visible scope line stating how many modeled assets and how much modeled value appear;
- explicit copy that these are type-level proxy assumptions with zero historical
  security-return observations;
- responsive internal scrolling and print-safe colors without document-level overflow.

Correlation cells use percentages. Covariance cells use four decimal places and are labeled
`annual decimal-return covariance`; no percentage-squared shorthand is used.

## Milestones

- [x] Audit the product, architecture, design, security, reliability, existing Risk release,
  analytics, API, frontend, and test seams.
- [x] Review the PyPortfolioOpt covariance plotting reference and preserve its useful
  covariance/correlation distinction without copying its static rendering.
- [x] Create this execution plan and cross-link it from the active V1 plan.
- [x] Add the typed analytics projection and exact matrix, ordering, truncation, and
  unavailable-state tests.
- [x] Extend the API and TypeScript contracts and synthetic frontend fixture.
- [x] Implement the accessible responsive matrix, view switch, legend, scope disclosure,
  and keyboard/pointer inspection.
- [x] Add frontend and API regressions, including the truncation disclosure and unavailable
  state.
- [x] Synchronize product, architecture, design, security, reliability, quality, and Data &
  Methodology documentation.
- [x] Run `make check` and browser-validate desktop, mobile, print, keyboard navigation,
  internal scrolling, and the console.

## Acceptance criteria

- Available Risk responses expose one symmetric, square correlation matrix and matching
  covariance matrix with identical symbol ordering.
- The correlation diagonal is 1, covariance diagonal equals squared annual volatility, and
  every covariance entry matches the existing proxy model exactly.
- The projection includes at most 20 modeled assets ordered by descending modeled capital
  share, reports the complete modeled-asset count, and reconciles the displayed modeled-value
  share to the selected weights.
- Omitted modeled assets remain in portfolio volatility, risk contribution, stress, and
  optimizer calculations. Unsupported holdings remain excluded and are never emitted as
  zero-valued matrix rows.
- The Risk view defaults to `Correlation`, switches without a network request to
  `Covariance`, and labels covariance units as annual decimal-return covariance.
- Every visible cell contains a numeric value. Color is supplementary, and the active pair
  readout names both assets and the selected measure.
- A keyboard user can enter the table once and use arrow keys to move the active cell; the
  pointer and keyboard paths update the same pair readout.
- The matrix states that it uses proxy assumptions and zero historical security-return
  observations adjacent to the visualization.
- Truncated matrices identify the visible rows as a display-only top-asset projection,
  state the represented share of modeled capital, and say that every modeled position
  remains in the calculations.
- Unavailable proxy risk renders no plausible-looking matrix.
- The page has no document-level horizontal overflow at 390 px, the matrix scrolls inside
  its own boundary, print preserves values and evidence, and the console is clean.
- All committed financial fixtures are synthetic, and `make check` passes.

## Progress log

- 2026-07-14: Audited the governing documents, completed Risk release, proxy analytics,
  dashboard contract, frontend composition, and tests. Confirmed the exact correlation and
  covariance arrays already exist in `RiskModel` and feed every optimizer.
- 2026-07-14: Reviewed the PyPortfolioOpt plotting reference. Preserved its useful
  correlation/covariance distinction while choosing an accessible interactive table for the
  React dashboard.
- 2026-07-14: Added the typed, capital-ordered, 20-asset-capped matrix projection with total
  modeled-asset count and displayed modeled-value share. Available risk now serializes the
  exact proxy arrays; unavailable risk projects no matrix.
- 2026-07-14: Added the Risk matrix section with exact numeric cells, a local measure switch,
  sticky axes, pointer inspection, one-tab-stop arrow-key navigation, pair readout, color
  scale, responsive internal scrolling, print behavior, and adjacent proxy-evidence copy.
- 2026-07-14: Synchronized product, architecture, design, security, reliability, quality,
  methodology API, Data & Methodology UI, and the active V1 plan.
- 2026-07-14: `make check` passed with 76 Python tests and 24 frontend tests plus lint,
  TypeScript, documentation, architecture, and production-build checks.
- 2026-07-14: Browser-validated Risk at 1440 px and 390 px. The mobile document had no
  horizontal overflow while the matrix scrolled internally; correlation/covariance
  switching, exact values, arrow-key selection, sticky axes, print layout, print colors, and
  a console with zero errors and zero warnings all passed.
- 2026-07-15: Clarified the matrix scope label after the live 77-asset model made the prior
  wording ambiguous: the top 20 rows represent 69.9701% of modeled capital, rounded to 70%,
  while all 77 assets remain in risk and optimizer calculations. Browser validation at
  390 px found no document-level overflow and zero console errors or warnings.

## Decision log

- 2026-07-14: Default to correlation because the user question is about asset co-movement;
  retain covariance as an adjacent switch because it is the optimizer's scale-aware input.
- 2026-07-14: Use the existing proxy arrays instead of a JavaScript covariance
  implementation so service, UI, and optimizer results cannot drift.
- 2026-07-14: Cap the labeled projection at the 20 largest modeled positions and disclose
  the exact modeled-value share shown. A 250-by-250 labeled table is not a usable V1
  inspection surface.
- 2026-07-14: Keep numeric values in every cell and add pair inspection so color is never
  the only information carrier.
- 2026-07-14: Reserve historical covariance for the governed shrinkage milestone already
  documented in `risk-page-v2.md`.

## Validation commands

```bash
uv run pytest tests/test_risk.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run
make check
make dev
```

Browser validation covers Risk at approximately 1440 px and 390 px, internal matrix
scrolling, correlation/covariance switching, pointer and arrow-key inspection, truncation
copy, print hierarchy, and a console with no errors or warnings.
