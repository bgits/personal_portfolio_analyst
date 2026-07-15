# Searchable performance-metric views

Status: Completed 2026-07-14
Started: 2026-07-14

## Outcome

Let a user quickly find metrics in the complete Strategy Tear Sheet catalog, pin the metrics
they care about as removable chips, and reduce the table to that custom view. Clearing every
pin restores the complete governed catalog in its decision-first order.

## Non-goals

- Changing metric definitions, calculations, evidence status, benchmark gates, or ordering
- Hiding unavailable metrics from search results or allowing a filter to manufacture evidence
- Saving named views, syncing filters to the API, or persisting the view across app sessions
- Adding the detailed-catalog filter to Dashboard's seven-statistic decision summary
- Replacing the complete default catalog with a permanently reduced preset

## Evidence and constraints

- The complete catalog contains enough diagnostics that direct scanning is inefficient for a
  user who repeatedly compares a small subset.
- Search is a discovery control; pinned chips, not transient query text, define the custom table
  view. This prevents an unfinished query from silently changing the report.
- Matching may use labels, keys, groups, and definitions, but displayed rows retain the stable
  governed order and all original availability and benchmark semantics.
- Selection state must survive the rail's responsive and print-media reparenting within the
  mounted Strategy Tear Sheet.
- The control must expose combobox, listbox, option, live-result, removal, and clear-all
  semantics without creating a false scroll focus stop.

## Milestones

- [x] Define the filter-builder interaction and presentation-only evidence boundary.
- [x] Add typo-tolerant metric discovery across names, keys, groups, and definitions.
- [x] Add keyboard and pointer pinning, removable chips, result counts, and clear all.
- [x] Keep filtered rows in governed order and preserve comparison/unavailable rendering.
- [x] Lift selected state above the responsive metric-rail placement.
- [x] Add focused component and responsive-reparenting regressions.
- [x] Validate desktop, mobile, empty-result, keyboard, reduced-motion, and print behavior in a
  deterministic synthetic browser session.
- [x] Run the complete repository harness.

## Acceptance criteria

- Typing a partial or modestly misspelled metric concept produces a short ranked result list.
- Enter pins the active result; pointer selection pins the selected result; Escape closes the
  result surface.
- One or more pins reduce the table to exactly those metrics without changing their governed
  order, values, evidence status, or benchmark semantics.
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

## Progress log

- 2026-07-14: Implemented the filter builder, responsive state ownership, screen/print styling,
  and focused regressions.
- 2026-07-14: Browser-validated typo and concept matching, pointer and keyboard pinning,
  empty-result messaging, individual removal, clear all, wide-to-narrow state continuity,
  390 px layout, reduced motion, and print-media continuity. Desktop and mobile had no document
  overflow, and the console had no errors or warnings.
- 2026-07-14: `make check` passed with 68 Python and 32 frontend tests plus lint, type,
  documentation, architecture, and production-build checks.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
make dev
```

Browser validation uses deterministic synthetic comparison data and covers the Strategy Tear
Sheet at desktop and 390 px widths plus keyboard, empty-result, reduced-motion, and print-media
inspection.

## Remaining external inputs

- User feedback on whether named or persistent custom views are valuable after the session-
  local interaction is used with a real account
