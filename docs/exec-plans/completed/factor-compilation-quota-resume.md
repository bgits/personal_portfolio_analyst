# Resumable factor compilation under provider quotas

Status: Completed
Started: 2026-07-17
Completed: 2026-07-17
Archived: 2026-07-19

## Outcome

Make **Generate factor analysis** a durable, self-resuming workflow when Tiingo capacity is
temporarily unavailable. A quota-limited run must remain the same compilation, retain every
validated holding-price checkpoint, show exact reused/fetched progress and the next retry time,
and continue automatically after the quota window opens. The user must not need to infer that a
new generation click is a cache-first retry.

This plan extends the factor-compilation lifecycle owned by `factor-automation.md` and applies
the pause/checkpoint precedent established for passive replicas in
`tiingo-quota-resilience.md`. It does not change factor formulas, coverage gates, source
priority, snapshot binding, or atomic model attachment.

## Current failure mode

- Tiingo factor-price responses are persisted immediately and reused, but a quota deferral
  terminalizes the factor compilation as `failed`.
- A second generation click creates a new run. It reuses fresh price rows, but neither the
  button nor the run ledger explains that behavior.
- Run progress remains `0 of N` until a complete provider model is returned, even when several
  holdings already have durable cached histories.
- The local default of 50 requests per hour cannot complete a cold 77-holding factor run in one
  quota window, so the current experience predictably produces repeated apparent failures.
- Factor compilation has no `paused` status, retry timestamp, per-holding cache/fetch counts, or
  automatic-resume coordinator.

## Design

### One durable run

Add `paused` as a nonterminal factor-compilation status and persist `next_retry_at`. A quota
deferral releases the worker lease without setting `completed_at`; the same compilation ID
remains active and blocks duplicate automatic or manual replacement work. A due paused run is
conditionally claimed by one API process and resumes from `provider_request`.

### Holding checkpoints

Extend factor progress with reused and fetched holding counts plus a deduplicated completed-
symbol checkpoint. The public-source provider reports a holding only after a validated price
range is available from cache or has been normalized and committed to SQLite. Checkpoint writes
renew the worker lease.

Completed symbols are pinned for the lifetime of that compilation: if ordinary cache freshness
expires while a long cooldown is in effect, a resumed run may reuse the still-covering validated
range rather than spend quota revalidating already completed work. Missing or non-covering data
must still be fetched. Final factor evidence continues to require every existing validation and
coverage gate before atomic attachment.

### Automatic resume

Use the API lifespan coordinator to scan due paused factor compilations alongside due passive-
replica work. Reconstruct only the configured provider named by the run, claim with the existing
lease/CAS boundary, and resume serially. Startup performs one due-work pass before routine
market-data refreshes; dashboard and status reads remain cache-only.

### Clear investor feedback

Treat quota waiting as progress, not failure. The Factors ledger will:

- label the run `Waiting for provider capacity` with a clock rather than an error spinner;
- show `X of N price histories prepared`, with reused and fetched counts;
- state the exact automatic retry time;
- keep Generate/Refresh locked while the same run is queued, running, or paused; and
- slow polling during a long cooldown, then return to the active cadence near the retry time.

Run issues retain a retryable quota code for supportability, but the resolution text says the
run resumes automatically rather than asking the investor to click again.

## Non-goals

- Raising configured Tiingo limits beyond the account entitlement or bypassing an upstream 429
- Persisting raw Tiingo responses, credentials, account values, weights, quantities, or cost basis
- Attaching partial factor profiles before the full typed evidence object validates
- Changing public factor formulas, normalization, source tiers, or rebalance readiness
- Making dashboard GET requests start provider work
- Automatically retrying arbitrary transport, schema, authentication, or analytical failures

## Milestones

- [x] Audit the factor cache, lifecycle, quota coordinator, UI, and passive-replica resume pattern.
- [x] Add typed paused state, checkpoint progress, retry timing, and additive SQLite migration.
- [x] Add factor-run pause, conditional resume, lease renewal, and due-work repository methods.
- [x] Report cache/fetch completion from the public-source adapter and pin completed symbols.
- [x] Start and monitor due factor work from the API lifespan coordinator.
- [x] Render waiting, progress, and automatic-retry feedback in the Factors UI.
- [x] Add repository, orchestration, API, provider-cache, and frontend regression coverage.
- [x] Update architecture, reliability, product-plan, and design documentation.
- [x] Pass focused tests and the complete `make check` harness.

## Acceptance criteria

- A simulated quota limit after one or more holdings leaves the compilation `paused`, preserves
  its ID and completed-symbol checkpoints, and records an exact future retry time.
- A due retry claims and resumes the same compilation automatically; a second process cannot run
  it concurrently.
- A resumed run does not request a checkpointed holding again when its validated cached range
  still covers the run, even if the ordinary cache TTL has elapsed.
- Cache/fetch progress advances as each holding price history becomes durable and survives page
  reload, API restart, and later quota windows.
- The same run can cross multiple 50-request windows and reach `ready` only after the complete
  evidence object passes snapshot, lineage, coverage, and atomic-persistence gates.
- A changed holdings snapshot, missing cache coverage, expired worker lease, authentication
  failure, invalid provider payload, or analytical validation failure retains its existing
  truthful blocked/failed behavior and never attaches stale or partial evidence.
- Manual factor evidence and a new automatic run remain locked while a compilation is paused.
- The UI never presents quota waiting as `Compilation failed`, never asks for a redundant retry
  click, and displays the next automatic retry in local time.
- Polling remains bounded during long cooldowns and returns to the active cadence near resume.
- Existing factor-compilation rows migrate additively and remain readable.
- `make check` passes.

## Decision log

- 2026-07-17: Preserve one compilation across quota windows. The durable run is the user action;
  cache reuse is an implementation detail that should not require another action.
- 2026-07-17: Checkpoint only validated normalized holding-price ranges. Provider request
  reservations and raw responses are not analytical progress.
- 2026-07-17: Pin completed symbols within a run while retaining ordinary TTL behavior for later
  independent refreshes.
- 2026-07-17: Resume only quota-paused work automatically. Other retryable failures stay
  terminal because their safe retry timing and side effects are not governed by the Tiingo
  request ledger.

## Validation commands

```bash
uv run pytest tests/test_provider_quota.py tests/test_factor_automation.py tests/test_factor_tiered_evidence.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/FactorPage.test.tsx
make check
```

## Progress log

- 2026-07-17: Confirmed that the 9:54 AM private run persisted three symbols and 1,647 normalized
  price rows while the compilation ledger still reported `0 of 77`. Traced the mismatch to
  terminal quota handling plus end-of-run-only progress projection.
- 2026-07-17: Selected the existing passive-replica paused/checkpointed lifecycle as the service
  and interaction precedent, while retaining factor-specific snapshot and atomic-attachment
  boundaries.
- 2026-07-17: Added additive paused/retry state, per-holding normalized-price checkpoints,
  cache/fetch provenance, same-run cache pinning, conditional due-work claims, and automatic
  lifespan resume. Quota deferral no longer sets a terminal completion time or asks for another
  generation action.
- 2026-07-17: Updated Factors with a clock-marked waiting state, prepared-history progress,
  reused/fetched counts, exact retry timing, locked replacement controls, and cooldown-aware
  polling. Focused regressions cover TTL-expired checkpoint reuse, same-ID pause/resume, and the
  waiting ledger.
- 2026-07-17: `make check` passed with 226 Python tests, 106 frontend tests, lint, type checks,
  documentation and architecture checks, publication safety, and a production build.
