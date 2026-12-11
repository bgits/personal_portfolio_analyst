# Demo analysis window

Status: Completed
Started: 2026-12-10
Completed: 2026-12-10

## Outcome

Let an investor change the date span a hypothetical demo portfolio is simulated over, from the
calendar control that replaces the fixed period chip, so they can explore how much history the
analysis covers. Fund history for the chosen span is fetched once and cached; the demo, benchmark,
risk, frontier, and candidate assets then follow the new span.

## Non-goals

- Changing the window of an account portfolio; its imported history is its evidence.
- Splicing fetched closes onto the bundled return-rebuilt indices.
- Fetching during dashboard reads.
- Guaranteeing a passive replica or factor evidence outside the bundled factor span.

## Evidence and constraints

- Tiingo returns BDMIX from 2013-01-02, AQMIX from 2010-01-05, and BPLSX and SPY from 2000-01-03.
  Mutual-fund calendars include an extra 2022-06-20 record and lag SPY by one day at the end, so
  strict calendar equality fails; the loader keeps only shared dates and discloses what it dropped.
- `snapshot_date` gates the risk model, frontier, Black-Litterman, benchmark stress, and factor
  analysis, so the record's snapshot date follows the effective window end.
- Bundled demos must stay reproducible; the default window keeps the strict bundled loader and
  cache namespace, and a custom window uses `tiingo_demo_window`.

## Milestones

- [x] `demo_history_windows` table (migration 6) with requested and effective dates.
- [x] `HistoricalDemoWindow`, the window resolver, the aligned loader, and the window sync.
- [x] `PUT`/`DELETE /api/portfolios/{id}/history-window`, `history_window` on `DashboardData`,
  candidate refetch and replica refresh after a change, labels that name the window.
- [x] `HistoryWindowControl` replacing the period chip on the Performance and Overview headings.
- [x] Spec, README, reliability notes, tests, contract fingerprint.

## Acceptance criteria

- No stored window gives the same dashboard as before.
- Applying a span fetches every fund and SPY once, trims to shared dates, and persists only after
  the evidence loads; a span with fewer than 30 shared days keeps the previous window with a reason.
- The snapshot date, candidate window, benchmark detail, and illustrative-data issue follow the
  effective window.
- Reset restores the bundled span and the original dashboard numbers.
- `make check` passes.

## Progress log

- 2026-12-10: Probed Tiingo coverage, built storage, loader, routes, control, and docs in one pass.
- 2026-12-10: Verified on the custom 75% SPY demo against live Tiingo data (scratch database
  migrated to schema version 6): a 2018-01-01 start applied from the browser control was trimmed
  to 2018-01-02 with 2141 shared days; a 2010-01-01 request was trimmed to BDMIX's first date,
  2013-01-02, through 2026-12-09 with the snapshot date following; a one-year span kept the
  performance report while risk fell back to the proxy model and the frontier reported missing
  historical returns; reset reproduced the baseline tear sheet, risk, and frontier points exactly.

## Decision log

- 2026-12-10: Trim to the shared trading calendar instead of requiring equality, and disclose the
  requested versus effective dates and dropped records, because fund and ETF calendars differ.
- 2026-12-10: Move the record's snapshot date with the window rather than threading a separate
  as-of date through every analytics call.
- 2026-12-10: Use a separate cache namespace for custom spans so bundled demos stay byte-identical.

## Validation commands

```bash
uv run pytest tests/test_history_window_api.py tests/test_historical_demo.py tests/test_api.py
pnpm --dir apps/web test -- --run src/components/HistoryWindowControl.test.tsx
make check
```

## Remaining external inputs

A Tiingo key; without one the control explains that other spans cannot be analyzed.
