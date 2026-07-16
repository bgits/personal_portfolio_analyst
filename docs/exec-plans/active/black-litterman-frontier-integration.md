# Black-Litterman views inside the efficient frontier

Status: Complete
Started: 2026-07-16

## Outcome

Integrate user-authored return views directly into Rebalance Lab's efficient-frontier workspace.
Maximum Sharpe becomes the entry point for editing absolute annual return views and confidence
for every historically modeled asset. After a short debounce, analytics returns a complete
Black-Litterman posterior frontier and portfolio presets. The chart focuses on the view-adjusted
frontier by default and offers the original historical frontier as an opt-in comparison so the
investor can inspect how assumptions move the risk-return opportunity set without compressing
the active curve.

This plan supersedes the standalone Return views mode delivered under
[`black-litterman-rebalance.md`](black-litterman-rebalance.md). The analytics and privacy
contract from that plan remains; the navigation, interaction, and result projection change.

## Non-goals

- Keeping Return views as a separate top-level Rebalance mode
- Calculating posterior returns, covariance, or frontier points in React
- Updating on every individual key event without debounce or stale-request protection
- Persisting views, confidence, posterior frontiers, or selected portfolios
- Supporting relative or basket views, market-cap priors, shorting, leverage, tax lots, costs,
  liquidity, execution, or target-volatility optimization in this revision
- Relabeling the historical frontier as expected return or the adjusted frontier as product
  research or a recommendation

## Evidence and constraints

- The historical frontier remains the evidence baseline and is available only after
  `historical_shrinkage_v1` passes.
- Maximum Sharpe is the return-sensitive preset and therefore owns the return-view editor.
  Minimum variance and risk parity remain covariance-led, though an active posterior covariance
  can move them after views are applied.
- Black-Litterman posterior covariance depends on the viewed assets and confidence, while the
  submitted return values drive posterior returns. A complete adjusted frontier must therefore
  be recomputed in analytics.
- The main local portfolio can contain dozens of modeled assets, so the editor requires search,
  an internal scroll boundary, blank-by-default inputs, and confidence disabled on blank rows.
- Valid changes debounce before one local POST. Requests are abortable in the browser and guarded
  by a monotonically increasing request identity so stale responses cannot replace newer views.
- Clearing every view restores the historical frontier immediately without an API request.
- Interactive recalculation may use fewer sampled frontier and feasible points than the static
  historical map if required for responsive local latency, but every returned point must remain
  fully solved, long-only, capped, and backend-computed.

## Visual thesis

One chart, one dominant model: the view-adjusted frontier owns the canvas in green. A compact
checkbox can add the historical frontier as a graphite-dashed comparison layer. Maximum Sharpe
opens a compact assumption inspector beside the chart, preserving the frontier as the dominant
visual and using dividers, search, and a scrolling ledger instead of a second dashboard surface.

## Content plan

1. Existing Rebalance heading and two modes: Risk targets and Factor guardrails
2. Historical scenario rail with Maximum Sharpe labeled as the return-view entry point
3. Exact selected-portfolio metrics whose return language changes with the active model
4. Frontier chart with the view-adjusted model and an optional historical comparison
5. Maximum-Sharpe assumption inspector with search, annual return, confidence, posterior status,
   and clear action
6. Existing allocation drill-down driven by the active frontier
7. Adjacent historical or user-assumption boundary disclosure

## Interaction thesis

- Selecting Maximum Sharpe replaces the static evidence rail with the return-view inspector using
  a short width-and-opacity transition while leaving the chart anchored.
- Valid edits mark the model as updating, retain the last complete curve until the replacement is
  ready, and animate the adjusted frontier and linked metrics into their new positions.
- Clearing views removes the adjusted overlay immediately. Switching to another preset keeps
  active views and shows a compact route back to Maximum Sharpe for editing.
- Historical comparison is off when an adjusted frontier first appears. Enabling it adds the
  dashed curve and expands the axes to include both models; disabling it restores the focused
  posterior scale.

## Interface contract

The standalone `Return views` radio is removed. Selecting Maximum Sharpe exposes:

- search across every modeled symbol and holding name;
- blank-by-default annual expected-return percentages;
- per-view confidence choices;
- the latest posterior return for each viewed asset after a successful update;
- a status row that distinguishes historical baseline, updating, active views, invalid input,
  and unavailable posterior;
- a clear action that restores the historical frontier without a request.

Inputs update after a 450 ms pause. The adjusted response contains a complete
`EfficientFrontierAnalysis` using Black-Litterman posterior returns and covariance. The chart:

- shows only the view-adjusted frontier by default and derives its axes from that active model;
- offers a `Show historical frontier` checkbox that adds the dashed graphite reference and its
  values to the chart domain;
- draws the view-adjusted frontier in green with its own feasible cloud and presets;
- changes the vertical-axis, tooltip, summary, and Sharpe labels from historical/ex-post language
  to posterior/expected language while views are active;
- recomputes the current point and all selected target metrics against the active posterior;
- keeps the historical window, covariance lineage, neutral prior, Idzorek confidence, cap, view
  count, and non-recommendation boundary visible.

The allocation drill-down continues to consume only typed backend weights. When active views are
retained and the investor selects another preset, the chart and ledger stay adjusted; the side
rail states how many views are active and offers a direct Maximum-Sharpe edit action.

## Milestones

