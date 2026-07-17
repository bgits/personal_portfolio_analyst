# Style-factor exposure and rebalance guardrails

Status: Implemented; manual model and complete-evidence solver boundary
Started: 2026-07-14

## Outcome

Let a user attach versioned, normalized security-level style-factor evidence to a
portfolio, understand its weighted factor posture and principal security drivers,
and test a least-change rebalance against explicit factor, position, direct-sector,
direct-theme, diversified-core, completion-sleeve, turnover, and long-only
guardrails. The dedicated Factors view owns evidence, exposure, classification,
and methodology; Rebalance Lab owns the editable Factor guardrails scenario.

The manual attachment designed here remains the advanced reviewed-evidence boundary. The
compilation lifecycle is owned by `factor-automation.md`; direct, returns-based, and
unavailable generated evidence is owned by `tiered-factor-evidence.md`. Both routes converge
on this plan's deterministic complete-evidence solver boundary.

This capability reports weighted characteristics only. It does not attribute
portfolio variance to factors or specific risk because the implemented evidence
contract contains neither a factor covariance matrix nor security-specific risk
forecasts.

## Non-goals

- Claiming licensed MSCI Barra data, official z-scores, or historical factor results
- Estimating factor returns, expected returns, or factor risk premia
- Attributing portfolio variance without factor covariance and security-specific risk
- Selecting products, generating orders, executing trades, or providing personalized advice
- Tax-lot-aware optimization or tax estimates based on holding period and lot selection
- Fetching a factor provider during dashboard reads or accepting a proprietary workbook as
  an undocumented application contract
- Owning provider transport, snapshot fingerprinting, canonical instrument resolution, or
  compilation lifecycle; those service concerns belong to `factor-automation.md`

## Evidence and constraints

- The application accepts one normalized CSV with `holding` rows for current securities and
  optional `completion_sleeve` rows for scenario destinations. Required columns are
  `symbol`, `name`, `profile_kind`, `sector`, `theme`, `country`, `beta`, `size`, `momentum`,
  `residual_volatility`, `liquidity`, `value`, `growth`, `quality`, `leverage`, and
  `dividend_yield`. An optional `instrument_kind` column accepts the canonical taxonomy used
  by generated profiles; omitted manual values retain backward-compatible source-type routing.
- Model lineage arrives as explicit form metadata: model ID, source label, exposure date,
  centering benchmark, and score convention. Model IDs use the exact version form
  `style_factor_proxy_vN`; source and score-convention text cannot describe the proxy as
  licensed, official, historical, MSCI, or Barra output.
- Symbols are unique and normalized to uppercase. Every exposure must be finite and between
  -5 and +5. Profile kinds and every required text classification are validated at the typed
  ingestion boundary. V1 accepts at most 250 holding profiles and 25 completion sleeves;
  completion sleeves must use the governed `Diversified core` sector and theme classification.
- Reviewed provided-model weighted scores require matched profiles for 100% of positive value and
  evidence no more than 31 calendar days from the holdings snapshot. Missing holdings remain
  visible in rejected-import detail, and stale or incomplete evidence emits no weighted score
  or normalized replacement. Any negative-value position blocks the long-only factor
  capability instead of being silently omitted.
- Scores are current holding weights multiplied by supplied security exposures. Sector,
  theme, and country summaries use case-normalized security-level classifications; they are
  neither fund look-through nor risk attribution.
- The raw CSV is parsed in memory and discarded. SQLite stores normalized model lineage and
  normalized security and completion-sleeve profiles only after portfolio-specific coverage
  and freshness gates pass, because dashboard reads and scenarios require them.
- The original complete-model route requires at least one covered completion sleeve. The
  scoped route in `scoped-factor-guardrails.md` also permits user-approved current funds or
  cash. The solver minimizes one-way turnover subject to long-only weights summing to one,
  direct-security and fund/sleeve caps, an approved-destination minimum, enabled factor bands,
  optional governed direct-stock sector/theme caps, and a turnover budget.
- Existing unsupported holdings are fixed at current weight. A failed or post-validation-
  invalid solve returns no target weights or target exposures.
- Estimated embedded gain applies valid aggregate cost basis proportionally to modeled sales,
  floors losses at zero, and becomes unavailable when any modeled sale lacks cost basis. Its
  basis coverage is explicit; it is an illustrative transition diagnostic, not tax-aware output.
