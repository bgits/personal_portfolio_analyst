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
5. Dedicated risk, factors, rebalance, performance, and data views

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

Factors also owns the explicit passive-replica generation entry point because that is where
the current-snapshot versus historical-loading distinction can be made before provider work
starts. A ready run expands in place to show frozen selected weights beside a complete
portfolio/replica/SPY path. The teal portfolio and muted-gold SPY lines remain continuous;
the clay replica is muted and dashed before the labeled freeze boundary, then solid afterward.
A compact full-history/holdout-only control changes scope without hiding the validation split.
Performance owns the deeper active-versus-passive comparison: the same phase-aware full path,
four holdout diagnostics, a quiet selected-proxy rail, and exact factor-loading differences.
Key Statistics adds the passive replica as a full-period peer with an explicit mixed-scope
note and retains a separately dated holdout validation table.
The general Growth charts use one continuous clay `Replica index` line, because their job is
whole-period performance comparison rather than validation-phase inspection. Matched risk
adds one compact SPY/Replica index target control; it does not add a second chart or duplicate
the phase legend.

Each view has one job. Explanatory copy is limited to scope, freshness,
methodology, or action.

Factors owns the cross-sectional model workspace. Its available state begins with the model
ID and unlicensed-proxy boundary, then moves through compact coverage and classification
metrics, zero-centered style-exposure rails, a selected-factor driver rail, direct-sector and
economic-theme capital summaries, and model lineage. Its unavailable state leads with one
Generate factor analysis action and the exact source or evidence gate. Compilation is a quiet
acquisition rail: a persistent stage ledger and factor-specific direct, returns-based,
provided, and unavailable coverage rails replace modal progress or decorative cards. Partial
scores say `Covered holdings only`, omit policy-band state, and retain exact missing weight.
Scoped Analysis, Rebalance, and Run notices remain readable after refresh, while normalized
CSV recedes into an Advanced external evidence disclosure. Model boundary rows expose source
version, evidence-through date, and retrieval time; compilation counts say `Holdings with any
score`, not `Resolved holdings`. Compact summary metrics use restrained help icons with concise
tooltips that open on hover, keyboard focus, or touch and dismiss on blur or Escape. Risk
remains the separate `proxy_covariance_v1` surface and does not inherit factor-risk claims.

Rebalance Lab keeps risk targets and Factor guardrails as two explicit modes. Factor
guardrails is a calm policy workspace rather than a control-card grid. Its reading order is
scenario scope, fully covered factor selection, explicitly approved current or reviewed
destinations, optional classification constraints, limits, and factor bands. Included versus
omitted evidence is more prominent than numeric solver controls. Placeholder classifications
disable sector and theme switches instead of appearing as one concentration. Illustrative
least-change and long-run presets, position and destination limits, turnover budget, and
enabled factor bands remain editable before any solve. A successful scenario
shows current-to-target factor posture, one-way turnover, illustrative deltas, sales, and
aggregate-basis gain estimates. A failed scenario shows its reason and no target portfolio.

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
- Factor generation is an explicit mutation. The primary control becomes busy while the
  compilation is active, status follows the durable compilation through its stages, and the
  dashboard refreshes after every terminal result so blocked and failed evidence remains visible
  after navigation as well as reload. A portfolio change cancels client polling for the old
  portfolio without implying that persisted server state was deleted.
- A blocked or failed refresh never hides a previously valid factor model. The model remains
  available with a clear prior-model-preserved status and the new compilation's exact issues.
- Manual and automated replacement controls cross-lock while either mutation is in flight. A
  completed run that no longer owns the attached model is labeled `Ready run · superseded`,
  and stopped preflight work says `Formula not acquired` rather than displaying a placeholder
  as provider lineage.
- Passive-replica generation uses a separate compact stage rail for proxy prices, factor
  alignment, fit, holdout validation, and persistence. The eligible catalog is a disclosure,
  not a product grid. A ready run shows selected weights and the held-out path on Factors and
  directs the user to Performance for deeper diagnostics; a failed refresh states when the
  prior validated result remains visible.
- The Performance replica section leads with the holdout question and dates, not the solver.
  Weights, factor differences, and methodology follow the path comparison. Residual return is
  never promoted as alpha, and every completed result retains the research-only, no-trade,
  no-fees/tax/spread boundary.
- Replica values in Key Statistics always carry their own holdout dates and sit in a distinct
  table. They never share a row with values calculated over the longer tear-sheet interval.
- Analysis readiness, strict full-model readiness, and scoped-scenario configurability are
  separate labels. Positive per-factor generated coverage may unlock covered-only analytical
  orientation. Only fully covered factors are selectable, and a scoped scenario also requires
  a compatible destination the user approves.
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
- Factor rails center on zero but state that zero is a reference point rather than the
  optimization objective. Each rail carries its signed value, direction, band, and text
  status; selection reveals the largest positive and negative holding contributions.
- The advanced factor evidence disclosure keeps the file picker with its required source,
  date, benchmark, and score-convention metadata and remains reachable after generation or
  attachment. Incomplete reviewed uploads remain rejected; generated per-factor gaps become
  explicit unavailable coverage without inventing a normalized value.
- Sector, economic-theme, and country summaries stay visually and verbally distinct. They are
  supplied security-level classifications, not fund look-through, standardized style factors,
  or factor-risk contributions.
- Scenario output prints every concentration check, fixed unsupported holdings, factor bands,
  and basis-coverage state with any feasible target.
- Factor and destination checkbox changes immediately update the scope counts and run-state
  explanation. Incompatible destinations remain visible with their missing-factor state;
  selected destinations can always be deselected. Omitted band inputs become visibly inert.

Motion is removed when the user requests reduced motion.

## Interface invariants

- No generic card mosaic; plain sections and dividers are the default.
- A metric receives a card only when the metric itself is the interaction.
- Color is never the only carrier of gain/loss or severity.
- Proxy and unavailable states are visible adjacent to the affected metric.
- Factor surfaces always retain model ID, source, exposure date, benchmark, score convention,
  coverage, and the statement that covariance and security-specific risk are absent.
- Compilation status never presents acquisition progress as analytical coverage. Stage counts,
  factor evidence rails, scoped notices, and analysis/rebalance readiness are named separately;
  price characteristics never appear as complete ten-factor fundamentals.
- The advanced CSV path remains keyboard reachable and visibly secondary; synthetic template
  data is labeled illustrative at the point of access.
- Factor-band severity is never communicated by color alone; signed scores and text status
  remain available in screen and print output.
- Factor scenario presets are labeled as illustrative starting points, not recommendations,
  and no result is styled as an order ticket or execution preview.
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
