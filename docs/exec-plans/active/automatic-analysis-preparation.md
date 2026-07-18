# Automatic analysis preparation after onboarding and updates

Status: Implemented
Started: 2026-07-18

## Outcome

Make one accepted portfolio import or update the only action required to begin provider-backed
analysis. The application automatically prepares the configured broad benchmark, style-factor
evidence, passive-replica evidence, and eligible security history without keeping the setup
dialog open or requiring separate actions on Factors and Passive comparison.

The investor sees one portfolio-level preparation status wherever they navigate. It distinguishes
work that is queued, actively acquiring or calculating, waiting for provider capacity, ready,
ineligible, or blocked by configuration. It projects a conservative cache- and quota-aware
availability estimate and notifies the investor when each decision surface becomes ready.

Factor and passive-replica jobs remain separate snapshot-bound analytical lifecycles. The
portfolio-level preparation projection coordinates their trigger, progress, provider readiness,
and presentation without merging their inputs, formulas, or evidence claims.

## Product principles

- Importing or updating the account is the investor action; preparing derived analysis is the
  application's responsibility.
- Accepted normalized account data becomes usable immediately. Provider work never holds the
  setup dialog open and never makes unrelated dashboard capabilities unavailable.
- Benchmark-relative and passive-comparison evidence receive priority because they lead the
  product's active-versus-passive decision hierarchy.
- Waiting for a quota window is progress, not failure. The same durable child run resumes from
  its checkpoints without another click.
- An estimate is explicitly conservative and may move when upstream `Retry-After` information
  is later than the local ledger predicted.
- A missing or rejected API credential is an action-required capability state, not an import
  failure. The browser never receives or collects the credential.
- New account evidence always outranks derived work. A later accepted revision supersedes active
  work for the prior snapshot instead of forcing the investor to wait for it.

## Scope

- Automatically create style-factor and passive-replica compilations after successful reviewed
  imports and accepted updates.
- Move benchmark and eligible security-history synchronization off the import response path.
- Add a typed portfolio-level preparation projection to the dashboard contract.
- Add backend-only provider-readiness projection with precise missing-configuration impact.
- Project cache/fetch progress, provider cooldowns, and a conservative hourly/daily quota ETA.
- Poll active preparation from the application shell rather than only from the destination page.
- Add a persistent preparation banner, capability-specific navigation actions, and in-app ready
  notifications.
- Recast the existing Factors and Passive primary actions as refresh/refit controls after the
  automatic initial run.
- Allow accepted updates to supersede and remove prior-revision active work safely.
- Preserve the existing normalized caches, request ledger, child checkpoints, leases, atomic
  result attachment, and snapshot fingerprints.

## Non-goals

- Fetching provider data from dashboard or status GET requests
- Combining current-snapshot style scores with historical replica loadings
- Guaranteeing a completion timestamp when a provider is unreachable or returns a later cooldown
- Collecting a provider key in React, returning it through the API, or logging configuration values
- Weakening passive common-history, factor coverage, benchmark freshness, or risk-history gates
- Adding operating-system notifications, email, or mobile push in this local V1
- Changing factor formulas, replica catalog membership, fit constraints, or holdout methodology
- Treating automatic completion as a recommendation, approval, trade, or verified performance claim

## Design

### Automatic trigger and durable children

After a portfolio write succeeds, create-or-get the existing factor and passive-replica child
records for the new immutable input fingerprints. Configuration and known eligibility blockers
are persisted immediately. Configured work is queued through the existing backend task and lease
boundaries. Benchmark and security-history synchronization are queued after the response rather
than awaited by the import endpoint.

The dashboard preparation projection is derived from the current revision's durable child rows,
normalized cache coverage, analytical evidence, provider configuration, and persisted quota
window. This avoids a second lifecycle source of truth while still surviving reload and restart.

### Provider readiness

Expose booleans and sanitized capability impact only:

- market data configured
- style-factor source configured
- benchmark availability
- public market-history availability

Never expose the key, token, URL credentials, environment contents, or raw provider errors. A
remote normalized factor provider can make style analysis available while Tiingo-backed
benchmark, passive comparison, and risk history remain unavailable.

### ETA

Estimate remaining request units conservatively from child symbol checkpoints and cache coverage.
Read the current persisted hourly/daily counts, configured limits, cooldown, and reset boundaries
without reserving capacity. Simulate future windows until the outstanding work fits, then add a
small calculation/persistence buffer. The projection includes an estimated ready time only when
provider capacity is configured and the task is otherwise eligible.

The interface prefers capability-specific availability:

