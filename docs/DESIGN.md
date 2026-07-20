# Product design

## Visual thesis

A bright consumer-investing workspace: a persistent white shell, cool near-white canvas,
near-black type, a vivid-green fill and decorative accent, an accessible dark-green
foreground and focus treatment, a graphite benchmark
treatment, rounded hairline decision panels, oversized but restrained decision numbers, and
generous spacing. The product should feel current and energetic without relying on a
condensed ultra-bold display face, copying another product's identity, turning analysis into
entertainment, or weakening its evidence boundaries. The current page-role refinement was
governed by `docs/exec-plans/completed/dashboard-decision-first-metrics-workspace.md`; the visual
system it retains was established by `docs/exec-plans/completed/designer-reference-redesign.md`.

## Content plan

The application opens on the working surface rather than a marketing hero:

1. Large, persistent primary navigation with portfolio identity and capability status
2. Active-versus-passive decision summary when complete reviewed history is available
3. A visibly separate current-portfolio snapshot with concentration and allocation
4. Holdings detail and position inspector
5. Dedicated Performance, Risk, Factors, Passive alternative, Rebalance, and Data &
   assumptions views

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

Performance owns the full historical-analysis workspace. It uses a compact masthead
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
Dashboard decision-statistic values use green for favorable evidence and red for unfavorable
evidence. Return edge, alpha, and information ratio compare with zero; Sharpe compares higher,
while maximum drawdown compares shallower and annualized volatility compares lower than the
benchmark. Equal results and beta remain neutral, and unavailable evidence keeps its unavailable
treatment.

Risk is a snapshot-weighted model-explanation surface, not a second historical-performance report. Its
reading order is evidence and decision metrics; modeled-universe capital share versus
modeled risk share with positive-value portfolio share separately visible; exact
per-position explanation; an inspectable historical-or-proxy correlation and covariance
matrix; one user-configurable benchmark decline with a dominant input, response, relative result,
and holding-driver ledger; secondary fixed position shocks; then complete evidence and limitations.
Unsupported holdings and partial coverage remain visible beside the affected chart, table,
matrix, and shock output.

Passive comparison owns the explicit passive-replica generation entry point so a central
active-versus-passive question is never buried inside current-holdings style analysis. The page
states the current-snapshot versus historical-loading distinction before provider work starts.
For an illustrative demo portfolio, the same workspace says that the demo mix is prepared
automatically from bundled historical returns and opens with its ready result; the build/refit
surface moves below all ready evidence rather than leading with an action that is no longer
required. An account without a validated replica still sees the build surface first. The demo does
not ask the visitor to supply cash-flow evidence or configure market data for the sample account.
A ready run expands in place to show frozen selected weights beside a complete
portfolio/replica/SPY path. The teal portfolio and muted-gold SPY lines remain continuous;
the clay replica is muted and dashed before the labeled freeze boundary, then solid afterward.
A compact full-history/holdout-only control changes scope without hiding the validation split.
Once a complete path is ready, its `Risk-scaled passive test` workbench becomes the first section
after the page title, before holdout diagnostics, selected weights, or factor-loading details.
The larger replica-introduction masthead is removed on this action-oriented page; its fit-period
and later-validation context remains available in a compact native disclosure immediately below
the workbench. The governed Performance report retains the fuller visible comparison heading.
This is the point where
an investor can act on the page's question without mistaking the hypothetical for the governed
Performance report. A narrow instrument rail chooses the ETF proxy or replica index,
sets exposure and margin cost, and offers one prominent portfolio-volatility match action. The
adjacent canvas keeps portfolio, unlevered source, and financed scenario on one date axis. Replica
mode preserves the dashed backcast and solid holdout boundary; ETF mode removes that phase device.
Outcome typography leads with scenario total return and the portfolio return gap, explicitly
labeled `not alpha`, followed by volatility, financing drag, tracking error, and drawdown.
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

