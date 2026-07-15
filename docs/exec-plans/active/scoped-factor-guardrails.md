# Scoped factor guardrails

Status: Implemented
Started: 2026-07-15

## Outcome

Turn the useful seven-factor public-source analysis into an honest, configurable
least-change scenario without pretending that unavailable growth, leverage, fund
look-through, or security classifications exist.

A user may constrain only factors with complete current-holding evidence and must
explicitly approve one or more eligible destinations. Eligible destinations are an
existing supported fund or cash holding with the required factor evidence, or a
reviewed `completion_sleeve` profile attached through the advanced evidence path.
The application never selects a new product or sends an order.

The existing `rebalance_ready` flag retains its strict meaning: the default full
ten-factor model is complete, instrument routing is governed, and a reviewed
completion sleeve is attached. A separate `scenario_configurable` capability says
that the user can construct a narrower, fully evidenced scenario. The resulting
policy and scenario state explicitly identify enabled factors, approved destinations,
and enabled classification constraints.

## Root cause addressed

- The public compiler intentionally leaves growth and leverage unavailable because
  price returns do not provide a semantically reliable direct mapping.
- One live holding had fewer than the required 40 positive-volume observations in the
  63-observation liquidity window, but the persisted unavailable estimate did not
  disclose the observed count.
- The solver previously expanded an omitted policy back to all ten factor bands, so a
  partial-but-useful model could never be submitted safely.
- The solver required externally attached completion profiles even when the portfolio
  already held funds or cash that the user could explicitly approve as destinations.
- Generated profiles use `Unclassified` sector and theme labels. The solver treated
  that placeholder as one real group, which would have made every direct equity share
  a 20% sector and 15% theme cap.

## Product and analytical rules

- Only factors with 100% current positive-value coverage may be enabled.
- A selected destination must have a value for every enabled factor.
- Existing fund and cash holdings may not receive an increased weight until the user
  selects them as destinations. Unselected current funds may be held or reduced.
- Reviewed external `completion_sleeve` profiles remain eligible destinations and may
  be preselected because attaching them is already an explicit governed action.
- Sector and theme caps are independent policy switches. A switch is unavailable when
  any editable direct equity has an unknown or placeholder classification.
- The diversified-core minimum is applied to the explicitly selected destinations,
  not to a classification string.
- Full-model readiness and scoped-scenario configurability remain separate API states.
- Every scenario is a proxy, illustrative, non-tax-lot-aware result and never licensed
  MSCI Barra output, a recommendation, or an executable trade instruction.

## Non-goals

- Inferring growth or leverage from OHLC or return loadings
- Treating an existing ETF or fund as diversified without explicit user approval
- Selecting or recommending a new ETF, mutual fund, or cash product
- Enforcing sector or theme caps against `Unclassified`, `Unknown`, or similar labels
- Claiming fund look-through, factor covariance, specific risk, or Barra risk attribution
- Implementing SEC Companyfacts or Form N-PORT adapters before their point-in-time,
  identity, coverage, and lineage gates are satisfied
- Persisting raw provider payloads or any additional brokerage data

## Milestones

- [x] Trace the live Joint analysis gaps and solver gates to their exact analytics,
  provider, and classification seams.
- [x] Add scoped factor, approved-destination, and optional classification fields to
  the typed policy contract.
- [x] Project scenario configurability, eligible destinations, and classification
  capability from deterministic analysis.
- [x] Make the solver constrain only the enabled factors and approved destinations,
  reject incomplete combinations, and skip unavailable classification constraints.
- [x] Persist exact unavailable liquidity observation diagnostics.
- [x] Replace the Rebalance lock screen with a restrained scenario-scope workspace
  when scoped configuration is possible.
- [x] Update compilation issues, product/reliability documentation, synthetic tests,
  and frontend fixtures.
- [x] Pass focused analytics/API/web tests, `make check`, and desktop/narrow browser
  acceptance against a copied local database.

## Acceptance criteria

- A generated model with seven fully covered factors, no growth or leverage, and at
  least one eligible current fund/cash holding reports `scenario_configurable: true`
  while retaining `rebalance_ready: false`.