- The owner-supplied workbook and narrative are untracked reference evidence. They are not
  committed, persisted as raw application inputs, or converted into fixtures.
- Governed factor returns remain a separate external input and are not supplied by this
  exposure contract.

## Milestones

- [x] Add typed factor-evidence, exposure, policy, driver, classification, and transition
  contracts without introducing service dependencies into analytics.
- [x] Add strict normalized CSV parsing, model-lineage validation, full-coverage gating, and
  the 31-calendar-day freshness gate.
- [x] Calculate weighted style exposures, directional policy-band states, top positive and
  negative security drivers, and sector, theme, and country capital classifications.
- [x] Persist normalized factor lineage and profiles in SQLite and expose attach and scenario
  HTTP boundaries while discarding the raw upload.
- [x] Implement the constrained least-change factor transition with explicit post-solve
  validation and no plausible fallback target.
- [x] Add the dedicated Factors view and the Rebalance Lab Factor guardrails mode with
  a downloadable synthetic evidence template plus least-change and long-run illustrative presets.
- [x] Add synthetic analytics, API, persistence, and frontend regressions plus repository
  documentation.

## Acceptance criteria

- Invalid schemas, duplicate symbols, invalid profile kinds, ungoverned sleeves, excess rows,
  missing lineage, non-finite or out-of-range scores, and misleading model lineage are rejected.
- No reviewed provided-model exposure appears unless 100% of positive value is covered and the
  evidence date is within 31 calendar days. Generated partial analysis follows the separate
  tiered plan and cannot enter this plan's solver.
- Available factor output displays model ID, source, exposure date, benchmark, score
  convention, coverage, factor directions, drivers, and classification summaries.
- Factors shows evidence type and missing coverage beside the analysis where they are useful,
  without a redundant page-level capability strip or estimated-exposure callout. Data &
  assumptions contains the explicit style-exposure licensing and model boundary: the scores
  are unlicensed style-factor proxy exposures, not official z-scores, expected returns, factor
  returns, or factor-risk shares.
- Factor-risk attribution remains explicitly unavailable without factor covariance and
  security-specific risk forecasts.
- Successful targets are long-only, sum to one, satisfy factor bands, caps, core minimum, and
  turnover budget, and include the solver result plus printable checks for every enforced
  concentration constraint. Unsupported holdings remain fixed and visible on success or failure.
- Infeasible and post-validation-failed scenarios contain no target portfolio or target
  exposure projection.
- Scenario deltas, sales, and embedded gains remain illustrative, non-executable, and visibly
  not tax-aware.
- Raw factor uploads are discarded; only normalized model lineage and profile rows persist.
- All committed factor evidence is synthetic and the complete repository passes `make check`.

## Decision log

- 2026-07-14: Use `style_factor_proxy_v1` and reject model IDs that imply licensed MSCI Barra
  output. Preserve the user's factor-model question while keeping product labels honest.
- 2026-07-14: Make weighted security characteristics the first factor tier. Do not manufacture
  factor covariance, security-specific risk, factor returns, or variance attribution from the
  supplied exposure matrix.
- 2026-07-14: Use a normalized CSV plus explicit lineage metadata as the application boundary.
  Keep proprietary workbook extraction and provider-specific transformations outside the
  deterministic analysis package.
- 2026-07-14: Require complete positive-value coverage and a 31-calendar-day freshness window
  before persisting or emitting scores instead of presenting a partial portfolio as complete.
  Block negative-value positions because the V1 scenario is long-only.
- 2026-07-14: Represent possible destinations as explicitly covered completion sleeves. The
  solver may allocate only to current covered holdings and these supplied sleeves.
- 2026-07-14: Minimize one-way turnover under user-visible policy constraints. Treat zero as a
  reference point rather than the objective and return no target when constraints are
  infeasible.
- 2026-07-14: Put the analytical profile in a dedicated Factors view and retain Risk for the
  separate `proxy_covariance_v1` model. Put action-oriented policy editing in the Rebalance
  Lab's Factor guardrails mode.
- 2026-07-14: Retain this CSV contract as the advanced external-evidence path. Make automated,
  snapshot-bound compilation primary while preserving complete coverage as a solver gate;
  `tiered-factor-evidence.md` may show partial analysis without policy-band status.
