# Passive leverage drag preview

Status: Completed
Started: 2026-07-20
Completed: 2026-07-20

## Outcome

Make the leveraged-passive chart respond continuously while the investor drags the exposure
slider, without turning transient browser feedback into the analytical source of truth or issuing
one expensive HTTP request per pointer event.

The chart will derive a short-lived preview from the latest typed backend result. The existing
debounced request remains authoritative for all displayed metrics, disclosures, failures, and the
settled path. A visible state distinction will tell the investor when the chart is previewing and
when the server result is current.

## Non-goals

- Moving authoritative leveraged-passive analytics from Python to React.
- Updating summary metrics, drawdown, tracking error, financing drag, or volatility from a
  browser preview.
- Persisting preview assumptions or paths in browser storage or SQLite.
- Sending a request on every input event, adding a streaming transport, or optimizing unrelated
  dashboard composition.
- Changing the exposure, margin, source, or analytical formula boundaries.

## Evidence and constraints

- The range input already emits continuously, but its 250 ms debounce resets on every movement;
  the path therefore updates only after the pointer pauses.
- A current local-main scenario response contains 758 points, is approximately 136 KB, and takes
  roughly 0.69 to 0.81 seconds because the endpoint first composes the atomic dashboard. Requesting
  every pointer value would create abort churn and still trail the drag.
- The authoritative response already contains the aligned unlevered source cumulative path and
  formula version. A browser preview can reconstruct source period returns and apply the same
  constant-exposure/margin formula without fetching or storing additional financial data.
- Preview calculation is allowed only for `constant_exposure_margin_v1`, a matching selected
  source, finite positive source wealth, bounded assumptions, and a financed period return above
  -100%. Any failed guard leaves the last verified chart visible while the backend owns the
  explicit failure.
- Only the scenario line changes during preview. Portfolio/source paths and all outcome metrics
  remain the latest authoritative response.
- Preview work is coalesced through `requestAnimationFrame`; the server request remains debounced,
  abortable, and protected against stale responses.

## Milestones

- [x] Add a small typed preview module with formula-version, wealth, bound, and finite-value gates.
- [x] Drive the chart from animation-frame-coalesced preview points during valid exposure changes.
- [x] Distinguish previewing, verifying, and current states without adding a new panel.
- [x] Keep summaries and metrics visibly tied to the last verified result until reconciliation.
- [x] Add formula-parity, invalid-preview, debounce, stale-response, and no-runner regression tests.
- [x] Update product, design, architecture, and reliability sources for the narrow preview boundary.
- [x] Pass focused tests, `make check`, and real-browser drag validation against the copied local
  main database.

## Acceptance criteria

- The chart scenario line changes before the 250 ms request debounce elapses while the slider is
  dragged or changed with the keyboard.
- Multiple exposure events in one frame produce one preview using the most recent value.
- No network request is sent for every pointer event; the existing debounce reconciles the final
  draft through the backend.
- Preview points match `constant_exposure_margin_v1` within floating-point tolerance for exposure
  below, at, and above 100%, including positive financing cost above 100%.
- A formula mismatch, source mismatch, invalid rate/exposure, non-positive source wealth, or
  scenario return at or below -100% never produces a plausible preview.
- The chart and status identify transient preview feedback; summary metrics and methodology remain
  the last verified server result until the matching response arrives.
- Superseded responses cannot replace the latest draft, and missing runners cannot create a
  permanent loading state.
- Keyboard operation, reduced-motion behavior, print output, and the 390-pixel layout remain valid.
- `make check` passes.

## Progress log

- 2026-07-20: Reproduced the current interaction and measured five local-main replica requests at
  0.69–0.81 seconds with approximately 136 KB responses. Confirmed that React range changes are
  continuous but the resettable 250 ms debounce delays the authoritative chart update until pause.
- 2026-07-20: Added a formula-version-gated preview module, animation-frame coalescing, explicit
  preview/check/current status, muted verified metrics during preview, print settlement, and stale
  request invalidation. Added fixed formula vectors plus interaction, debounce, failure, and stale
  response regression tests.
- 2026-07-20: Real-browser drag acceptance against the copied local-main database confirmed the
  scenario path changed before mouse-up, zero POST requests occurred during the drag, exactly one
  request reconciled afterward, and the final preview and server SVG paths matched. The 390-pixel
  viewport had no horizontal overflow or console errors.
- 2026-07-20: `make check` passed with 283 Python tests, 174 web tests, the production build,
  repository checks, and real-browser smoke validation.

## Decision log

- 2026-07-20: Use a chart-only preview derived from the latest typed server response. This gives
  direct manipulation feedback while keeping every decision metric and settled path authoritative.
- 2026-07-20: Coalesce preview work per animation frame and retain the existing server debounce.
  Request-per-event traffic is too expensive for the current atomic dashboard endpoint.
- 2026-07-20: Gate preview behavior on the exact formula version and fail closed. A future formula
  change must explicitly update the preview and parity tests rather than silently diverging.

## Validation commands

```bash
pnpm --dir apps/web test -- --run \
  src/lib/passiveLeveragePreview.test.ts \
  src/components/passive-replica/PassiveLeverageLab.test.tsx
pnpm --dir apps/web lint
make check
```

## Remaining external inputs

None. The preview uses only the latest request-scoped response already present in memory and does
not add a provider, credential, persisted field, or new data-sharing boundary.
