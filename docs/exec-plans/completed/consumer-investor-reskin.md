# Consumer-investor decision hierarchy and reskin

Status: Completed
Started: 2026-07-14
Completed: 2026-07-14
Archived: 2026-07-19

## Outcome

Make the application answer its primary user question more directly: did active stock
picking beat a comparable passive alternative on a risk-adjusted basis by enough to justify
the additional time, effort, concentration, and downside risk? Reorder the Performance key
statistics around that decision and replace the small, institutional visual treatment with
a more readable, current consumer-investing workspace.

This completed first pass established the product goal, presentation adapter, and readable
type scale. The subsequent designer-reference refinement is governed by
`designer-reference-redesign.md`; it supersedes this plan's shell palette and first-screen
composition while preserving its analytical and evidence decisions.

## Non-goals

- Changing return calculations, benchmark alignment, evidence gates, or metric definitions
- Claiming that one configured ETF proxy is uniquely appropriate for every portfolio
- Converting analytical decision support into personalized investment advice
- Hiding unavailable metrics, Modified Dietz limitations, proxy lineage, or risk-free-rate
  assumptions
- Copying another brokerage's brand, trade flows, gamification, or visual assets

## Evidence and constraints

- The analytics/API contract already exposes aligned geometric active return, information
  ratio, paired Sharpe, alpha, return, volatility, and drawdown measures. Before this plan,
  the UI rendered metric construction order without a presentation adapter.
- Comparison availability remains atomic and the configured benchmark remains a named ETF
  proxy, not an automatically selected or uniquely suitable passive alternative.
- The prior layout reserves a fixed desktop sidebar and a narrow evidence rail whose labels
  and values reach 6.5-8 px. The primary readability defect is structural as well as
  cosmetic.
- The flow-adjusted estimate boundary, benchmark lineage, fixed risk-free assumptions,
  unavailable gates, and partial-period labels must survive screen, responsive, and print
  layouts. The technical return-method label stays in analytics/API contracts rather than
  repeating across the investor-facing UI.
- The application is local-first. Typography and visual assets cannot depend on runtime font
  or image requests.

## Visual thesis

A crisp, dark-and-light consumer-investing workspace with oversized decision numbers, a
neutral system sans at restrained semibold weights, electric green as the primary action and
strategy accent, and indigo reserved for the benchmark series. Generous spacing and decisive
dividers replace tiny institutional report furniture without making the interface feel heavy.
The later designer-reference plan replaces the dark shell and indigo benchmark treatment
with a white shell, green navigation state, and graphite benchmark treatment.

## Content plan

1. Large persistent product and primary navigation
2. Portfolio context and evidence status
3. Active-versus-passive decision statistics in explicit priority order
4. Supporting growth, risk, drawdown, rolling, calendar, and distribution evidence
5. Compact methodology and input-gate disclosures

## Interaction thesis

- Retain the short page entrance to establish hierarchy without delaying use.
- Give navigation and primary actions fast lift/indicator transitions with visible focus.
- Use row and chart hover feedback to improve scanning while preserving reduced-motion and
  print behavior.

## Milestones

- [x] Audit the shell, global type scale, Performance report, metric contract, tests, and
  governing documentation.
- [x] Record the active-versus-passive product goal and the visual/content direction.
- [x] Move the primary navigation into a larger top-level desktop treatment and preserve the
  mobile drawer.
- [x] Reorder key statistics around active return, risk-adjusted efficiency, absolute
  outcome, risk, and drawdown before secondary diagnostics.
- [x] Remove the redundant top-level return-method information box and repeated chart labels
  while retaining the material limitation once in plain-language methodology copy.
- [x] Increase type sizes and spacing across the application and update strategy/benchmark
  colors without weakening accessibility, responsive behavior, or print.
- [x] Add focused ordering and UI regressions, run `make check`, and browser-validate desktop
  and mobile layouts.

## Acceptance criteria

- `AGENTS.md` states the active-versus-passive, risk-adjusted product north star.
- With an aligned benchmark, full-period geometric active return, annualized alpha, Sharpe,
  maximum drawdown, annualized volatility, information ratio, and beta appear in that order
  before secondary statistical diagnostics.
- The statistic order is explicit and test-covered rather than inherited from API order.
- The Performance page does not expose or repeat the technical return-method label; benchmark
  readiness, proxy lineage, assumptions, and the flow-adjusted estimate limitation remain
  available where they affect an investor decision.
- Desktop primary navigation is prominent and readable; the mobile menu remains keyboard
  accessible and the document has no horizontal overflow at 390 px.
- Routine labels, table values, and explanatory copy are materially larger than the previous
  6.5-13 px institutional treatment.
- Strategy and benchmark remain distinguishable by label, line treatment, and color in
  screen, high-contrast, and print contexts.
