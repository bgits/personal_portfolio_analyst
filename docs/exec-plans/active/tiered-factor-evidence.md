# Tiered public-source factor evidence

Status: Implemented (public-source vertical slice); governed direct-source follow-ons remain gated
Started: 2026-07-14

## Outcome

Replace the all-or-nothing factor-provider setup screen with a snapshot-bound public-source
compiler that can analyze the portfolio already stored in the application. For every holding
and every supported factor, the compiler records one of four evidence tiers:

1. `direct_characteristic`: a deterministic characteristic calculated from source evidence
   such as Tiingo prices, volume, and distributions, or a later governed SEC fundamental or
   fund look-through adapter.
2. `returns_based`: a historical co-movement loading from a versioned public factor-return
   dataset, used only when direct evidence is unavailable and only for factors with an honest
   semantic mapping.
3. `provided_model`: a reviewed normalized exposure supplied through the existing advanced
   CSV or configured provider boundary.
4. `unavailable`: no sufficiently mapped or sufficiently complete evidence exists, with a
   stable reason code and user-facing explanation.

The first production vertical slice calculates price-behavior characteristics from Tiingo,
adds eligible Fama-French plus momentum return loadings as fallback evidence, persists only
normalized estimates and source lineage, and shows exact covered and missing portfolio weight
per factor. Direct SEC fundamentals and N-PORT fund look-through remain separately gated
source milestones; their absence is visible evidence, not a reason to block price-supported
analysis.

Generated scores are portfolio-relative proxy units. A partial score is the value-weighted
average of covered positive-value holdings, normalized by covered value. It is explicitly
labeled `covered holdings only`; it receives no policy-band status and cannot be used by the
factor rebalance solver. Complete reviewed models preserve the existing full-coverage
semantics.

## Non-goals

- Calling any output licensed MSCI Barra data, an official Barra factor, a market-universe
  z-score, expected return, factor return, risk contribution, or personalized advice
- Treating OHLC prices as direct evidence for size, value, growth, quality, or leverage
- Mapping Fama-French CMA to the existing `growth` characteristic or manufacturing leverage,
  growth, classification, or fund look-through values
- Inferring stock versus fund from Fidelity's `Margin` brokerage label
- Enabling a constraint for a partially covered factor or inventing completion destinations
- Fetching any upstream source during dashboard reads
- Persisting raw Tiingo responses, public factor-return archives, SEC filings, portfolio
  uploads, credentials, account identifiers, values, weights, quantities, or cost basis
- Claiming redistribution or public-hosting rights that have not been reviewed

## Evidence and constraints

### Analytical methods

- The compiler uses split- and dividend-aware Tiingo end-of-day evidence no later than the
  holdings snapshot. It rejects stale latest observations and never looks forward.
- Direct price characteristics are:
  - beta: OLS slope of security daily adjusted-close returns against SPY over up to 252 aligned
    returns, with at least 126 observations and nonzero benchmark variance;
  - momentum: log adjusted-price change from 252 to 21 observations before the as-of point;
  - residual volatility: annualized sample standard deviation of beta-regression residuals;
  - liquidity: log median raw close times raw volume over the latest 63 observations, with at
    least 40 positive-volume observations;
  - dividend yield: split-aware cash distributions in the trailing 365 calendar days divided
    by latest raw close, available only when the series spans the complete window.
- The public return fallback regresses excess security returns against the daily Fama-French
  five factors plus momentum. At least 252 aligned observations and a full-rank design are
  required, and the latest aligned interval may lag the snapshot by no more than 62 calendar
  days to allow a bounded publication delay without accepting an obsolete regression. Honest
  mappings are market beta to `beta`, negative SMB loading to `size`, HML to `value`, RMW to
  `quality`, momentum loading to `momentum`, and residual standard deviation to
  `residual_volatility`. CMA is retained in the regression control set but is not relabeled
  `growth`.
- Raw direct characteristics and eligible return loadings are converted to portfolio-relative
  robust z-scores independently for each factor. At least five covered current holdings are
  required. The compiler centers on the median, scales by 1.4826 times median absolute
  deviation, falls back to sample standard deviation when needed, optionally winsorizes the
  5th and 95th percentiles only when at least 20 observations exist, and clips normalized
  values to -3 through +3.
