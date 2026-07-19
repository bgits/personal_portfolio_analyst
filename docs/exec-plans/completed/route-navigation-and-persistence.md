# Route navigation, deep links, and browser-local workspace state

Status: Completed
Started: 2026-07-16
Completed: 2026-07-16
Archived: 2026-07-19

## Outcome

Give every primary analysis surface a canonical portfolio-scoped URL so browser Back,
Forward, reload, bookmarking, support links, and evidence links preserve the user's place.
Keep a small, versioned browser-local workspace profile for recurring presentation choices,
and let a user save named factor-transition drafts without persisting solver results or
modeled dollar changes.

Canonical routes are:

- `/portfolios/:portfolioId/home`
- `/portfolios/:portfolioId/performance`
- `/portfolios/:portfolioId/risk`
- `/portfolios/:portfolioId/exposures`
- `/portfolios/:portfolioId/passive-comparison`
- `/portfolios/:portfolioId/transition`
- `/portfolios/:portfolioId/data`

Inspectable state uses validated query parameters, including `range` on Performance,
`holding` on Risk, and `section` on Data. Unknown route segments and unsupported query values
are removed by a canonical replace-navigation rather than becoming hidden application state.

## Non-goals

- Moving analytical calculations into the browser or changing evidence gates
- Storing raw uploads, account values, return series, solver results, target weights, modeled
  dollar changes, credentials, or provider data in browser storage
- Synchronizing preferences or transition drafts between browsers or users
- Treating saved transition assumptions as recommendations, executable orders, or current
  results after portfolio evidence changes
- Adding server-side user accounts or a hosted multi-tenant persistence contract

## Evidence and constraints

- Before this change, `App.tsx` owned `page` and `selectedId` as unrelated React state,
  initialized the first API portfolio, and conditionally rendered views without browser-history
  integration.
- The FastAPI production boundary already returns `index.html` for non-asset paths, so canonical
  deep links can resolve through the existing single-page application fallback.
- Portfolio IDs are the stable API identity and belong in the path. The route wins over a stale
  saved portfolio when it resolves to a current API record.
- Performance range remains a presentation scope until the analytics/API exposes recomputed
  subperiod reports. It may scope dated chart evidence, but full-period metrics must remain
  explicitly labeled and unchanged.
- A saved factor-transition draft contains user-authored constraints and approved normalized
  symbols. It is portfolio-derived private workspace state, so it stays local, is namespaced by
  portfolio, is schema-validated on read, and never enters logs or URLs.

## Milestones

- [x] Audit current page selection, portfolio startup, SPA fallback, report controls, factor
  transition state, and privacy contracts.
- [x] Add a typed route parser/builder with canonical path and query handling.
- [x] Make app selection URL-driven and support Back, Forward, reload, invalid portfolios, and
  first-run redirects without stale dashboard races.
- [x] Add the seven requested route-level views and navigation links.
- [x] Persist the last selected portfolio/view, holdings-table
  columns, performance range, and metric-table selection/order in a versioned local profile.
- [x] Add named portfolio-scoped factor-transition drafts with save, load, and delete controls.
- [x] Make `holding`, `range`, and `section` query state visible in the corresponding view and
  remove invalid query values.
- [x] Add focused unit/integration regressions and run the complete repository harness.

## Acceptance criteria

- Directly loading every canonical route selects the path portfolio and renders the intended
  analysis surface. Reload retains that route.
- Primary navigation and portfolio changes push canonical history entries; browser Back and
  Forward restore both portfolio and view without resetting to Home.
- The first current API portfolio is used only when neither the URL nor valid saved workspace
  state identifies a current portfolio. Unknown portfolio IDs fall back visibly and
  canonically rather than showing another portfolio under the wrong URL.
- The last portfolio and view restore on a later visit to the unscoped root. Explicit deep
  links always take priority over saved state.
- Performance accepts a validated `range=all|1y|3y|5y` query and persists the last range per
  portfolio. Any scoped chart evidence is labeled as a presentation range; full-period
  statistics remain labeled and analytically unchanged.
- Risk accepts a normalized `holding` symbol and opens that holding's existing inspector when
  found. Data accepts `section=capabilities|sources|exclusions|methodology` and focuses the
  corresponding labeled section.
- Holdings-table column selection and Performance metric selection/order survive reload, are
  validated against the current catalogs, and retain mandatory identity columns.
- Named transition drafts are scoped to one portfolio, store assumptions only, can be loaded
  and deleted, and are discarded on read when malformed. Loading a draft clears any stale
  solver result and requires the user to run the scenario again.
- No raw financial input, account value, return series, solver output, target allocation,
  modeled dollar change, secret, or provider response is added to browser storage or a URL.
- Focused frontend tests and `make check` pass.

## Decision log

- 2026-07-16: Use the native History API and a small typed route adapter. The route surface is
  bounded, and a runtime router dependency is not needed to provide correct navigation.
- 2026-07-16: Use canonical portfolio-scoped paths as the source of truth after portfolio
  discovery. Browser storage is fallback state for `/`, never an override for an explicit URL.
- 2026-07-16: Map Home to the decision-first Dashboard, Exposures to style-factor analysis,
  Transition to Rebalance Lab, and give the passive replica a dedicated comparison route while
  retaining its build workflow under Exposures.
- 2026-07-16: Persist only versioned, schema-validated browser-local preferences and factor
  policy drafts. Do not persist scenario results, Black-Litterman return views, target weights,
  dollar changes, or any imported evidence.
- 2026-07-16: Treat performance range as a clearly labeled presentation filter over dated
  evidence until the deterministic analytics layer provides complete subperiod recomputation.
- 2026-07-16: Remove the global Basic/Advanced selector after UI review. It affected only one
  workspace, made the header look broken, and did not communicate a useful application-wide
  state. Keep the complete analytical report as the single behavior.

## Progress log

- 2026-07-16: Confirmed the current React-state-only navigation, first-item startup selection,
  existing FastAPI SPA fallback, session-local metric view, static performance period, and
  ephemeral factor-scenario boundary. Recorded the route, precedence, and privacy contracts
  before implementation.
- 2026-07-16: Added the native History API route adapter, seven canonical navigation links,
  route-aware portfolio selection, direct Risk/Data/Performance query state, visible invalid-link
  fallback, and a dedicated passive-comparison route.
- 2026-07-16: Added the versioned local workspace profile, persisted holdings and metric-table
  choices, and named
  assumptions-only factor-transition drafts with stale-evidence warnings and mandatory reruns.
- 2026-07-16: Removed the Detail selector from desktop and mobile navigation and deleted its
  dormant preference and conditional report branch. Strategy Tear Sheet always renders the
  complete governed analysis.
- 2026-07-16: Reconciled architecture, product, design, security, reliability, and predecessor
  execution-plan contracts. `make check` passed with 223 Python tests, 23 skill tests, and 104
  frontend tests plus lint, type, documentation, architecture, publication-safety, and
  production-build checks.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
make dev
```

## Remaining external inputs

- Cross-browser and assistive-technology review before claiming production accessibility
- A future product decision on whether private browser-local drafts should be encrypted or
  replaced by authenticated server-side preferences in a hosted deployment