- The default scoped policy enables only factors whose current-holding coverage is
  complete and leaves user-approved current destinations unselected.
- The user can select factors and compatible destinations, see omitted factors and
  disabled classification gates before submitting, and run only a valid combination.
- The backend rejects an empty factor set, an unrecognized or ineligible destination,
  a destination missing an enabled factor, a partial current-holding factor, and an
  unavailable classification switch.
- Unselected current funds and cash cannot silently receive increased weights.
- The solver and post-solve checks include only enabled factors and enabled sector/theme
  constraints, while preserving long-only, position, sleeve, turnover, fixed-holding,
  destination-minimum, and post-validation gates.
- An insufficient-liquidity estimate persists the observed positive-volume count,
  required count, and evaluated date window; the user-facing analysis gap includes the
  observed and required counts.
- The interface says exactly how many factors are constrained, which factors are omitted,
  and which destinations the user approved. It does not call the result Barra data or a
  recommendation.
- Existing complete reviewed models remain behaviorally compatible.
- `make check` passes and browser acceptance shows no console errors or horizontal
  overflow at desktop and narrow widths.

## Direct-source follow-on

SEC Companyfacts and Form N-PORT remain a separate second track. Before they can fill
direct value, growth, quality, leverage, size, or fund look-through evidence, the
existing gates in `tiered-factor-evidence.md` still require a declared user agent,
point-in-time eligibility, deterministic issuer/share-class and fund-series identity,
formula lineage, units, restatement policy, minimum mapped coverage, and derivative and
short handling. Scoped guardrails do not weaken those gates.

## Decision log

- 2026-07-15: Preserve strict full-model `rebalance_ready` and add a separate
  `scenario_configurable` state for a user-defined, fully evidenced subset.
- 2026-07-15: Treat destination approval as policy, not classification. Current funds
  and cash become completion destinations only after explicit user selection.
- 2026-07-15: Continue to treat reviewed attached completion profiles as governed
  destinations; they may be selected by default.
- 2026-07-15: Make sector and theme enforcement independent. Placeholder classifications
  disable their switches instead of being aggregated into a false concentration group.
- 2026-07-15: Keep all ten bands in the editor contract for transparency, but send an
  explicit list of the subset the solver is allowed to constrain.
- 2026-07-15: Store normalized diagnostic counts and dates for unavailable signals; raw
  market-data responses remain ephemeral.

## Progress log

- 2026-07-15: Reproduced the live Joint state from the persisted compilation: 77
  holding profiles, 384 direct estimates, 231 returns-based estimates, and 155
  unavailable estimates. Growth and leverage account for 154 unavailable estimates;
  one liquidity estimate accounts for the remaining 0.6% portfolio gap.
- 2026-07-15: Confirmed generated holding profiles have governed instrument kinds but
  placeholder sector, theme, and country classifications. Confirmed the previous solver
  treated every direct equity's placeholder as the same capped group.
- 2026-07-15: Added the scoped policy and analysis contracts, candidate projection,
  exact liquidity diagnostics, optional classification constraints, and solver
  validation for explicitly enabled factors and approved destinations.
- 2026-07-15: Replaced the partial-model lock screen with a five-step scope editor that
  keeps omitted factors and unavailable classification gates visible. The Factors page
  now distinguishes strict full-model inputs from scoped-scenario availability.
- 2026-07-15: Validated a copied Joint portfolio model as configurable with seven fully
  covered factors and four eligible current-fund destinations while preserving strict
  `rebalance_ready: false`. A scenario with explicit destination approval solved and
  passed position, sleeve, approved-destination, and turnover checks.
- 2026-07-15: `make check` passed with 145 Python tests, 45 web tests, documentation and
  architecture checks, lint and type checks, and a production build. Desktop and
  390-pixel browser acceptance showed no console errors or horizontal overflow.

## Validation commands

```bash
uv run pytest tests/test_factors.py tests/test_factor_tiered_evidence.py \
  tests/test_factor_public_sources.py tests/test_factor_automation.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx \
  src/pages/FactorPage.test.tsx
make check
```

Browser acceptance uses a copied local-main SQLite database. The local-main database is
never opened for writes by the worktree process.