- `Using cached market data · expected in under a minute`
- `31 of 42 securities prepared · about 3 minutes remaining`
- `Waiting for market-data capacity · resumes automatically at 3:00 PM`
- `Expected after 4:00 PM · 68 securities remain`

### Global experience

The application shell owns preparation polling. A persistent status surface summarizes both
analyses, links to their destinations, and remains available after navigation. A transition from
active to ready produces an `aria-live` in-app notification. Completion while the application is
closed is visible as ready state on the next load; OS-level notifications remain out of scope.

Factors and Passive comparison retain their detailed stage rails. Their first-run buttons no
longer imply that nothing starts until clicked. Once a result exists, the controls remain as
explicit refresh/refit actions.

### Revision supersession

An update transaction may replace the current normalized inputs while child work is queued,
running, or paused. The prior dashboard is archived first, the old child rows are removed with
the superseded revision, and a late worker cannot persist because its row, lease, and input
fingerprint no longer match. New child work is created for the accepted revision.

## Milestones

- [x] Add the source-of-truth execution plan and typed preparation contract.
- [x] Add provider capacity snapshots and deterministic ETA projection.
- [x] Automatically queue child work after reviewed imports and accepted updates.
- [x] Move benchmark and security-history synchronization off the import response path.
- [x] Add global shell polling, preparation status, ready notifications, and destination links.
- [x] Update Factors and Passive copy/actions for automatic first-run behavior.
- [x] Replace update blocking with safe prior-revision supersession.
- [x] Add backend, contract, polling, and responsive frontend regression coverage.
- [x] Update product, architecture, design, reliability, security, and current-plan docs.
- [x] Pass focused validation and `make check`.

## Acceptance criteria

- A successful reviewed import or update returns normalized dashboard data without waiting for
  provider acquisition and includes newly queued or blocked child analysis state.
- No Factors or Passive click is required to begin eligible initial analysis.
- Reloading or navigating preserves preparation progress and never starts provider work from a GET.
- A missing market-data key leaves import enabled and identifies benchmark, passive comparison,
  public style evidence, and historical risk limitations without exposing a secret.
- A configured remote factor provider can proceed independently when Tiingo is absent.
- Quota-paused children retain their IDs and checkpoints, show the next automatic retry, and
  contribute that cooldown to the portfolio-level estimate.
- The ETA respects fresh cache coverage, completed child checkpoints, current hourly/daily
  counts, configured reset grace, and an authoritative upstream cooldown.
- The shell shows capability-specific progress and announces newly ready analysis once.
- A second accepted data revision supersedes prior active work and immediately queues work bound
  to the new fingerprints.
- Manual refresh/refit remains available after completion; duplicate active requests still
  resolve to the current active child rather than fanning out provider calls.
- Dashboard and preparation GETs remain cache-only and store no raw inputs, provider bodies, or
  credentials.
- Existing analytical gates and investor-facing evidence labels remain unchanged.

## Decision log

- 2026-07-18: Derive one portfolio preparation projection from the existing durable child jobs
  rather than introducing a competing parent lifecycle state machine.
- 2026-07-18: Keep factor and passive-replica models separate but make their initial trigger and
  status portfolio-level.
- 2026-07-18: Make estimates conservative and capability-specific; a single overall timestamp
  must not hide that passive comparison can be ready before a large factor compilation.
- 2026-07-18: Keep provider configuration backend-only and link to the existing owner-only
  `.env` workflow rather than collecting a credential in the browser.
- 2026-07-18: Supersede old derived work when account data changes. Blocking a correction behind
  automatically initiated provider work would invert the product's data-trust priority.

## Progress log

- 2026-07-18: Added the derived preparation contract, sanitized provider-readiness endpoint,
  read-only quota snapshot, and deterministic reset-window ETA simulation.
- 2026-07-18: Reviewed imports and accepted updates now create factor and passive children and
  queue benchmark and security histories after the response. Configuration blockers are durable
  and restart when backend configuration becomes available.
- 2026-07-18: Added shell-owned polling, the global four-capability status surface, setup warning,
  ready notifications, detailed destination links, and automatic-first-run copy on Factors and
  Passive comparison.
- 2026-07-18: Accepted updates now archive the prior revision, remove its child rows, and queue
  work for the new fingerprints; regression coverage verifies a queued prior worker cannot remain
  attached.
- 2026-07-18: `make check` passed with 256 Python tests, 146 frontend tests, the documentation,
  architecture, API-contract, publication-safety, production-build, and real-browser smoke gates.

## Validation commands

```bash
uv run pytest tests/test_api.py tests/test_factor_automation.py tests/test_provider_quota.py
pnpm --dir apps/web test -- --run
make check
```
