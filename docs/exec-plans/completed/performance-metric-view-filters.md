# Searchable performance-metric views

Status: Completed
Started: 2026-07-14
Extended: 2026-07-16
Completed: 2026-07-16
Archived: 2026-07-19

## Outcome

Let a user quickly find metrics in the complete Strategy Tear Sheet catalog, pin the metrics
they care about as removable and reorderable chips, and reduce the table to that custom view.
The chip order becomes the selected table order; clearing every pin restores the complete
governed catalog in its decision-first order.

## Non-goals

- Changing metric definitions, calculations, evidence status, benchmark gates, or the default
  complete-catalog order
- Hiding unavailable metrics from search results or allowing a filter to manufacture evidence
- Saving named or server-synchronized views, or syncing filters to the API
- Adding the detailed-catalog filter to Dashboard's seven-statistic decision summary
- Replacing the complete default catalog with a permanently reduced preset

## Evidence and constraints

- The complete catalog contains enough diagnostics that direct scanning is inefficient for a
  user who repeatedly compares a small subset.
- Search is a discovery control; pinned chips, not transient query text, define the custom table
  view. This prevents an unfinished query from silently changing the report.
- Matching may use labels, keys, groups, and definitions. The complete default view retains the
  stable governed order; a pinned custom view uses explicit chip order while retaining all
  original values, availability, and benchmark semantics.
- Selection state must survive the rail's responsive and print-media reparenting and reload
  through the portfolio-scoped browser-local workspace profile.
- The control must expose combobox, listbox, option, live-result, removal, and clear-all
  semantics without creating a false scroll focus stop.

## Milestones

- [x] Define the filter-builder interaction and presentation-only evidence boundary.
- [x] Add typo-tolerant metric discovery across names, keys, groups, and definitions.
- [x] Add keyboard and pointer pinning, removable chips, result counts, and clear all.
- [x] Preserve filtered values and comparison/unavailable rendering.
- [x] Lift selected state above the responsive metric-rail placement.
- [x] Add focused component and responsive-reparenting regressions.
- [x] Validate desktop, mobile, empty-result, keyboard, reduced-motion, and print behavior in a
  deterministic synthetic browser session.
- [x] Run the complete repository harness.
- [x] Add visible reorder handles with pointer, touch, and keyboard interaction.
- [x] Make pinned chip order the exact selected table-row order across core and supporting
  metrics.
- [x] Preserve custom order across responsive and print-media rail moves.
- [x] Add reorder regressions and repeat browser and complete-harness validation.
- [x] Add direct drag handles to selected table rows without removing chip reordering.
- [x] Show a lifted source row and explicit before/after insertion rule while dragging.
- [x] Give row handles the same Arrow/Home/End keyboard movement and live announcements.
- [x] Hide row controls in print while preserving the user-authored row order.
- [x] Add row-drag regressions and repeat browser and complete-harness validation.
- [x] Attach a faithful lifted-row preview to the pointer throughout a drag.
- [x] Animate displaced rows into their prospective positions without changing ordering
  semantics.
- [x] Inset the table-row grip so its focus and hit area remain inside the table boundary.
- [x] Browser-validate the live pointer-following frame, displacement animation, narrow layout,
  reduced motion, print behavior, and final drop order.
- [x] Keep drag tracking alive when the source row is physically reordered and pointer capture
  transfers or is lost.
- [x] Settle the floating row on global pointer release, cancellation, Escape, window blur, or
  document visibility loss.
- [x] Reproduce release outside the moved source handle in a private validation view and rerun the
  complete harness.
- [x] Capture a CPU and frame-timing profile while repeatedly reordering one metric in a
  private validation report.
- [x] Isolate custom metric-view state so row movement cannot rerender the chart-heavy report.
- [x] Add a regression that metric selection and ordering do not rerender the Recharts tree.
- [x] Repeat the identical profile, release-state inspection, and complete harness.

## Acceptance criteria

- Typing a partial or modestly misspelled metric concept produces a short ranked result list.
- Enter pins the active result; pointer selection pins the selected result; Escape closes the
  result surface.
- One or more pins reduce the table to exactly those metrics. Pins initially follow selection
  order and may be reordered without changing values, evidence status, or benchmark semantics.