- Source priority is per holding and factor: direct characteristic, then returns-based
  loading, then unavailable. A reviewed `provided_model` remains a separate complete-model
  route and is not silently mixed into a generated run.

### Data and service boundaries

- The existing explicit compilation mutation, durable lifecycle, worker lease, holdings
  fingerprint, atomic attachment, and prior-model preservation remain the service boundary.
  Dashboard GET requests remain cache-only.
- The Tiingo key is backend-only. Upstream requests reveal only a normalized symbol and date
  interval. The public factor-return request contains no portfolio information. Raw responses
  are parsed under response-size, schema, date, duplicate, and timeout limits and discarded.
- One normalized profile is emitted for every positive holding, even when every factor is
  unavailable. Each estimate carries source label/version, as-of and observation interval,
  observation count, formula version, tier, and an unavailable reason when applicable.
- The model stores a versioned source manifest. Compilation progress distinguishes completed
  holdings from direct, returns-based, and unavailable estimates; these counts are not
  presented as model quality or portfolio coverage. The interface labels the holding count as
  holdings with any score and displays each manifest source, version, effective date, and
  retrieval time so a lagged return source cannot masquerade as snapshot-date evidence.
- Every factor result reports direct, returns-based, provided-model, and unavailable portfolio
  weight. Missing weight never disappears from a re-normalized coverage display.
- A generated factor may emit a covered-holdings-only score when it has positive coverage.
  Only 100% coverage may receive `within`, `above`, or `below` policy-band status or be enabled
  in a scenario. The factor solver requires complete values for every enabled factor and every
  approved destination. A partial model may therefore support a smaller fully covered subset,
  while its partial and unavailable factors remain omitted and visible.
- A negative-value position blocks the generated long-only capability. Duplicate normalized
  symbols block compilation rather than sharing one estimate across ambiguous positions.

### Direct-source follow-on gates

- SEC company facts require a declared `SEC_USER_AGENT`, point-in-time filing eligibility,
  deterministic concept selection, accession and filing-date lineage, unit consistency,
  ADR/share-class handling, and formula tests before they can become direct size, value,
  growth, quality, or leverage evidence.
- ETF and mutual-fund look-through requires exact series mapping, a point-in-time N-PORT
  filing, at least 90% mapped net-asset coverage, derivative and short-position handling, and
  aggregation tests before it can become direct fund evidence.
- Until those gates pass, the relevant factor estimate is returns-based where semantically
  eligible or explicitly unavailable. The interface does not present a setup blocker for an
  otherwise usable price-supported analysis.

## Milestones

- [x] Audit the current automated compilation seam, the local Joint portfolio, free-source
  coverage, factor semantics, and analytical minimums.
- [x] Define additive per-factor evidence, source-lineage, coverage, partial-score, issue-scope,
  persistence, and compilation-progress contracts.
- [x] Implement deterministic Tiingo characteristic calculation and portfolio-relative
  normalization behind the existing explicit compilation mutation.
- [x] Implement the versioned Fama-French five-factor plus momentum fallback with strict
  regression, mapping, date, and observation gates.
- [x] Persist the normalized tiered model atomically, preserve prior valid evidence on every
  failure, and migrate existing SQLite databases additively.
- [x] Surface per-factor tier coverage, missing weight, evidence labels, covered-only score
  semantics, analysis versus rebalance blockers, and source lineage in Factors.
- [x] Mirror backend readiness in Rebalance Lab so a useful partial analysis can submit only
  fully covered factors with compatible user-approved destinations.
- [x] Enforce a true wall-clock compilation deadline, bounded holding dispatch, duplicate-date
  rejection, historical-snapshot source dates, and a 62-day return-loading freshness ceiling.
- [x] Add synthetic analytics, adapter, orchestration, persistence, API, and frontend tests.
- [x] Validate the complete Joint workflow through a safe copy of the local-main SQLite
  database, including persistence, reload, desktop, and narrow Factors states.