Investor-facing copy follows a three-level accessibility hierarchy. Headings, status labels,
and first-read explanations state what the result means, what supports it, and what the investor
can do next in plain language. Estimate, proxy, current-snapshot, missing-coverage, exclusion,
and action-required boundaries remain adjacent to the affected result. Model identifiers,
estimator names, coefficients, annualization rules, and detailed assumptions live inside
contextual native `How this is calculated` disclosures. Data & assumptions retains the complete
technical audit trail in focused disclosures rather than one dense methodology paragraph.
Progressive disclosure reduces cognitive load; it never hides a limitation that could change an
investor's interpretation.

Data & assumptions places a compact export action rail beside the page title: account balances
when accepted imported evidence permits it, daily performance when a supported daily series is
available, holdings, and the full analysis package. The actions wrap at narrow widths and retain
plain, distinct labels instead of collapsing into an ambiguous download menu. Each revision card
has a quiet `Download package` action so the requested historical snapshot is explicit.

Factors owns the cross-sectional model workspace. Its available state is titled `Style &
exposures` and begins with a plain-language current-lean narrative, the three largest tilts,
top holdings driving each tilt, evidence state, and exact missing coverage. Compact coverage
and classification metrics, zero-centered style-exposure rails, a selected-factor driver rail,
direct-sector and economic-theme capital summaries, and model lineage follow. The top-level
boundary says that estimated exposures are clearly labeled; the unfamiliar institutional
licensing boundary lives under Data & assumptions, Style-exposure methodology, Licensing and
model boundaries. Its unavailable state leads with one `Analyze style exposures` action and
the exact source or evidence gate. Compilation is a quiet
acquisition rail: a persistent stage ledger and factor-specific direct, returns-based,
provided, and unavailable coverage rails replace modal progress or decorative cards. Partial
scores say `Covered holdings only`, omit policy-band state, and retain exact missing weight.
Quota waiting is a clock-marked continuation state, not a failed compilation: the same ledger
shows prepared/total price histories, reused/fetched counts, and the exact automatic retry time
while keeping Generate/Refresh and external replacement controls locked.
Scoped Analysis, Rebalance, and Run notices remain readable after refresh, while normalized
CSV recedes into an Advanced external evidence disclosure. Model boundary rows expose source
version, evidence-through date, and retrieval time; compilation counts say `Holdings with any
score`, not `Resolved holdings`. Compact summary metrics use restrained help icons with concise
tooltips that open on hover, keyboard focus, or touch and dismiss on blur or Escape. Risk
remains the separate `proxy_covariance_v1` surface and does not inherit factor-risk claims.

Rebalance Lab keeps Risk targets and Factor guardrails as its two explicit modes. Within Risk
targets, Maximum Sharpe opens a calm Black-Litterman belief inspector beside the frontier rather
than a separate dashboard surface. Search, current weight, blank-by-default annual return,
confidence, and posterior return fit inside a bounded asset ledger; target weights and modeled
changes remain in the shared allocation drill-down. User assumptions remain visually and verbally
distinct from historical evidence and are never presented as application forecasts.

One quiet utility rail sits beneath the inspector explanation. Export CSV, Import CSV, and Work in
Codex use compact line-separated actions rather than cards or a modal. A pending or completed Codex
handoff occupies one inline strip: the pending state keeps a visible Open Codex fallback, while the
completed state says `Codex draft ready` and presents Apply and Dismiss. The asset ledger and
frontier remain visually dominant.

The posterior frontier moves in green and owns the chart scale. A small unchecked comparison
control in the chart key can add the graphite-dashed historical curve and expand the axes to both
models. Valid edits update after a short pause, retain the last complete curve while solving, and
need no build button. Clearing restores history immediately. Narrow screens stack the chart and
inspector, compress each asset into labeled pairs, and keep the asset ledger internally
scrollable.