- `make check` passes and browser validation reports no console diagnostics.

## Decision log

- 2026-07-18: Remove the analysis-availability strip from every workspace. Destination pages
  already expose actionable status in context, while Data & assumptions retains the complete
  capability manifest for deliberate inspection.
- 2026-07-18: Remove the repeated technical return-method label from the Dashboard, including
  chart captions, Data source metadata, the monthly fallback, and the Codex setup prompt.
  Preserve the analytics/API value and state the material flow-adjusted, not-exact-TWR
  limitation once in plain language under Methodology.
- 2026-07-17: Keep market-data vendor identity inside the ingestion and service layers. The
  investor-facing UI names the benchmark proxy, evidence method, coverage, and alignment state
  without exposing provider brands or repeating provider diagnostics.
- 2026-07-14: Treat direct geometric active return as the first decision metric, followed by
  risk-adjusted efficiency, absolute outcome, realized risk, drawdown, and then supporting
  relationship/distribution diagnostics.
- 2026-07-14: Keep ordering in the presentation adapter so the deterministic analytics/API
  contract remains stable for other consumers.
- 2026-07-14: Preserve methodology detail but remove the redundant full-width callout at the
  top of the tear sheet.
- 2026-07-14: Use a Robinhood-adjacent level of clarity and energy, not its branding,
  gamification, or trading affordances.
- 2026-07-14: The first pass kept nine decision statistics visible and moved relationship,
  distribution, period-behavior, assumption, and unsupported diagnostics into an explicit
  supporting-statistics disclosure. The designer-reference decision below supersedes that
  first-screen composition.
- 2026-07-14: Apply the compact evidence-line treatment to both the reviewed daily tear sheet
  and the legacy monthly Modified Dietz fallback so neither path opens with a large callout.
- 2026-07-14: Following visual review, replace the condensed heavy display treatment with one
  neutral system family, a 600 maximum routine weight, and less aggressive letter tightening.
- 2026-07-14: The designer-reference refinement narrows the first-screen key statistics to
  return edge versus benchmark, annualized alpha, Sharpe, maximum drawdown, annualized
  volatility, information ratio, and beta. Paired CAGR, or cumulative return when CAGR is
  unavailable, moves into the comparison hero rather than duplicating those outcomes in the
  key-stat list.
- 2026-07-14: Keep `active_return` labeled as a full-period geometric edge. Do not introduce
  unsupported date filters, passive dollar counterfactuals, win rates, net-of-fees claims, or
  an unqualified verdict about whether the user's effort was worthwhile.

## Progress log

- 2026-07-18: Removed the shared capability-strip component, its Dashboard duplicate, and its
  screen/print styling so Portfolio and the other workspaces begin directly with their primary
  content.
- 2026-07-18: Removed repeated return-method plumbing from performance charts and replaced
  user-facing technical labels with decision-relevant availability and limitation copy.
- 2026-07-17: Removed market-data vendor names and repeated unavailable-state diagnostics from
  the Overview, Performance, Risk, Factors, and Data presentation layers while retaining the
  analytical gates and provider identifiers in internal contracts.
- 2026-07-14: Audited the repository sources of truth, report components, metric projection,
  responsive styling, and focused frontend tests.
- 2026-07-14: Created this execution plan before behavior and visual implementation.
- 2026-07-14: Rebuilt the shell around a sticky horizontal desktop header and keyboard-
  accessible mobile drawer; enlarged the type scale, controls, metric values, and analytical
  rails; and centralized the strategy/benchmark chart palette.
- 2026-07-14: Added a stable presentation-order adapter, full-width active-versus-passive
  scorecard, supporting-statistics disclosure, and focused catalog/shell/fallback regressions.
- 2026-07-14: `make check` passed with 68 Python tests and 20 frontend tests plus Ruff,
  formatting, ESLint, TypeScript, docs, architecture, and production-build checks. Synthetic
  browser checks passed at 1440 px, 1280 px, and 390 px with zero console warnings/errors,
  no mobile document overflow, and a legible print layout.
- 2026-07-14: Responded to visual review by removing the condensed heavy face, lowering the
  interface-wide weight ceiling to 600, and relaxing headline tracking while preserving the
  larger type scale. Rechecked the overview and strategy tear sheet at 1440 px and 390 px;
  mobile retained zero document overflow and the browser console remained clean.
- 2026-07-14: Completed the superseding `designer-reference-redesign.md` refinement, including
  the translated shell and Performance decision summary plus its final harness, responsive,
  mobile-drawer, and print validation.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
make dev
```

## Remaining external inputs

- User confirmation when the configured benchmark proxy is not the intended passive
  comparison for a particular portfolio
- Cross-browser and assistive-technology review before claiming production accessibility