- [ ] Document and separately implement the governed SEC company-facts and N-PORT
  look-through adapters after their source-specific gates are satisfied.

## Acceptance criteria

- With only a valid backend `TIINGO_API_KEY`, **Generate factor analysis** performs real
  snapshot-bound compilation instead of returning the former EOD-only setup blocker.
- A Tiingo-supported holding receives direct beta, momentum, residual-volatility, liquidity,
  and dividend-yield estimates only when each formula's own evidence gate passes.
- Eligible missing direct factors receive return-loadings only after the public dataset,
  alignment, observation, and regression gates pass. Growth and leverage remain unavailable
  without governed direct evidence.
- Every unavailable estimate includes a stable reason. The API and interface report its exact
  positive portfolio weight per factor and never imply full coverage.
- Partial factor scores are labeled as covered-holdings-only, omit policy-band status, and
  cannot be constrained. Fully covered factors in the same generated model may be used in a
  scoped scenario with compatible user-approved destinations. A complete reviewed model
  continues to support the strict full-model route.
- Generated outputs are labeled portfolio-relative, unlicensed style-factor proxy evidence.
  They are not called benchmark-centered, Barra data, factor returns, or factor-risk shares.
- Dashboard reads perform no upstream calls. Compilation discloses only symbols and requested
  dates to price sources, no portfolio information to the public factor-return source, and no
  values, weights, quantities, basis, account identity, or transactions anywhere upstream.
- Source timeouts, quota errors, malformed payloads, insufficient observations, unmapped
  symbols, stale dates, singular regressions, and missing source configuration become
  sanitized per-run or per-estimate evidence without clearing a prior model.
- The overall public compiler returns at its wall deadline, does not start later queued holding
  requests after cancellation, rejects duplicate public-factor dates, and reports each source's
  latest observation eligible for the requested historical snapshot.
- Existing normalized CSV models and configured complete-provider models remain readable and
  behaviorally compatible after an additive database migration.
- The full repository passes `make check`; desktop and narrow browser acceptance show no
  console errors or horizontal overflow.

## Decision log

- 2026-07-14: Make evidence tier a per-holding, per-factor property. A source may be direct for
  one characteristic and unavailable for another.
- 2026-07-14: Ship useful partial analysis without weakening action gates. Covered-only scores
  are analytical orientation; bands and rebalancing require complete evidence.
- 2026-07-14: Label generated normalization as portfolio-relative because the current holdings
  are the calibration cross-section. Do not imply a market or benchmark universe.
- 2026-07-14: Prefer direct characteristics over returns-based loadings, but use the latter as
  a transparent fallback rather than blocking the whole portfolio.
- 2026-07-14: Keep CMA in the regression design without calling it growth. Do not derive
  leverage from returns.
- 2026-07-14: Keep direct SEC and N-PORT evidence behind separate point-in-time, mapping, and
  coverage gates. A quick network parser is not a product-grade fundamental model.
- 2026-07-14: Preserve the existing advanced CSV route as `provided_model`; it remains the
  complete reviewed-evidence boundary while public-source evidence is partial.
- 2026-07-14: Treat analysis readiness and scenario readiness as separate product states in
  both the API and interface. A partial score may inform review but cannot enable the factor
  solver.
- 2026-07-14: Permit at most 62 calendar days of Fama-French publication lag. Anything older is
  unavailable rather than silently stamped with the newer holdings snapshot.
- 2026-07-14: Make canonical instrument routing an explicit scenario-readiness output. A
  complete manual model with an ambiguous brokerage type remains analyzable but cannot bypass
  equity sector and theme constraints.
- 2026-07-15: Add scoped scenario configurability without weakening per-factor evidence gates.
  Current fund and cash holdings require explicit destination approval; placeholder
  classifications disable sector/theme switches rather than forming false groups.

## Progress log

- 2026-07-14: Audited the existing provider-only vertical slice, all-or-nothing factor model,
  persistence schema, API lifecycle, Factors UI, and solver entry gate.