- Every chip exposes a visible drag handle. Pointer or touch dragging reorders chips, and
  Arrow keys plus Home and End provide equivalent movement from the focused handle.
- Every row in a pinned custom view exposes its own drag handle. Dragging the row provides a
  lifted card that follows the pointer, a stable source placeholder, a visible insertion rule
  before or after the destination row, and short displacement transitions as neighboring rows
  make space.
- Reordering from the table updates chip order immediately, so the two control surfaces remain
  one shared custom view rather than independent arrangements.
- Metric customization does not rerender the Strategy Tear Sheet chart tree. Responsive rail
  movement retains the custom view through a lightweight selection store.
- Selected table rows follow chip order exactly, including when core and supporting metrics are
  mixed. The unfiltered table retains its governed decision-first order and group labels.
- Every pin is individually removable. `Clear all` removes every pin and restores all metrics.
- Search excludes already pinned metrics and explains both no-match and already-pinned states.
- Pinned state survives the wide-to-narrow and screen-to-print rail move while the report stays
  mounted. Search controls do not print; the selected table view does.
- The control fits the existing desktop rail and 390 px card layout without document overflow.
- Focus treatment, accessible names, live counts, combobox/listbox relationships, and reduced-
  motion behavior are present.
- Focused frontend tests and `make check` pass.

## Decision log

- 2026-07-14: Use search for discovery and chips for durable view membership. Do not make query
  text itself the table filter.
- 2026-07-14: Use a small local fuzzy matcher because the catalog is bounded and adding a
  runtime search dependency is unnecessary.
- 2026-07-14: Preserve canonical metric order in the table even when chips reflect selection
  order.
- 2026-07-14: Keep the view session-local and presentation-only; named or persisted views need a
  separate product contract.
- 2026-07-16: Supersede the session-local portion of that decision under
  `route-navigation-and-persistence.md`. Metric keys and user-authored order persist locally per
  portfolio; the view remains presentation-only, unnamed, unsynchronized, and outside the API.
- 2026-07-15: Supersede the custom-view portion of the canonical-order decision: the unfiltered
  catalog remains governed, while a pinned view is an explicit user-authored order. Keep the
  same metric values and evidence boundaries.
- 2026-07-15: Use Pointer Events rather than a desktop-only drag API, and pair the grip with
  direct keyboard movement and a polite live announcement.
- 2026-07-15: Keep chip handles, and add row handles as the more direct ordering surface. Limit
  row handles to pinned custom views so the complete default catalog remains governed.
- 2026-07-15: Treat lift and insertion feedback as functional state, not decoration; reduced
  motion may remove movement but must retain the source and destination indicators.
- 2026-07-15: Render the lifted row in a pointer-events-free portal so it can track the pointer
  independently of table layout. Use FLIP-style Web Animations for displaced rows and keep the
  existing Pointer Events, shared ordering, keyboard, and evidence contracts.
- 2026-07-15: Do not make drag completion depend on the source handle remaining the pointer-
  capture owner after React reorders its table row. Track the active pointer at the window
  boundary and provide blur, visibility, Escape, and zero-button movement fallbacks.
- 2026-07-15: Keep metric customization state inside a dedicated rail component rather than
  the chart-heavy Strategy Tear Sheet. Preserve responsive reparenting through a ref-backed
  selection store, and ignore repeated drop-target state that does not change the insertion
  boundary.

## Progress log

- 2026-07-14: Implemented the filter builder, responsive state ownership, screen/print styling,
  and focused regressions.
- 2026-07-14: Browser-validated typo and concept matching, pointer and keyboard pinning,
  empty-result messaging, individual removal, clear all, wide-to-narrow state continuity,
  390 px layout, reduced motion, and print-media continuity. Desktop and mobile had no document
  overflow, and the console had no errors or warnings.
- 2026-07-14: `make check` passed with 68 Python and 32 frontend tests plus lint, type,
  documentation, architecture, and production-build checks.
- 2026-07-15: Started the reorderable-chip extension after user review of the selected metric
  view.
- 2026-07-15: Added visible 24 px grips, Pointer Events for mouse and touch, Arrow/Home/End
  keyboard movement, focus retention, and polite position announcements. The custom table now
  follows chip order exactly across core and supporting metrics.