When historical
security-return gates pass, Risk targets opens with one dominant risk-return map rather than a
metric-card grid. Its reading order is current/minimum-variance/maximum-Sharpe/risk-parity
presets, four exact selected-point metrics, a quiet cloud of feasible portfolios beneath a crisp
efficient boundary, evidence interpretation, linked allocation changes, and the analytical
boundary. Any cloud or frontier point is selectable and drives the same metrics, guide, copy,
and allocation drill-down. That ledger leads with the 10 largest absolute changes, states the
modeled and excluded counts, and offers one restrained disclosure into a focusable scroll region
containing every modeled position. The evidence column and ledger summary separately name
material near-history exceptions so a shortened series is never visually equivalent to the
standard three-year core. Green carries the frontier policy; near-black marks current; shape,
outline, and labels distinguish named points without relying on color. Proxy-only state keeps
the older risk paths and explains why no return axis exists.

Factor guardrails is a calm policy workspace rather than a control-card grid. Its reading order is
scenario scope, fully covered factor selection, explicitly approved current or reviewed
destinations, optional classification constraints, limits, and factor bands. Included versus
omitted evidence is more prominent than numeric solver controls. Placeholder classifications
disable sector and theme switches instead of appearing as one concentration. Illustrative
least-change and long-run presets, position and destination limits, turnover budget, and
enabled factor bands remain editable before any solve. A successful scenario
shows current-to-target factor posture, one-way turnover, illustrative deltas, sales, and
aggregate-basis gain estimates. A failed scenario shows its reason and no target portfolio.

## Interaction thesis

- The header portfolio picker is a custom select-only combobox. Its closed state keeps the
  portfolio name, account/demo context, and snapshot date readable; its listbox gives every
  option the same context, marks the current selection explicitly, and supports pointer,
  Arrow, Home, End, typeahead, Enter, and Escape interaction with visible focus restoration.
- Every primary workspace has a canonical portfolio-scoped URL. Primary navigation and
  portfolio changes participate in browser Back and Forward history; reloads, bookmarks, and
  support links retain the selected portfolio, view, and bounded inspectable query state.
- Page changes use a short fade-and-rise sequence to preserve orientation.
- Primary navigation uses a high-contrast active treatment and restrained horizontal motion
  so the current workspace remains obvious at a glance.
- Long analytical reports use a slim horizontally scrollable section index. Strategy Tear
  Sheet keeps that index close to its compact masthead. Related
  performance charts synchronize date hover where the charting surface supports it.
- Dashboard's benchmark-capable decision summary uses a two-column first-screen grid. It
  collapses into one deliberate reading order on tablet and mobile.
- Rebalance frontier scenario changes animate the selected underline, exact metrics, guide, and
  allocation rails together. A range control provides one keyboard- and touch-operable path
  through every sampled frontier portfolio, with an exact risk/return/Sharpe readout. On narrow
  screens, scenario choices become an internally scrolling snap rail, the chart and evidence
  stack, and allocation rows retain their paired values without document overflow.
- Return-view updates use one restrained curve and metric transition after the debounced posterior
  frontier arrives. Inputs stay editable, and the last complete curve remains visible while a
  replacement is running.
- Historical comparison begins off. Its compact checkbox changes both curve visibility and chart
  domain so the posterior frontier remains legible rather than flattened against a wider
  historical range.
- Return-view export does not change model state. Import replaces drafts only after complete-file
  validation. Work in Codex may attempt the desktop deep link after creating its temporary local
  worksheet, but retains a visible fallback link. Browser polling ends when the draft completes or
  the inspector unmounts; applying the draft is the only action that feeds it into the existing
  debounced posterior update.
- Performance pairs its chart stack with the complete comparison catalog on wide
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
- Methodology disclosures use native `details` and `summary`, have visible keyboard focus, keep
  material limitations outside the collapsed region, and expand in print so the audit trail is
  preserved.
- Reviewed onboarding and updates return to Dashboard with one `Preparing your analysis`
  surface. While any task is non-ready, it keeps account data usable, summarizes benchmark,
  passive, style, and historical-risk preparation, shows estimated availability, and links each
  task to its detailed destination. The surface disappears when every task is ready, returning
  that space to the investor's account analysis. A transition to ready produces one compact
  in-app notification; print omits transient preparation UI.
- Every non-ready preparation item has a visible explanation below the task rail rather than a
  hover-only title. Waiting history shows processed/total securities, automatic resume time, and
  estimated availability. Completed collection that fails the historical-risk gate says that
  collection finished, names the model gate, and shows no provider-wait estimate.