- 2026-07-14: Audited the locally imported Joint portfolio. It has 77 positive holdings. The
  current Tiingo coverage list recognizes every symbol, including MOAT, PAVE, OPPJ, and RWJ as
  funds even though brokerage source labels are not a reliable instrument taxonomy. Coverage-
  list presence is only a feasibility signal; each live series still passes formula-specific
  validation.
- 2026-07-14: Selected deterministic Tiingo formulas, robust portfolio-relative
  normalization, the bounded Fama-French regression mapping, explicit unavailable outcomes,
  and separate SEC/N-PORT follow-on gates.
- 2026-07-14: Implemented the pure characteristic/regression/normalization engine, bounded
  Tiingo and French adapters, tiered source compiler, atomic schema-v2 persistence, scoped
  compilation issues, and tier-aware Factors evidence rails.
- 2026-07-14: Live source probes validated 15,833 aligned French daily observations through
  2026-05-29, current Tiingo SPY bars, and Tiingo fund classification for MOAT, PAVE, OPPJ,
  and RWJ. A six-holding Joint slice produced 30 direct, 18 returns-based, and 12 unavailable
  estimates across eight analytically available factors.
- 2026-07-14: Ran the complete imported Joint workflow against a temporary copy of the
  local-main database. All 77 positive holdings produced 384 direct, 231 returns-based,
  and 155 explicitly unavailable estimates. Eight of ten factors produced scores; liquidity
  covered 99.4% of positive value, while unsupported growth and leverage remained 0% covered.
  Reload preserved the attached model, narrow and desktop layouts had no horizontal overflow,
  the browser console was clean, and Rebalance Lab remained visibly gated. The local-main
  database was never opened for writes.
- 2026-07-14: Hardened the source boundary after adversarial review: the compiler now returns
  at its wall deadline, dispatches holding work only within a bounded active set, rejects
  duplicate or invalid public-factor dates, applies the 62-day return freshness ceiling, and
  uses snapshot-eligible manifest dates. Source versions and effective dates are visible in
  Factors, and unknown instrument kinds are rejected independently by readiness and the solver.
- 2026-07-14: `make check` passed with 142 Python tests, 44 web tests, Ruff, TypeScript,
  ESLint, documentation navigation, architecture dependency checks, and the production build.
- 2026-07-14: Added reusable, accessible help tooltips to the four Factors summary metrics.
  Definitions preserve partial-score and rebalance boundaries; hover, focus, touch, Escape,
  desktop positioning, and narrow-screen fit are covered by tests and browser acceptance.

## Validation commands

```bash
uv run pytest tests/test_factor_tiered_evidence.py tests/test_factor_public_sources.py \
  tests/test_factor_automation.py tests/test_factors.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/FactorPage.test.tsx
uv run python scripts/check_docs.py
make check
make dev
```

Browser acceptance uses a copied SQLite database, never the local-main database in place:

1. Copy `data/app.sqlite3` from the local-main checkout to a temporary worktree path.
2. Load the local-main `.env`, point `PORTFOLIO_DATABASE_PATH` at the copy, build the web app,
   and start the worktree API and web servers.
3. Open the imported Joint portfolio, visit Factors, and start one compilation.
4. Confirm price-supported analysis appears, exact per-factor missing weight remains visible,
   partial rows have no policy state, and Rebalance Lab remains gated.
5. Reload the page and confirm compilation and evidence persist without any dashboard-read
   network fetch. Check desktop and narrow layouts, browser console, and document overflow.
6. Stop the servers and remove the temporary database and browser artifacts.

## Remaining external inputs

- A declared SEC identity and approved point-in-time company-facts methodology before direct
  fundamental characteristics are enabled
- A governed SEC N-PORT series resolver and look-through methodology before direct fund
  characteristics are enabled
- Tiingo, SEC, and derived-data redistribution review before hosted or multi-user release
- A governed external normalization universe before generated scores can be described as
  market- or benchmark-centered
- Governed direct fundamentals and fund look-through remain needed to expand factor coverage;
  reviewed completion profiles remain needed for destinations not already held by the user
- Factor covariance and security-specific risk forecasts before factor-risk attribution
