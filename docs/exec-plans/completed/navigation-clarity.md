# Navigation clarity and Performance section index

Status: Completed
Started: 2026-07-18
Completed: 2026-07-18
Archived: 2026-07-19

## Outcome

Make every primary destination predictable before selection by aligning navigation labels with
the analysis surface they open. Replace internal or ambiguous language in the presentation
layer with the user-facing destinations `Performance`, `Risk`, `Passive alternative`, and
`Data & assumptions`. Keep the detailed Performance report as one continuous document, but
present its sticky anchor navigation as an explicit section index instead of tabs.

The primary order becomes:

1. Dashboard
2. Performance
3. Risk
4. Factors
5. Passive alternative
6. Rebalance
7. Data & assumptions

## Non-goals

- Changing canonical routes, browser-history behavior, persisted page keys, or API contracts
- Changing return, benchmark, risk, factor, passive-replica, or evidence calculations
- Turning the long Performance report into independently mounted tab panels
- Renaming internal `tear_sheet` types, analytics modules, CSS hooks, or component files when
  those names are not exposed to the user
- Changing the portfolio picker label, which identifies the selected account rather than a
  destination

## Evidence and constraints

- `Portfolio` currently opens the current-snapshot modeled-risk surface, while `Portfolio` is
  also the label of the account picker. `Risk` is the canonical route and page eyebrow.
- `Strategy Tear Sheet` is an internal financial-report term. The canonical route, page title,
  range control, and user goal already use `Performance`.
- `Passive` is an incomplete destination label. The page builds and inspects one modeled
  passive alternative while preserving the boundary that it is not the uniquely correct
  passive portfolio.
- `Data & assumptions` is already the page's visible label and better describes its source,
  exclusion, methodology, and model-boundary content than `Data` alone.
- The detailed report is deliberately linear, printable, and deep-linkable. Its current anchor
  navigation is already sticky, but its height and underline treatment visually imply tabs.
- Longer labels add pressure to the desktop header. Desktop destination icons may be removed
  because the text labels carry the meaning; mobile drawer icons remain useful for scanning.

## Milestones

- [x] Align the primary navigation labels and order with the product decision hierarchy.
- [x] Replace user-visible `Strategy Tear Sheet` and tear-sheet validation language with
  `Performance` terminology while retaining internal model names.
- [x] Restyle the sticky Performance anchor bar as an `On this page` section index.
- [x] Add current-section feedback with `aria-current="location"` and restrained visual state.
- [x] Preserve native anchors, horizontal overflow, print exclusion, reduced motion, and
  responsive report layout.
- [x] Update source-of-truth product and design documentation plus focused frontend tests.
- [x] Run the complete repository validation harness.

## Acceptance criteria

- Desktop and mobile primary navigation expose the same seven labels in the governed order.
- Selecting `Performance`, `Risk`, `Passive alternative`, or `Data & assumptions` retains the
  existing canonical route and browser-history behavior.
- No user-facing primary label or Performance availability message uses `Strategy Tear Sheet`
  or `tear-sheet validation`.
- The full Performance report exposes a navigation landmark named `Performance report
  sections`, a visible `On this page` label, native fragment links, and exactly one current
  location.
- The section index does not use tab roles or tab-shaped underline styling. It remains sticky,
  horizontally scrollable when needed, keyboard operable, and absent from print.
- The complete report remains mounted so users can scan across sections, deep-link, use browser
  fragment history, and print the full evidence package.
- Focused frontend tests and `make check` pass.

## Decision log

- 2026-07-18: Use the route and page language already present in the product—Performance and
  Risk—as the primary destination labels. Do not rename stable internal types or URLs.
- 2026-07-18: Use `Passive alternative` rather than `Passive comparison` because it describes
  the investor's decision while the page copy continues to qualify the modeled proxy mix.
- 2026-07-18: Keep the long report and section anchors. True tabs would hide cross-section
  context and weaken direct-link and print behavior.
- 2026-07-18: Remove desktop-only destination icons before shortening meaningful labels or
  moving the mobile breakpoint substantially upward. Retain icons in the mobile drawer.
- 2026-07-18: Treat scroll-position feedback as location, not selection, using
  `aria-current="location"`; native anchors remain the navigation mechanism.

## Progress log

- 2026-07-18: Reordered and relabeled desktop and mobile destinations as Dashboard,
  Performance, Risk, Factors, Passive alternative, Rebalance, and Data & assumptions. Removed
  decorative destination icons from the desktop row to preserve full labels without changing
  the established responsive breakpoint; mobile drawer icons remain.
- 2026-07-18: Replaced visible Strategy Tear Sheet and tear-sheet validation language across
  the Performance page, Dashboard evidence gate, capability catalog, analytics detail copy,
  product specification, and design source of truth. Stable routes and internal model names
  remain unchanged.
- 2026-07-18: Rebuilt the sticky anchor bar as an `On this page` index with native fragment
  links, scroll-aware `aria-current="location"`, and horizontal active-link reveal. Current
  state is isolated from the chart-heavy report so scrolling does not rerender charts.
- 2026-07-18: Added focused regressions for label order, route continuity, landmark semantics,
  absence of tab roles, scroll-position state, and horizontal active-link reveal. All 22 focused
  tests passed.
- 2026-07-18: Browser-validated the primary row and Performance index at 1728 px and 390 px.
  Native anchors selected the correct section, the current mobile link remained visible, the
  document had no horizontal overflow, and the browser console had no errors or warnings.
- 2026-07-18: `make check` passed with 259 Python tests, 23 skill tests, and 149 frontend tests,
  plus Ruff, formatting, mypy, TypeScript, ESLint, documentation, architecture, API-contract,
  style, publication-safety, production-build, and real-browser smoke checks.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
make dev
```

## Remaining external inputs

- Cross-browser and assistive-technology review before claiming production accessibility
- Usability feedback on the singular `Passive alternative` label after use with real accounts