- The setup workspace warns before import when backend market data is not connected, states the
  affected capabilities, and keeps import available. It never asks for or displays a key.
- Factor generation starts from the reviewed data mutation and remains explicitly refreshable.
  The primary control becomes busy while the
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
  not a product grid. A ready run shows selected weights and the held-out path on Passive comparison and
  directs the user to Performance for deeper diagnostics; a failed refresh states when the
  prior validated result remains visible.
- Quota waiting is not styled as failure. A paused replica keeps its action locked, replaces the
  stage spinner with a clock, shows completed/total proxy prices plus reused/fetched counts, and
  names the automatic retry time. Client polling slows during a long cooldown and returns to the
  active cadence as that time approaches.
- Portfolio-level timing uses the persisted request window and remaining child checkpoints. It
  is labeled conservative, names exact retry times when paused, and does not promise a timestamp
  when provider configuration or eligibility is missing.
- The Performance replica section leads with the holdout question and dates, not the solver.
  Weights, factor differences, and methodology follow the path comparison. Residual return is
  never promoted as alpha, and every completed result retains the research-only, no-trade,
  no-fees/tax/spread boundary.
- The leveraged passive workbench updates the existing path in place. Source changes are
  immediate. Exposure movement coalesces a chart-only preview to animation frames while the
  request-scoped calculation remains debounced; a small status moves from `Previewing chart` to
  `Checking preview` and then `Scenario current`. The prior verified summary and metrics remain
  readable but muted until reconciliation. The match action visibly snaps exposure to the
  portfolio's realized volatility. Invalid margin input states its 0%–30% bound, and
  reduced-motion preferences remove entrance, result-settle, and opacity-transition animation.
  Interactive controls disappear in print while only the settled path, assumptions, metrics, and
  limitations remain.
- Replica values in Key Statistics always carry their own holdout dates and sit in a distinct
  table. They never share a row with values calculated over the longer tear-sheet interval.
- Analysis readiness, strict full-model readiness, and scoped-scenario configurability are
  separate labels. Positive per-factor generated coverage may unlock covered-only analytical
  orientation. Only fully covered factors are selectable, and a scoped scenario also requires
  a compatible destination the user approves.
- For an existing non-demo account, the primary shell action says `Update data` and the setup
  workspace defaults to `Update this portfolio`. `Create another portfolio` remains an explicit
  adjacent choice; an update must never silently create a duplicate account.
- Fidelity setup is a single manual import path. It starts with a pasted BalanceHistory response
  JSON already in the user's possession, then positions and raw Activity & Orders or reviewed
  cash-flow CSVs already on the user's device. There is no method selector, generated assistant
  prompt, or authenticated-session acquisition guidance. New analyses and existing-account
  updates use the same user-supplied-input boundary; updates retain preflight and apply.
- Setup copy describes what the investor provides, what the product checks, and what is saved
  locally. API, ETL, atomicity, normalization, SQLite, and revision terminology remain in
  engineering documentation and diagnostics rather than onboarding copy.
- The update path uses the same evidence and cash-flow review gates, then replaces the final
  action with `Review proposed update`. The confirmation summarizes revision number, new
  valuation days, holdings added/removed/changed, reused decisions, and invalidated analyses.
  After apply, Dashboard opens with a dismissible `What changed?` summary before the decision
  surface. Snapshot-bound output is described as needing regeneration, never as silently
  carried forward.
- The positions and activity CSV evidence cards support multi-select browsing and desktop
  drag-and-drop, while daily account values use a paste-only JSON field. File cards have a clear
  drag-over state and inline rejection of non-CSV files. Keep each removable filename list inside
  its dashed upload boundary so every file is visibly grouped with its evidence leg.
