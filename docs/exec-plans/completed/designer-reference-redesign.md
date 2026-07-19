# Designer-reference application redesign

Status: Completed
Started: 2026-07-14
Completed: 2026-07-14
Archived: 2026-07-19

## Outcome

Translate the supplied designer reference into Portfolio Analyst's working surfaces: a
bright consumer-investing shell, one prominent active-versus-passive question, a compact
goal strip, and a two-column decision summary that puts the strategy/benchmark result and
key statistics ahead of the long analytical report. Preserve the existing deterministic
metrics, evidence gates, private-data boundary, and complete methodology trail.

## Non-goals

- Copying HyperOpen branding, identity controls, notifications, or trading affordances
- Adding date-range controls before every metric and chart can recompute atomically
- Presenting raw account balances as comparable passive ending values when external flows exist
- Relabeling full-period geometric active return as annualized excess return
- Inventing a benchmark win rate, fee claim, or unconditional worth-the-effort verdict
- Changing analytics, API projections, benchmark configuration, or storage behavior

## Evidence and constraints

- The supplied reference establishes the desired visual hierarchy but includes controls and
  claims that the current typed contracts do not support.
- `comparison_available` remains the atomic gate for every relative summary.
- The configured ETF remains a named proxy rather than an editable or uniquely correct passive
  alternative.
- The material flow-adjusted estimate boundary, fixed-risk-free assumptions, partial periods,
  proxy lineage, and unavailable gates remain visible on screen and in print. The technical
  return-method label remains in analytics/API contracts rather than repeating beneath charts.
- The reference uses card grouping intentionally in the decision layer; the deeper report
  remains largely cardless so long-form analysis stays readable.

## Visual thesis

A crisp consumer-investing workspace with a white navigation bar, cool near-white canvas,
near-black type, vivid green active states, graphite benchmark treatment, rounded hairline
decision panels, large but not heavy numbers, and quiet shadows used only to establish the
first-screen hierarchy.

## Content plan

1. Persistent white shell with product identity, primary navigation, portfolio context, and
   existing account actions
2. Performance-only goal strip and the question `Are you beating passive?`
3. Strategy-versus-benchmark result, qualified evidence readout, cumulative return path, and
   prioritized key statistics
4. Benchmark/evidence context and a cautious effort interpretation that explicitly names what
   the model does not measure
5. Existing growth, calendar, rolling, drawdown, distribution, and methodology sections

## Interaction thesis

- Use an active green underline and subtle icon shift to make navigation state immediate.
- Retain the short page fade-and-rise entrance and add restrained panel/row hover feedback.
- Collapse the decision grid into a deliberate mobile reading order while keeping the section
  index horizontally scrollable and respecting reduced motion.

## Milestones

- [x] Audit the supplied reference against the current shell, Performance report, typed metric
  contract, responsive rules, and analytical guardrails.
- [x] Record the supported visual/content translation and the unsupported reference elements.
- [x] Restyle the global shell and shared surfaces around the white, green-underlined reference.
- [x] Recompose the Performance first viewport into a decision-first comparison dashboard.
- [x] Preserve the full analytical report below the new summary without duplicating its primary
  cumulative chart.
- [x] Add focused regressions and update governing design/product documentation.
- [x] Run `make check` and browser-validate desktop, mobile, reduced-motion, and print states with
  deterministic synthetic comparison data.

## Acceptance criteria

- The first complete Performance viewport visibly answers the active-versus-passive question
  before presenting secondary diagnostics.
- Relative claims render only when `comparison_available` is true and use the metric's actual
  full-period or annualized semantics without relabeling.
- The top shell matches the reference's white surface, black navigation, and green underline
  while retaining Portfolio Analyst branding, portfolio selection, setup, refresh, and print.
- Key statistics use the governed priority order at a consumer-readable size; supporting metrics
  and exact unavailable reasons remain accessible lower in the report.
- No fake date filter, benchmark balance, monthly win rate, fee claim, or binary effort verdict
  appears.
- The mobile document has no horizontal overflow at 390 px and the drawer remains keyboard
  operable.
- Print preserves the decision summary, methodology boundaries, and analytical detail.
- `make check` passes and browser validation reports no console diagnostics.

## Decision log

- 2026-07-14: Treat the reference as an art-direction and hierarchy source, not a request to add
  unsupported analytical features or copy another product's identity.
- 2026-07-14: Use a two-column first-screen summary above the existing long report; move the
  cumulative chart into that summary and remove its duplicate from the Growth section.
- 2026-07-14: Keep relative metrics as single `vs benchmark` outcomes and paired absolute/risk
  metrics as explicit strategy and benchmark comparisons.
- 2026-07-14: Use qualified language about whether the evidence favors active management and
  explicitly state that time, taxes, concentration, and effort are outside the verdict.

## Progress log

- 2026-07-14: Inspected the source image at full resolution and mapped every visible region to
  the current application components and available metrics.
- 2026-07-14: Confirmed the current frontend tests, TypeScript, lint, and documentation checks pass
  before the second-pass redesign.
- 2026-07-14: Implemented the white navigation shell, green active underline, performance goal
  strip, direct question, paired return comparison, seven-stat decision rail, primary cumulative
  chart, qualified active-case readout, and read-only benchmark context. The detailed report and
  evidence gates remain available below the decision layer.
- 2026-07-14: `make check` passed with 68 Python and 22 frontend tests plus Ruff, formatting,
  ESLint, TypeScript, documentation, architecture, and production-build checks. Deterministic
  synthetic browser checks passed from 1440 through 390 px, including the 721/700 px compact-
  header boundary, with no document overflow or console diagnostics; the mobile drawer,
  keyboard focus, retained mobile metric definitions, reduced-motion behavior, and print-media
  layout were also inspected.
- 2026-07-14: Final review separated return-edge tone from the stricter active-case tone,
  made equal risk comparisons neutral, restricted bright green to fills and decoration,
  raised foreground/focus contrast to 5.27:1 on white, and added a regression for mixed and
  adverse risk evidence.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
```

## Remaining external inputs

- User confirmation when the configured benchmark is not the desired passive comparison
- Cross-browser and assistive-technology review before claiming production accessibility