- 2026-07-15: Continue scenario productization in `scoped-factor-guardrails.md`. Preserve strict
  full-model readiness while allowing a user-selected subset of fully covered factors and
  explicitly approved compatible destinations.
- 2026-07-17: Lead Factors with investor-readable style lean, three largest tilts, holding
  drivers, evidence state, and missing coverage. Keep those disclosures beside the relevant
  factor analysis, remove the redundant page-level status and estimate surfaces, and retain the
  explicit licensing boundary in Data & assumptions.

## Progress log

- 2026-07-14: Reviewed the untracked factor-analysis reference structure against the
  repository's product, architecture, design, privacy, and reliability rules.
- 2026-07-14: Added normalized factor contracts and ingestion, weighted exposure analytics,
  explicit coverage and freshness gates, normalized SQLite persistence, and local API routes.
- 2026-07-14: Added the constrained factor transition, basis-coverage-aware gain diagnostic,
  post-solve validation, explicit fixed holdings, and empty failure result.
- 2026-07-14: Added the Factors working surface, evidence attachment state, centered exposure
  rails with data-derived domains, driver detail, sector/theme/country summaries, replaceable
  evidence, lineage footer, and Factor guardrails mode with printable constraint checks.
- 2026-07-14: Added synthetic analytics, API, and frontend regressions and updated the
  repository knowledge hierarchy.
- 2026-07-14: Added canonical instrument-kind support for generated profiles and moved the
  primary acquisition/status experience into the automated compilation plan. Advanced CSV
  continues to feed this plan's existing typed boundary.
- 2026-07-17: Renamed the acquisition action to `Analyze style exposures`, added the
  current-lean first layer, and relocated the institutional licensing disclaimer to the
  nested style-exposure methodology section.
- 2026-07-17: Removed the shell capability strip and repeated estimated-exposure callout from
  Factors, tightened the page-heading and largest-tilts rhythm, and collapsed three stacked
  section rules into one divider so the current-style analysis begins immediately and more of
  the working surface fits in the first viewport. Detailed evidence state and missing coverage
  remain attached to the factor results in a compact two-column row.
- 2026-07-17: Made the three largest-tilt cards read-only summaries. Factor selection remains
  in the detailed posture workspace where its driver-rail update is immediately visible;
  removing the duplicate off-screen interaction avoids a selection cue that appeared inert.
- 2026-07-17: Raised the detailed factor-workspace type scale to readable 11–15 px supporting
  and primary text, and increased chart contrast with a darker baseline, a bordered medium-
  green review range, and a larger score marker. Analytical values and status colors are
  unchanged.
- 2026-07-17: Removed the implementation-heavy model-boundary and source-lineage footer from
  Factors, and raised sector, theme, and country row text from 10 px to 13 px with thicker
  capital-share bars. Typed source lineage and governing documentation remain unchanged.
- 2026-07-17: Removed the repeated “Current capital” eyebrow from the sector, theme, and
  country summaries so their descriptive headings lead directly, with a tighter heading gap.
- 2026-07-17: Explained the factor chart's green area as a factor-specific no-flag range rather
  than a target, identified the marker as the portfolio score, and replaced band jargon with
  `No review flag`, `Above review range`, and `Below review range` row states. The summary now
  counts `Factors flagged for review` instead of referring to review bands.
- 2026-07-17: Replaced the white help-tooltip surface with a dark, high-contrast surface and
  matched its pointer so the existing light tooltip text remains clearly readable.

## Validation commands

```bash
uv run pytest tests/test_factors.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/FactorPage.test.tsx src/pages/RebalancePage.test.tsx
uv run python scripts/check_docs.py
make check
make dev
```

## Remaining external inputs

- Governed point-in-time fundamentals, an external normalization universe, direct fund
  evidence, completion-sleeve profiles, and approved redistribution terms, as tracked by
  `tiered-factor-evidence.md`
- A factor covariance matrix and security-specific risk forecasts before factor-risk or
  specific-risk attribution is enabled
- A governed factor-return history contract for attribution and an aligned sourced risk-free
  series; the French regression fallback supplies loadings, not factor-performance reporting
- Lot-level cost basis, holding periods, transaction costs, and liquidity evidence before any
  tax-aware transition claim
- Market-data and factor-model licensing review before public hosting or redistribution