- Each manual evidence input includes a compact question-mark control. Hover and keyboard
  focus reveal readable file requirements beside the dialog without suggesting automated
  acquisition. Narrow screens fall back to an in-viewport placement.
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
- Efficient-frontier baseline labels always say historical arithmetic return or ex-post fit.
  Active Black-Litterman labels say posterior expected return or posterior Sharpe, and the
  optional historical curve remains visually distinguishable by line style as well as color.
  Maximum Sharpe is never styled as a recommendation, and proxy covariance never receives a
  decorative return curve.
- The bundled demo keeps that chart-led composition and uses hypothetical-history language. It
  distinguishes observed security/benchmark returns from the constructed quarterly-rebalanced
  portfolio and never presents the result as investor history. Bundled inputs load locally before
  the first view; a failed integrity gate leaves the affected workspaces unavailable rather than
  mixing sources. One stable hypothetical-model status remains visible while presets and return
  views change.
- CSV and Codex utilities remain secondary to the return-view ledger. A completed Codex worksheet
  is labeled a draft, and Apply remains a local investor action rather than an agent completion
  step.
- The complete Performance comparison catalog remains visible beside the charts on
  wide screens, preserves unavailable rows, and is not duplicated in Methodology. At narrow
  and print widths it follows cumulative performance in the actual DOM and visual order before
  supporting Growth charts, so section navigation and assistive reading order stay aligned.
- Metric-view controls are presentation-only and never change calculations or evidence gates.
  A selected view survives responsive rail moves and reloads, hides its controls in print, and
  prints the selected rows in the user-authored chip order. Clearing every chip restores the
  full catalog and its canonical decision order.
- Direct row handles appear only for a pinned custom view. Reordering from a chip or table row
  updates one shared order. The lifted row is a non-interactive visual copy rather than a second
  data surface; row handles and drag feedback never appear in print.
- Risk comparisons identify modeled capital share and modeled risk share by text and mark
  treatment, not color alone. Positive-value portfolio share stays separate, and exact
  position values remain available in the table beneath the chart.
- Risk matrix cells always contain exact numeric values; color is supplementary. Correlation
  and covariance units, historical window/estimator/observations or proxy fallback evidence,
  exclusions, and display truncation remain adjacent on screen and in print. The full matrix
  is requested only when opened and never changes model membership or calculations.
- Benchmark stress keeps one dominant decline input beside the estimated portfolio response. Quick
  10%, 20%, 30%, and 40% presets support scanning; a bounded numeric input supports exact review.
  The settled response, relative cushion or additional downside, value impact, ending value,
  portfolio beta, non-cash coverage, unchanged capital, observation floor, holding drivers,
  exclusions, ETF-proxy lineage, and linear non-prediction boundary remain adjacent. Narrow screens
  stack the input and result and compress the driver ledger without document-level overflow.
- Secondary position shocks retain their fixed percentage assumption, current-snapshot basis,
  coverage, exclusions, and non-forecast label. The settled benchmark result and fixed-position
  result remain available in print; interactive controls and loading feedback do not.
- Print output preserves hierarchy and includes methodology limitations.
- Partial calendar periods, ongoing drawdowns, benchmark proxy lineage or unavailability,
  and the fixed 4.00% annual risk-free assumption remain visible in screen and print output.
- Comparative rolling-window labels use exact observation counts. Ex-post volatility
  matching, arithmetic daily active return, and geometric monthly active return are named
  separately so visual proximity never implies identical methodology.
- `active_return` is a full-period geometric return edge, never an annualized value. The Growth
  presentation-range control scopes dated chart paths only; full-period statistics and
  precomputed tables remain unchanged and visibly labeled. The UI does not invent a passive
  ending balance, win rate, net-of-fees claim, or unqualified worth-the-effort verdict from
  evidence the contracts do not provide.
- `comparison_available` atomically gates paired values and claims inside the Dashboard
  decision summary, paired chart views, and side-by-side comparison catalog. The Dashboard
  may preserve an explicit unavailable decision state when the gate fails. Relative measures
  are strategy-versus-benchmark outputs; a benchmark reference label never masquerades as a
  benchmark-side alpha, beta, information ratio, active return, or other relative value.
- Benchmark identity and coverage are read-only evidence context until a governed benchmark
  configuration workflow exists; the interface does not imply editable settings.