- [x] Re-audit the standalone Return views implementation and efficient-frontier seams.
- [x] Record the integrated visual, interaction, analytics, latency, and privacy contract.
- [x] Extend Black-Litterman analytics and API output with a complete posterior frontier.
- [x] Add dynamic return semantics and a historical-reference overlay to the chart.
- [x] Make historical comparison opt-in so it cannot compress the active posterior frontier by
  default.
- [x] Build the debounced searchable Maximum-Sharpe view inspector with stale-request protection.
- [x] Remove the standalone Return views mode and obsolete full-page component.
- [x] Update analytics, API, frontend, product, design, reliability, security, quality, and plan
  coverage.
- [x] Run focused tests, `make check`, and local-main database browser validation at desktop and
  mobile widths.

## Acceptance criteria

- Selecting Maximum Sharpe exposes every modeled asset through a searchable, keyboard-accessible
  editor; other presets do not duplicate the editor.
- One valid view automatically issues one debounced request and returns a view-adjusted frontier
  without a Build button.
- Rapid edits cannot allow an older response to replace a newer request.
- Clearing all views restores the original frontier immediately and issues no empty-view request.
- The adjusted frontier uses posterior return and covariance for current, minimum-variance,
  maximum-Sharpe, risk-parity, sampled frontier, and feasible portfolio metrics.
- The chart defaults to the adjusted frontier's own scale. When historical comparison is enabled,
  it distinguishes the two curves through line style, label, and color rather than color alone.
- Active return labels say posterior or expected return; historical baseline labels remain
  historical and ex-post.
- All adjusted weights remain finite, fully invested, long-only, and within the governed cap.
- Failed or invalid posterior/frontier solves preserve no plausible new target.
- Views and adjusted results remain ephemeral and provider-free.
- The integrated layout has no document overflow at 390 px, retains a bounded internal asset
  scroll, respects reduced motion, prints the selected complete state, and has no console errors.
- `make check` passes.

## Decision log

- 2026-07-16: Remove Return views as a peer mode. Expected-return assumptions belong to the
  return-sensitive Maximum-Sharpe workflow.
- 2026-07-16: Overlay the historical frontier instead of replacing it so the effect of the
  investor's assumptions is visually inspectable.
- 2026-07-16: Keep that comparison available but off by default. A materially wider historical
  return range can flatten the posterior frontier and make the active opportunity set harder to
  read.
- 2026-07-16: Recompute posterior covariance and the complete frontier in Python; React owns only
  drafts, debounce, request lifecycle, selection, and rendering.
- 2026-07-16: Retain active views when switching presets. A posterior covariance affects the
  opportunity set, so the adjusted frontier remains the coherent comparison surface.
- 2026-07-16: Use a searchable internal inspector for large portfolios rather than rendering a
  full-page asset ledger.
- 2026-07-16: Keep large-universe CSV and Codex assistance as a service-boundary follow-on under
  [`codex-return-view-handoff.md`](codex-return-view-handoff.md); it prepares drafts without
  changing the posterior calculation or investor-approval boundary.

## Progress log

- 2026-07-16: Audited the current response shapes, historical chart, selection state, standalone
  view editor, API seam, tests, and responsive styles; selected the Maximum-Sharpe inspector and
  dual-frontier overlay design.
- 2026-07-16: Extended the Black-Litterman response with a typed complete posterior frontier,
  current/minimum-variance/maximum-Sharpe/risk-parity presets, and deterministic feasible mixes.
  Integrated a searchable blank-by-default view inspector into Maximum Sharpe, added 450 ms
  debouncing, immediate request invalidation, browser abort signals, last-complete-state
  retention, historical/predictive language switching, and the dashed historical overlay.
- 2026-07-16: Removed the standalone Return views radio and component, retained active views
  across preset selection, routed non-Maximum-Sharpe presets back to the editor, and updated the
  product, design, reliability, security, architecture, methodology, quality, and active-plan
  documentation.
- 2026-07-16: The local `joint` portfolio produced 75 posterior allocation rows from 725 shared
  returns, a 15-point adjusted frontier, 100 deterministic feasible mixes, and all four named
  presets. Browser checks exercised search, a live SEZL view, the updating and settled states,
  the historical overlay, risk-parity retention, desktop rendering, 390 px paired-row rendering,
  zero horizontal overflow, a 200 POST response, and zero console warnings or errors.
- 2026-07-16: Changed the historical curve to an unchecked chart-key control. Hidden historical
  points no longer enter the volatility or return domains; checking the control adds both the
  dashed curve and its comparison scale.
- 2026-07-16: Live `joint`-portfolio validation showed a focused 3.3%-10.3% posterior-return axis
  with comparison off. Enabling the checkbox added the dashed curve and expanded the axis to
  roughly -17%-189.4%; disabling it restored the focused scale. The console had no warnings or
  errors.
- 2026-07-16: `make check` passed with 198 Python tests and 93 frontend tests, plus Ruff,
  formatting, TypeScript, ESLint, documentation, architecture, and the production build.

## Validation commands

```bash
uv run pytest tests/test_black_litterman.py tests/test_analysis.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx
make check
make dev
```

## Remaining external inputs

- Cross-browser and assistive-technology review before production accessibility claims
- A governed market-cap equilibrium universe before offering a market-implied prior
- Product review before adding target-volatility or relative-view objectives
