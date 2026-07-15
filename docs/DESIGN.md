# Product design

## Visual thesis

A quiet private-wealth workstation: warm paper surfaces, ink-dark typography,
one deep-teal strategy color, a muted-gold benchmark color, precise dividers, and
charts that carry the visual weight without decorative dashboard chrome.

## Content plan

The application opens on the working surface rather than a marketing hero:

1. Portfolio identity, snapshot date, and capability status
2. Decision-relevant metrics and concentration
3. Allocation and risk drivers
4. Holdings detail and position inspector
5. Dedicated risk, rebalance, performance, and data views

Performance owns the full historical tear sheet. Overview remains snapshot-only so the
interface never implies that realized performance came from current holdings or cost basis.
When benchmark evidence is complete, the earlier strategy-only report decision is
superseded by a paired benchmark report: compact evidence masthead; standard, true-log, and
volatility-matched growth; calendar, distribution, active-return, and rolling comparisons;
strategy drawdowns and quantiles; a paired metric and EOY evidence rail; and methodology.
Without valid benchmark alignment, the report keeps an explicit unavailable comparison
state rather than rendering a partial or implied pair.

Risk is a snapshot-weighted model-explanation surface, not a second performance tear sheet. Its
reading order is evidence and decision metrics; modeled-universe capital share versus
modeled risk share with positive-value portfolio share separately visible; exact
per-position explanation; an inspectable historical-or-proxy correlation and covariance
matrix; three deterministic current-snapshot shocks; then complete evidence and limitations.
Unsupported holdings and partial coverage remain visible beside the affected chart, table,
matrix, and shock output.

Each view has one job. Explanatory copy is limited to scope, freshness,
methodology, or action.

## Interaction thesis

- Page changes use a short fade-and-rise sequence to preserve orientation.
- Long analytical reports use a slim horizontally scrollable section index. Related
  performance charts synchronize date hover where the charting surface supports it.
- The benchmark-capable tear sheet uses an approximately two-thirds chart rail and one-third
  evidence rail on wide screens. The rails collapse into one deliberate reading order on
  tablet and mobile; wide tables scroll inside their own boundary rather than overflowing
  the document.
- Comparative charts use visible series keys and direct labels where practical. Strategy
  and benchmark remain distinguishable by line treatment, text, and color, including in
  print and high-contrast contexts.
- Holdings and chart marks share hover and selection emphasis.
- The Risk matrix defaults to correlation, switches locally to annual decimal-return
  covariance, and uses sticky axes plus one arrow-key-navigable active cell. A pair readout
  mirrors pointer and keyboard inspection. Wide matrices scroll inside their own boundary;
  the primary projection is capped at 20 positions with exact scope and modeled-value-share
  disclosure. `Show all` opens a dedicated full-universe workspace with ticker search,
  virtualized rows and columns, sticky pair orientation, and focus restoration so the
  compact Risk-page reading order remains intact. Both matrix surfaces use the same
  platform-independent 28 px internal scrollbar rails with inset product-colored thumbs
  and distinct hover and drag states, keeping the controls nearly as substantial as the
  full-workspace footer.
- When historical exclusions can be repaired with provider data, Risk places one
  `Fetch missing history` action beside the exclusion count. It remains disabled while the
  sequential request is active, reports fetched/reused/failed/deferred totals, and refreshes
  the page projection without adding a separate settings card.
- Position detail enters as a right-side inspector so context is not lost.
- Risk summary metrics and contributor-table column headers expose short plain-language
  definitions on pointer hover and keyboard focus without expanding the page or obscuring
  its scan-first layout.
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

- No generic card mosaic; plain sections and dividers are the default.
- A metric receives a card only when the metric itself is the interaction.
- Color is never the only carrier of gain/loss or severity.
- Proxy and unavailable states are visible adjacent to the affected metric.
- Tables remain the drill-down layer beneath chart-led summaries.
- Risk comparisons identify modeled capital share and modeled risk share by text and mark
  treatment, not color alone. Positive-value portfolio share stays separate, and exact
  position values remain available in the table beneath the chart.
- Risk matrix cells always contain exact numeric values; color is supplementary. Correlation
  and covariance units, historical window/estimator/observations or proxy fallback evidence,
  exclusions, and display truncation remain adjacent on screen and in print. The full matrix
  is requested only when opened and never changes model membership or calculations.
- Risk shocks always retain their fixed percentage assumption, current-snapshot basis,
  coverage, exclusions, and non-forecast label on screen and in print.
- Print output preserves hierarchy and includes methodology limitations.
- Partial calendar periods, ongoing drawdowns, benchmark proxy lineage or unavailability,
  and the fixed 4.00% annual risk-free assumption remain visible in screen and print output.
- Comparative rolling-window labels use exact observation counts. Ex-post volatility
  matching, arithmetic daily active return, and geometric monthly active return are named
  separately so visual proximity never implies identical methodology.
