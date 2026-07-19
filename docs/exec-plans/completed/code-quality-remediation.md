# Code-quality, correctness, and upgradeability remediation

Status: Completed
Started: 2026-07-17
Completed: 2026-07-17
Archived: 2026-07-17

## Outcome

Correct the repository-wide quality findings discovered in the July 2026 SOLID, Domain-Driven
Design, analytics, persistence, frontend, and harness review. The finished system must reject
non-finite or structurally invalid financial evidence, preserve one coherent portfolio revision
per read and write, fence expired background workers, keep temporary private artifacts within
their promised lifetime, and make the code easier for people and agents to navigate and change.

The implementation will retain the existing local-first product and dependency direction while
introducing explicit bounded-context contracts, application services, feature-owned persistence
ports, versioned storage migrations, narrower analytical pipelines, frontend workflow
controllers, and stronger mechanical enforcement.

## Non-goals

- Microservices, event sourcing, a generic entity hierarchy, or a repository abstraction for
  every SQLite table
- Changing the product's analytical methodologies, evidence labels, solver constraints, or
  active-versus-passive product hierarchy except to correct validated defects
- Replacing deterministic functional analytics with class-heavy domain ceremony
- A flag-day rewrite of API endpoints, stored data, or frontend routes
- Persisting raw brokerage inputs, provider payloads, credentials, filenames, or private paths
- Claiming that line count alone is a defect; modules are split only where responsibilities or
  change reasons are mixed

## Evidence and constraints

- `PortfolioRepository` owns 69 methods and every persistence context in one class.
- `main.py` owns dependency construction, lifecycle workers, HTTP routes, import/update use
  cases, dashboard composition, and response schemas.
- `build_dashboard`, `optimize_factor_transition`, and multiple provider/workflow functions are
  multi-hundred-line transaction scripts.
- Python and TypeScript maintain separate hand-written versions of the complete dashboard
  contract.
- The global stylesheet exceeds eleven thousand lines and includes verified unused selector
  families.
- The review reproduced accepted non-finite inputs, a missed valid historical-risk core, and
  expired workers renewing or advancing leases.
- Dashboard reads use independent SQLite snapshots; reviewed import creation and decision
  persistence are separate transactions.
- Temporary return-view handoff cleanup is access-triggered rather than time-guaranteed and can
  retain malformed or partially created directories.
- The current test suite is broad and green, but app construction can touch the configured local
  database and the architecture/docs checks enforce less than their source documents promise.

All changes must preserve the repository's privacy rules, analytical availability gates,
synthetic-fixture policy, and `types -> ingest -> analysis -> service -> UI` dependency direction.

## Design and implementation strategy

### 1. Correctness boundaries

- Reject `NaN`, positive infinity, and negative infinity at ingestion and typed boundaries.
- Add validated portfolio-snapshot and adjusted-close-series constructors that own symbol/date
  uniqueness, positivity, ordering, and positive-total-value invariants.
- Select the historical risk core from the best valid pair before deterministic expansion.
- Require a live lease, matching worker token, and expected state in every durable-job mutation.
- Read all snapshot-bound dashboard inputs in one SQLite read transaction.
- Persist reviewed portfolio inputs and reusable cash-flow decisions in one write transaction.
- Make return-view handoff creation atomic and cleanup startup/periodic/fail-closed.
- Never persist an uploaded filename as portfolio lineage.

### 2. Application and persistence seams

- Add an application dependency container and `create_app` factory. Production keeps a module-
  level `app`, while tests construct isolated applications with temporary stores and clocks.
- Move portfolio import/update/dashboard coordination into small application services.
- Introduce a shared SQLite connection/unit-of-work boundary and feature-owned persistence
  protocols. Preserve `PortfolioRepository` as a compatibility facade while callers migrate.
- Replace ad hoc startup schema mutation with numbered, transactional migrations and prior-
  version upgrade fixtures.
- Wrap persisted JSON in explicit versioned envelopes and upcast through named adapters.

### 3. Domain and analytical decomposition

