# Product design

## Visual thesis

A bright consumer-investing workspace: a persistent white shell, cool near-white canvas,
near-black type, a vivid-green fill and decorative accent, an accessible dark-green
foreground and focus treatment, a graphite benchmark
treatment, rounded hairline decision panels, oversized but restrained decision numbers, and
generous spacing. The product should feel current and energetic without relying on a
condensed ultra-bold display face, copying another product's identity, turning analysis into
entertainment, or weakening its evidence boundaries. The current page-role refinement is
governed by `docs/exec-plans/active/dashboard-decision-first-metrics-workspace.md`; the visual
system it retains was established by `docs/exec-plans/active/designer-reference-redesign.md`.

## Content plan

The application opens on the working surface rather than a marketing hero:

1. Large, persistent primary navigation with portfolio identity and capability status
2. Active-versus-passive decision summary when complete reviewed history is available
3. A visibly separate current-portfolio snapshot with concentration and allocation
4. Holdings detail and position inspector
5. Dedicated risk, rebalance, strategy-tear-sheet, and data views

Dashboard owns the first-screen active-versus-passive decision summary. When benchmark
evidence is complete, it opens with the goal strip and the question
`Are you beating passive?`, followed by paired strategy/benchmark return panels, a qualified
full-period geometric return-edge readout, seven decision statistics, the primary cumulative-
return chart, a cautious active-case interpretation, and read-only benchmark/evidence
context. The return panels use paired CAGR when both values are available and otherwise use
paired cumulative return. The current-portfolio snapshot follows beneath a strong section
boundary so the interface never implies that realized performance came from current holdings
or cost basis. The decision statistics remain in this order even when a value is unavailable:
return edge versus benchmark, annualized alpha, Sharpe, maximum drawdown, annualized
volatility, information ratio, and beta.

Strategy Tear Sheet owns the full historical-analysis workspace. It uses a compact masthead
and section index rather than repeating Dashboard's full decision-summary composition. The
standard linear cumulative-performance chart is the first Growth chart, followed by true-log
and ex-post volatility-matched views. A complete, always-visible
`Metric | Benchmark | Strategy` catalog sits beside the chart stack and presents the seven
decision metrics, supporting diagnostics, and unavailable states in governed order.
The catalog begins with a compact search-and-pin command strip: search is for fuzzy discovery,
while removable, reorderable chips define the custom table view and its row order. `Clear all`
restores the full catalog in governed decision order. Once a custom view exists, the same order
can be edited directly from a grip on each table row.
Methodology retains definitions, assumptions, and evidence gates but does not repeat the
catalog. Growth, risk, drawdown, rolling, calendar, distribution, and methodology evidence
remain available in the long report.
The active-case interpretation is deliberately stricter than the return panel: it becomes
favorable only with a positive return edge, a higher Sharpe ratio, available downside-risk
evidence, and no worse maximum drawdown or annualized volatility. A positive edge with
conflicting or incomplete risk evidence remains neutral and explicitly mixed.
Without valid benchmark alignment, the report keeps an explicit unavailable comparison
state rather than rendering a partial or implied pair.

Each view has one job. Explanatory copy is limited to scope, freshness,
methodology, or action.

## Interaction thesis

- Page changes use a short fade-and-rise sequence to preserve orientation.
- Primary navigation uses a high-contrast active treatment and restrained horizontal motion
  so the current workspace remains obvious at a glance.
- Long analytical reports use a slim horizontally scrollable section index. Strategy Tear
  Sheet keeps that index close to its compact masthead. Related
  performance charts synchronize date hover where the charting surface supports it.
- Dashboard's benchmark-capable decision summary uses a two-column first-screen grid. It
  collapses into one deliberate reading order on tablet and mobile.
- Strategy Tear Sheet pairs its chart stack with the complete comparison catalog on wide
  screens. Narrow layouts preserve chart-first reading order, and wide tables scroll inside
  their own boundary rather than overflowing the document.
- The metric-view builder behaves as an accessible multi-select combobox. Typing opens a short
  ranked result list; Enter or pointer selection pins a metric; Escape closes results; chips
  remove individual metrics; `Clear all` returns to the complete view. Each chip has a visible
  grip for pointer or touch reordering, with Arrow keys plus Home and End providing equivalent
  keyboard movement and a live position announcement. Selected table rows expose equivalent
  grips. A dragged row becomes a single lifted card attached to the pointer, leaves a quiet
  placeholder, and marks the before/after insertion boundary while neighboring rows animate
  into prospective positions. The grip and its focus treatment remain inset within the first
  cell. Reduced motion keeps the pointer-following card, source, and destination states while
  removing displacement transitions. Query text does not silently filter the table before a
  result is pinned. The active drag is owned at the window boundary rather than by the movable
  source row, so release, cancellation, Escape, window blur, or leaving the document always
  settles the floating card. Metric selection and ordering live inside the rail's own render
  boundary, so moving a row never rerenders the chart-heavy report behind it.