- 2026-07-15: Browser-validated pointer dragging, keyboard movement, reordered table continuity,
  390 px wrapping, responsive rail movement, reduced motion, and print-media order. Desktop and
  mobile had no document overflow, and the console had no errors or warnings.
- 2026-07-15: `make check` passed with 68 Python and 33 frontend tests plus lint, type,
  documentation, architecture, and production-build checks.
- 2026-07-16: Connected selected metric keys and user-authored order to the versioned,
  portfolio-scoped workspace profile. Malformed and obsolete keys are ignored, while transient
  search text remains session-only.
- 2026-07-15: Reopened drag performance after private validation reported janky row movement.
  A Chrome DevTools Protocol CPU profile of eight Alpha moves showed 18,531 ms of script work,
  a 50 ms p95 frame interval, and 250 of 729 frames over 16.7 ms. Recharts object/path work,
  React property diffing, and chart tick formatting dominated; layout consumed only 10.8 ms.
- 2026-07-15: Moved the custom-view state boundary into the metric rail, retaining responsive
  continuity through a ref-backed selection store, and stopped repeated identical drop-target
  updates. The identical profile fell to 192 ms of script work and a 9.2 ms p95 frame interval;
  only 1 of 255 frames exceeded 16.7 ms, and Recharts disappeared from the hot path.
- 2026-07-15: Live release-state inspection confirmed matching row and chip order with no
  overlay, dragging source, or insertion marker left behind, and the console had no errors or
  warnings. `make check` passed with 68 Python and 34 frontend tests plus lint, type,
  documentation, architecture, and production-build checks.
- 2026-07-15: Reopened the drag lifecycle after private validation showed a moved metric could remain
  as a floating overlay when mouse release occurred after the source row moved.
- 2026-07-15: Moved active row tracking and completion to window-level Pointer Events keyed to
  the initiating pointer. Pointer release and cancellation now settle the drag even after the
  source row moves, with zero-button movement, Escape, blur, and visibility-loss fallbacks.
- 2026-07-15: In private validation, moved a metric and released outside the table. Row and
  chip order stayed aligned, and the overlay, source placeholder, and insertion marker all
  cleared. Escape cancellation also cleared every drag state, with no console diagnostics.
- 2026-07-15: Reopened the row-drag interaction after private validation showed that the
  source-state-only treatment appeared to teleport between positions and that the left grip
  could be clipped by the table boundary.
- 2026-07-15: Added a viewport-clamped portal card that follows the pointer through animation-
  frame transforms, a stable source placeholder, and 180 ms FLIP displacement animations.
  Native text selection is suppressed during the drag, and the grip sits 5 px inside the row.
- 2026-07-15: Browser-validated held drag frames at desktop and 390 px with the pointer inside
  the overlay, visible insertion feedback, active 180 ms row animations, identical chip and
  row order after release, no selected text, and no mobile overflow. Reduced motion retained
  the overlay, placeholder, and insertion state with no running movement; print hid controls
  and reset the handle gutter while preserving order. The console had no errors or warnings.
- 2026-07-15: `make check` passed with 68 Python and 33 frontend tests plus lint, type,
  documentation, architecture, and production-build checks.
- 2026-07-15: Started the direct table-row drag extension after user review. Implementation and
  validation followed in the same change.
- 2026-07-15: Added direct 28 by 32 px row grips with a dedicated label gutter, shared chip/table
  ordering, pointer and touch capture, Arrow/Home/End keyboard movement, source-row lift, and
  before/after insertion feedback. Print removes the controls and gutter but keeps the order.
- 2026-07-15: Browser-validated the in-progress drag frame, pointer drop, keyboard row movement,
  focus retention, live announcements, 390 px layout, reduced motion, and print continuity.
  Desktop and mobile had no document overflow, and the console had no errors or warnings.
- 2026-07-15: `make check` passed with 68 Python and 33 frontend tests plus lint, type,
  documentation, architecture, and production-build checks.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
make dev
```

Browser validation uses deterministic synthetic comparison data and covers the Strategy Tear
Sheet at desktop and 390 px widths plus chip and row dragging, the in-progress lift/drop frame,
keyboard movement, empty results, reduced motion, and print-media inspection.

## Remaining external inputs

- User feedback on whether named or cross-browser synchronized custom views are valuable after
  the browser-local interaction is used with a real account