- Split the shared Python type warehouse into context-owned modules while retaining compatibility
  re-exports.
- Distinguish raw ingestion DTOs, validated domain values, persistence payloads, and HTTP read
  models.
- Model ready/unavailable/failed states and solver success/failure so invalid combinations are
  harder to construct.
- Extract risk, frontier, factor-evidence, constraint-building, metric-catalog, and dashboard-
  projection functions from their current transaction scripts.
- Preserve raw brokerage security labels separately from canonical instrument kinds.
- Separate current holding factor profiles from governed completion destinations.

### 4. Frontend bounded contexts

- Generate or mechanically verify TypeScript transport types from FastAPI OpenAPI and validate
  high-risk response invariants at the HTTP boundary.
- Introduce feature folders and narrow view models for risk, performance, factors, passive
  comparison, rebalance, and imports.
- Extract reusable workflow controllers for durable-job polling and evidence-import state.
- Remove verified dead CSS, then split tokens, base primitives, feature styles, responsive rules,
  and print rules with explicit cascade ordering.
- Preserve keyboard, reduced-motion, narrow-width, print, and analytical-disclosure behavior.

### 5. Mechanical enforcement

- Enforce the full documented dependency graph, including frontend feature boundaries.
- Add Python static type checking, strict warning policy, OpenAPI compatibility tests, migration
  tests, property/invariant tests, and a small real-browser smoke suite.
- Organize tests by bounded context and test level, using typed builders and injected clocks.
- Archive completed/superseded execution plans and validate every remaining active plan.

## Milestones

- [x] M1: Add adversarial financial-input tests and reject all non-finite values.
- [x] M2: Correct historical-risk core selection and add permutation-invariance regressions.
- [x] M3: Centralize live-lease fencing for factor and passive-replica mutations.
- [x] M4: Add transactional dashboard-input reads and atomic reviewed-portfolio creation.
- [x] M5: Make return-view handoff creation/cleanup fail closed and remove filename persistence.
- [x] M6: Add `create_app` plus isolated dependency, lifecycle, and repository fixtures.
- [x] M7: Add versioned migrations and versioned stored-payload upcasters.
- [x] M8: Extract feature-owned persistence ports behind the compatibility facade.
- [x] M9: Split context contracts and add mechanically verified web transport types.
- [x] M10: Extract typed historical-risk stages and consumer-owned provider-workflow ports.
- [x] M11: Extract frontend polling controllers, lazy route chunks, and feature-owned styles.
- [x] M12: Strengthen architecture, documentation, typing, warning, fixture, and browser checks.
- [x] M13: Update architecture, reliability, security, quality, and repository maps.
- [x] M14: Run focused regressions, the full harness, production build, and browser smoke tests.

## Acceptance criteria

- No accepted or available analytical model contains a non-finite number, duplicate identity,
  duplicate observation date, or nonpositive adjusted close.
- Historical risk selects the highest-value qualifying shared-date core independently of holding
  or input order.
- An expired or superseded worker cannot checkpoint, pause, fail, advance, or complete either
  durable workflow.
- A dashboard response is built from one portfolio revision, and reviewed portfolio creation is
  atomic with reusable reviewed-flow decisions.
- Tests cannot resolve or mutate the normal configured database unless a test explicitly opts in.
- Return-view handoff directories are atomically created, owner-only, periodically expired, and
  fail-closed when metadata is missing or malformed.
- Stored lineage and revisions contain no uploaded filenames.
- Database migrations and stored JSON payloads have explicit versions with upgrade tests from
  every supported prior version.
- API, domain, persistence, and frontend view models have explicit owners; TypeScript transport
  types cannot silently drift from the FastAPI contract.
- The API composition root owns explicit dependencies while HTTP schemas and baseline SQL have
  separate owners; durable workflows depend on consumer-owned ports; factor contracts and
  portfolio invariants have context-owned modules; the repository remains a compatibility
  facade rather than forcing a flag-day rewrite.
