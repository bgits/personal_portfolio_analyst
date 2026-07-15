# Risk correlation and covariance matrix

Status: Implemented
Started: 2026-07-14
Completed: 2026-07-15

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
in decimal-return-squared units. The evidence label follows the selected model: proxy arrays
remain explicitly assumption-based, while the governed historical model names its adjusted-
return source, estimator, dates, and exact shared observations.

The compact Risk-page matrix remains a top-20 summary. A user-requested expansion adds a
dedicated full-universe inspector so every modeled asset can be searched and inspected
without forcing thousands of cells into the primary page or changing any analytical input.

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
- The primary page therefore shows at most the 20 largest modeled positions by modeled
  capital share. It labels this as a display-only limit, reports both the total modeled-asset
  count and the share of modeled capital represented by the visible rows, and states that
  every modeled asset remains in risk and optimizer calculations.
- The dashboard projection remains the compact top-capital slice. A portfolio-scoped,
  on-demand endpoint returns the complete capital-ordered matrix only when the expanded
  inspector opens. The inspector virtualizes visible rows and columns, so a 250-asset model
  does not create 62,500 live DOM cells. Ticker search jumps to the selected asset's diagonal
  while sticky virtual headers preserve pair orientation.
- Unsupported holdings never enter the matrix. Existing model coverage continues to report
  their exclusion relative to total positive portfolio value.
- Analytics owns ordering, truncation, and matrix values. The API serializes the typed
  projection, and React only formats and renders it.

## Implementation contract

### Analytics and API

Add a typed `RiskMatrix` projection containing aligned `symbols`, `correlation`, and
`covariance` square arrays plus `total_modeled_assets`, `default_display_asset_count`, and
`default_displayed_modeled_value_share`. Sort modeled assets by descending modeled capital
share with stable tie behavior. The dashboard uses the compact top-20 projection. A read-only
`GET /api/portfolios/{id}/risk-matrix` projection includes the complete modeled universe on
demand. Attach projections only when risk is available; unavailable risk keeps them absent.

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

When more modeled assets exist than the compact display count, add one `Show all <count>`
action. It opens a modal full-matrix workspace with the same measure, a complete-universe
scope line, ticker search, selected-pair readout, virtualized rows and columns, arrow-key
navigation, Escape/backdrop close, focus restoration, and no change to the underlying model.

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
- [x] Extend the typed projection from the compact slice to the complete ordered universe
  while retaining explicit default-display metadata.
- [x] Add the searchable, virtualized full-matrix inspector and accessible modal behavior.
- [x] Add regressions and browser-validate desktop, mobile, virtualization, focus, search,
  internal scrolling, and the console.

## Acceptance criteria

- Available Risk responses expose one symmetric, square correlation matrix and matching
  covariance matrix with identical symbol ordering.
- The correlation diagonal is 1, covariance diagonal equals squared annual volatility, and
  every covariance entry matches the selected risk model exactly.
- The dashboard projection includes at most 20 modeled assets ordered by descending modeled
  capital share, reports the complete modeled-asset count, and reconciles the default
  displayed modeled-value share to the selected weights.
- The full-matrix endpoint returns every modeled asset in the same capital order, with square
  arrays whose leading top-20 block exactly matches the dashboard projection.
- Omitted modeled assets remain in portfolio volatility, risk contribution, stress, and
  optimizer calculations. Unsupported holdings remain excluded and are never emitted as
  zero-valued matrix rows.
- The Risk view defaults to `Correlation`, switches without a network request to
  `Covariance`, and labels covariance units as annual decimal-return covariance.
- Every visible cell contains a numeric value. Color is supplementary, and the active pair
  readout names both assets and the selected measure.
- A keyboard user can enter the table once and use arrow keys to move the active cell; the
  pointer and keyboard paths update the same pair readout.
- The matrix keeps its evidence state adjacent: a historical model names the adjusted-return
  provider and exact shared observations, while the proxy fallback states that it uses
  assumptions and zero historical security-return observations.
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
- 2026-07-15: Added the on-demand complete-matrix endpoint and kept the normal dashboard
  projection at 20 assets. The live endpoint returns all 77 capital-ordered modeled assets;
  its leading 20-by-20 blocks match the dashboard correlation and covariance arrays exactly.
- 2026-07-15: Added the full-universe Risk inspector with shared measure state, ticker search,
  exact pair readout, sticky virtual axes, two-dimensional row and column virtualization,
  arrow/Page/Home/End navigation, focus trapping, Escape/backdrop close, and reliable focus
  return to `Show all 77` after asynchronous loading.
- 2026-07-15: Browser-validated the production build at 1200 px and 390 px. Search reached a
  final ordered asset's diagonal, covariance switching and Arrow Left updated the exact pair
  readout, the 5,929-cell live matrix mounted 399 desktop cells and 221 mobile cells, the
  phone dialog filled its 390-by-844 viewport, document overflow stayed false, and the
  console reported zero errors and zero warnings.
- 2026-07-15: Final `make check` passed with 85 Python tests and 29 frontend tests plus
  Ruff, Python formatting, ESLint, TypeScript, documentation, architecture, and the
  production build.
- 2026-07-15: Initially replaced the full inspector's thin generic scrollbars with 16 px
  inset rails, product-accent thumbs, and distinct hover and active states.
- 2026-07-15: Live review showed macOS Chromium still clamped the native controls despite a
  28 px CSS declaration. Replaced them with one platform-independent compact/full-matrix
  control: true 28 px rails, large inset thumbs, track clicks, pointer dragging, keyboard
  operation, and ARIA scrollbar state while page-level scrolling remains unchanged.
- 2026-07-15: Browser-validated both shared axes at desktop and 390-by-844 mobile sizes.
  Every rendered rail measured 28 px, compact and modal thumb drags changed both scroll
  positions, the mobile dialog remained 390-by-844, document overflow stayed false, and
  the console reported zero errors and zero warnings.
- 2026-07-15: Final `make check` passed after the shared-scrollbar change with 85 Python
  tests and 30 frontend tests plus Ruff, Python formatting, ESLint, TypeScript,
  documentation, architecture, and the production build.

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
- 2026-07-15: Preserve the top-20 Risk-page summary and add an explicit full-universe
  inspector after the user chose the proposed `Show all` interaction. Virtualize the
  expanded surface rather than rendering the product maximum of 62,500 cells at once.

## Validation commands

```bash
uv run pytest tests/test_risk.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run
make check
make dev
```

Browser validation covers Risk at desktop and 390 px, compact and full internal matrix
scrolling, correlation/covariance switching, ticker search, pointer and keyboard inspection,
two-dimensional virtualization, truncation copy, modal focus behavior, print hierarchy, and
a console with no errors or warnings.