- Report-period text is a static evidence label, not an interactive date filter. Controls do
  not appear unless the complete report can recompute atomically for the selected state.
- Comparative charts use visible series keys and direct labels where practical. Strategy
  and benchmark remain distinguishable by line treatment, text, and color, including in
  print and high-contrast contexts.
- Holdings and chart marks share hover and selection emphasis.
- Position detail enters as a right-side inspector so context is not lost.
- Upload and capability changes are confirmed with visible, persistent status.
- Fidelity account setup defaults to the recommended manual workflow: paste the response-only
  BalanceHistory JSON first, then upload positions and raw Activity & Orders or reviewed
  cash-flow CSVs. Raw activity is normalized locally and every ambiguous candidate receives
  an explicit boundary classification before the coverage attestation becomes available.
  The Codex-led evidence workflow remains available as a guided collection option.
- Both CSV evidence cards support multi-select browsing and desktop drag-and-drop, with a
  clear drag-over state and inline rejection of non-CSV files. Keep each removable filename
  list inside its dashed upload boundary so every file is visibly grouped with its evidence leg.
- Each manual evidence input includes a compact question-mark control. Hover and keyboard
  focus reveal readable Fidelity-specific acquisition guidance beside the dialog, without
  covering the import controls. Narrow screens fall back to an in-viewport placement.
- Keep the account display name adjacent to the action that requires it. When an action is
  disabled, state every unmet setup requirement beside that action instead of relying on an
  off-screen field or disabled styling to explain the block.

Motion is removed when the user requests reduced motion.

## Interface invariants

- No generic card mosaic; plain sections and dividers remain the default below the first-screen
  decision layer. Rounded panels may group the decision comparison where that grouping makes
  the active-versus-passive hierarchy easier to scan.
- A standalone metric receives a card only when the metric itself is the interaction or part
  of the governed decision summary.
- Routine screen text remains comfortably readable; analytical rails do not shrink labels or
  values below a consumer-product reading size merely to preserve a desktop column layout.
- Hierarchy comes from scale, spacing, and alignment; routine headings and decision values do
  not use ultra-bold or heavily condensed typography.
- Bright green is reserved for high-contrast fills and decoration. Text, icons that carry
  meaning, borders that communicate state, and keyboard focus use the dark-green token.
- Color is never the only carrier of gain/loss or severity.
- Proxy and unavailable states are visible adjacent to the affected metric.
- Tables remain the drill-down layer beneath chart-led summaries.
- The complete Strategy Tear Sheet comparison catalog remains visible beside the charts on
  wide screens, preserves unavailable rows, and is not duplicated in Methodology. At narrow
  and print widths it follows cumulative performance in the actual DOM and visual order before
  supporting Growth charts, so section navigation and assistive reading order stay aligned.
- Metric-view controls are presentation-only and never change calculations or evidence gates.
  A selected view survives the responsive rail move, hides its controls in print, and prints
  the selected rows in the user-authored chip order. Clearing every chip restores the full
  catalog and its canonical decision order.
- Direct row handles appear only for a pinned custom view. Reordering from a chip or table row
  updates one shared order. The lifted row is a non-interactive visual copy rather than a second
  data surface; row handles and drag feedback never appear in print.
- Print output preserves hierarchy and includes methodology limitations.
- Partial calendar periods, ongoing drawdowns, benchmark proxy lineage or unavailability,
  and the fixed 4.00% annual risk-free assumption remain visible in screen and print output.
- Comparative rolling-window labels use exact observation counts. Ex-post volatility
  matching, arithmetic daily active return, and geometric monthly active return are named
  separately so visual proximity never implies identical methodology.
- `active_return` is a full-period geometric return edge, never an annualized value. The UI
  does not invent a date-range control, passive ending balance, win rate, net-of-fees claim,
  or unqualified worth-the-effort verdict from evidence the contracts do not provide.
- `comparison_available` atomically gates paired values and claims inside the Dashboard
  decision summary, paired chart views, and side-by-side comparison catalog. The Dashboard
  may preserve an explicit unavailable decision state when the gate fails. Relative measures
  are strategy-versus-benchmark outputs; a benchmark reference label never masquerades as a
  benchmark-side alpha, beta, information ratio, active return, or other relative value.
- Benchmark identity and coverage are read-only evidence context until a governed benchmark
  configuration workflow exists; the interface does not imply editable settings.
