# Tiingo quota resilience and resumable passive-replica acquisition

Status: Completed
Started: 2026-07-15
Completed: 2026-07-15
Archived: 2026-07-19

## Outcome

Make every Tiingo quota window produce durable forward progress and prevent a passive-replica
build from repeatedly starting over. A replica that reaches an hourly or daily request limit
must pause as the same compilation, retain every successfully acquired proxy, surface its
progress and retry time, and resume automatically after the next permitted request window.

The same backend quota coordinator must govern benchmark, security-history, factor-price, and
passive-replica requests so independent workflows cannot unknowingly spend the same allowance.

## Non-goals

- Hiding provider failures, silently substituting another market-data source, or weakening
  adjusted-close validation
- Persisting raw provider responses, credentials, account values, holdings, or return payloads
  in quota state
- Treating a rate-limited response as analytical evidence or allowing a partial proxy catalog
  to reach the replica solver
- Changing the governed proxy catalog, factor formula, train/holdout split, or portfolio-return
  methodology
- Making dashboard reads initiate provider work

## Current failure mode

- Factor compilation, benchmark refresh, security-history synchronization, and replica
  generation share one Tiingo key but do not share a durable request-window ledger.
- Replica acquisition is cache-first, but a rate limit terminalizes the compilation. A manual
  retry creates a new run and can revisit stale complete symbols before missing symbols.
- Public-source factor prices are fetched directly and are not reused across factor refreshes.
- The UI reports a generic failure and cannot distinguish quota waiting from a terminal input,
  validation, or solver problem.

## Design

### Durable request windows

Store only provider name, hourly and daily window starts, request counts, a sanitized cooldown,
and update time in SQLite. Acquire one request permit atomically before each governed Tiingo API
call. Reset counters at the next Eastern hourly or daily boundary. A provider 429 records a
cooldown even when another process or tool consumed requests outside this application.

### Compilation-local checkpoints

Persist the proxy symbols completed by the current compilation plus reused/fetched counts and
the currently attempted symbol. Cache discovery is request-free. Missing ranges are acquired
before stale-but-complete ranges. Once a symbol is checkpointed for a compilation, its later TTL
expiry cannot make that same compilation fetch it again.

### Pause and automatic resume

Add a nonterminal `paused` compilation status with `next_retry_at`. On quota deferral, release
the worker lease, retain the same compilation ID and progress, and schedule it for the next
request window. A small API-process coordinator resumes due paused work serially; startup checks
due replica work before routine benchmark and security-history synchronization. Status and
dashboard reads remain cache-only.

### Reusable factor prices

Persist validated normalized Tiingo factor-price fields in a bounded SQLite cache. Successful
per-symbol factor acquisition survives a later quota failure, and adjusted closes also populate
the shared normalized market-price cache used by benchmarks and replica candidates. Raw
responses remain discarded.

### User feedback

Show proxy progress, reused/fetched counts, and the scheduled retry time. Keep the build action
locked while paused and poll slowly until the cooldown approaches, then return to normal active
polling.

## Milestones

- [x] Trace the current provider, cache, compilation, persistence, API, and UI lifecycle.
- [x] Add the persistent provider request-window coordinator and normalized factor-price cache.
- [x] Add passive-replica checkpoints, missing-first acquisition, paused state, and automatic
  resume.
- [x] Expose progress and cooldown through the typed API and Factors UI.
- [x] Add quota, checkpoint, resume, cache-reuse, API, and UI regression coverage.
- [x] Update architecture, reliability, product, and active-plan documentation.
- [x] Pass focused tests and the complete `make check` harness.

## Acceptance criteria

- A simulated rate limit after any catalog symbol leaves the compilation nonterminal and retains
  all previously completed symbols.
- Resuming the same compilation never requests a checkpointed symbol again, even after its
  normal cache TTL has elapsed.
- Missing symbols are requested before stale complete symbols.
- Hourly and daily request counts and cooldowns survive repository and API-process restarts.
- A due paused compilation resumes automatically without a second build click and keeps the
  original compilation ID.
- Benchmark, security-history, factor-price, and replica Tiingo calls use the same persisted
  request gate when constructed by the application.
- Repeating a factor compilation over fresh complete factor-price ranges produces no Tiingo
  price requests and makes its adjusted closes available to the normalized market cache.
- The Factors UI announces progress and the retry time without polling the local status endpoint
  multiple times per second for the entire cooldown.
- No dashboard GET starts provider work, no secret or raw response is persisted, and partial
  replica inputs never reach deterministic fitting.
- `make check` passes.

## Decision log

- 2026-07-15: Keep paused work as the same durable compilation rather than representing quota
  waiting as a failed run.
- 2026-07-15: Use an application-side persisted request ledger plus provider 429 cooldowns. The
  ledger coordinates local workflows; the upstream 429 remains authoritative when the key was
  also used outside this application.
- 2026-07-15: Pin each successfully acquired symbol to its compilation so TTL freshness can
  improve later builds without starving the build already in progress.
- 2026-07-15: Prioritize missing coverage before correction-tail refreshes. Analytical fitting
  still waits for all governed candidates.

## Validation commands

```bash
make test
make lint
make check
```

## Progress log

- 2026-07-15: Added a SQLite-backed Tiingo request ledger with Eastern hourly and daily
  windows, shared cooldowns, environment-configurable limits, and request gating across
  benchmark, security-history, factor-price, and passive-replica providers.
- 2026-07-15: Added normalized factor-price persistence, shared adjusted-close seeding,
  missing-first replica acquisition, compilation-local symbol checkpoints, nonterminal quota
  pauses, and serial automatic resume after restart or the next permitted request window.
- 2026-07-15: Added typed progress and retry metadata plus a quota-waiting Factors UI with
  slower cooldown polling. A read-only live-data browser check rendered the Factors page with
  zero console errors or warnings and did not initiate provider work.
- 2026-07-15: Completed regression coverage and documentation. `make check` passed with 178
  Python tests, 83 frontend tests, lint, type checks, documentation and architecture checks,
  and the production build.