- Architecture and documentation checks enforce the written rules; Python typing, contract,
  migration, invariant, and real-browser smoke checks run in the standard harness.
- `make check` passes without warnings or publication-safety regressions.

## Decision log

- 2026-07-17: Correct reproduced correctness and privacy defects before structural refactoring.
- 2026-07-17: Use compatibility facades and re-exports so decomposition can land incrementally.
- 2026-07-17: Keep deterministic functional analytics; introduce value objects and application
  services only where they own invariants or transactions.
- 2026-07-17: Treat portfolio, return evidence, risk/frontier, performance, factors, passive
  replica, market data, and return-view handoffs as bounded contexts inside one deployable app.
- 2026-07-17: Prefer small consumer-owned protocols and explicit units of work over a DI framework
  or table-shaped generic repositories.
- 2026-07-17: Generate or mechanically validate transport contracts, but keep UI-only state and
  presentation models hand-written.
- 2026-07-17: Preserve `PortfolioRepository` and `types.py` compatibility surfaces while moving
  baseline schema SQL, stored-payload evolution, factor contracts, portfolio invariants, and
  orchestration dependencies behind explicit owners.
- 2026-07-17: Use route-level lazy loading and explicit stylesheet cascade partitions; avoid a
  framework or design-system rewrite during correctness remediation.

## Progress log

- 2026-07-17: Completed repository-wide analytics, API/persistence, frontend, test-harness,
  SOLID, DDD, file-size, complexity, churn, and documentation review. The baseline architecture
  and documentation checks pass; 227 Python tests pass with measured 88% line coverage.
- 2026-07-17: Created this staged remediation plan and ordered work by correctness risk, then
  dependency seams, then structural decomposition and enforcement.
- 2026-07-17: Added finite-number and uniqueness boundaries, a validated `PortfolioSnapshot`,
  deterministic highest-value risk-core selection, and regression coverage for adversarial and
  permuted inputs.
- 2026-07-17: Fenced every factor/passive durable-job mutation with a matching live lease; added
  transactional dashboard-input reads and atomic reviewed import plus cash-flow-decision writes.
- 2026-07-17: Made private handoff publication atomic and expiry periodic/fail-closed; removed
  uploaded filenames from stored lineage.
- 2026-07-17: Added isolated FastAPI construction, numbered transactional migrations, versioned
  persisted JSON upcasters, consumer-owned workflow ports, and preserved raw brokerage security
  labels alongside normalized kinds.
- 2026-07-17: Moved HTTP schemas, baseline SQL, factor contracts, and portfolio invariants to
  explicit modules while retaining compatibility re-exports and the repository facade.
- 2026-07-17: Added runtime web transport validation, OpenAPI compatibility verification, shared
  durable polling, route-level lazy chunks, dead-selector removal, and ordered token/feature/
  responsive/accessibility/print stylesheet partitions.
- 2026-07-17: Strengthened architecture rules, targeted Python typing, warning policy, prior-
  migration fixtures, invariant regressions, and the standard real-browser smoke command.
- 2026-07-17: `make check` passes end to end: lint and boundary checks, 246 Python tests,
  23 skill-parser checks, 115 frontend tests, a warning-free production build with route-level
  chunks, publication safety, and the real-browser dashboard smoke. The smoke now waits for the
  lazy dashboard to settle, isolates generated artifacts in its temporary directory, and prints
  API/snapshot diagnostics on failure.

## Validation commands

```bash
uv run pytest
uv run pytest --cov=portfolio_analyst --cov=app --cov-branch
pnpm --dir apps/web test -- --run
make lint
make build
make check
```

Focused milestone commands will be recorded in the progress log as implementation lands.

## Remaining external inputs

- Real Fidelity export fixtures remain private and are not required for structural work; public
  parser regressions use synthetic adversarial fixtures.
- Full cross-browser and assistive-technology confirmation remains a manual release activity;
  the tracked Chromium smoke and accessibility assertions cover the standard local harness.
- No external provider credential is required; provider tests use deterministic fakes.
