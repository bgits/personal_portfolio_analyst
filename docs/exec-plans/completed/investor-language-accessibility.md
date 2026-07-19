# Investor-language accessibility and methodology disclosure

Status: Completed
Started: 2026-07-18
Completed: 2026-07-18
Archived: 2026-07-19

## Outcome

Make the investor-facing application easier to scan and understand without weakening its
analytical boundaries. Headings, status labels, and first-read explanations use plain investor
language. Model names, estimator details, coefficients, annualization rules, and other technical
construction remain available in contextual `How this is calculated` disclosures and in Data &
assumptions.

The governing rule is **plain first, precise second**. Progressive disclosure must reduce
cognitive load, not conceal a limitation that could change an investor's interpretation.

## Visual thesis

A calm, decision-first analytical workspace where short plain-language status and evidence
summaries lead, while technical detail recedes behind thin-rule native disclosures that feel
like part of the report rather than additional cards.

## Content plan

1. Lead each workspace with the investor question, current status, and decision value.
2. Keep estimate, proxy, current-snapshot, missing-coverage, exclusion, and action-required
   boundaries adjacent to the affected result.
3. Put model identifiers, estimator names, observation thresholds, annualization rules,
   coefficients, and detailed assumptions inside a contextual `How this is calculated`
   disclosure.
4. Retain Data & assumptions as the complete, inspectable audit trail, divided into focused
   disclosures instead of one dense methodology paragraph.

## Interaction thesis

- Use native `details` and `summary` controls so methodology is keyboard and assistive-
  technology operable without custom accordion behavior.
- Use one restrained chevron rotation and a short content reveal; retain visible focus and
  respect the existing reduced-motion treatment.
- Expand technical disclosures in print so exported reports preserve the full audit trail.

## Scope

- Translate the Passive comparison hero and daily-history gates into investor language.
- Replace raw risk model identifiers and covariance-first hero copy with plain evidence-basis
  labels.
- Keep risk limitations, exclusions, and material history exceptions visible while moving the
  estimator, observation count, annualization, shrinkage coefficient, and detailed inputs into
  `How risk is calculated`.
- Translate the Data & assumptions capability manifest into outcome, availability, and next-
  action copy without changing the analytics/API contract.
- Divide Data & assumptions methodology into focused performance, risk/rebalancing, and style-
  exposure disclosures.
- Remove remaining presentation-layer uses of `governed` and `reviewed daily evidence` where a
  concrete description is clearer.
- Lower the Risk matrix heading while retaining precise correlation and covariance controls.
- Collapse the Strategy Tear Sheet calculation boundary while leaving evidence gates visible.

## Non-goals

- Changing return calculations, model selection, evidence gates, benchmark construction, or
  persisted/API terminology
- Hiding estimated-return status, proxy assumptions, missing coverage, unsupported holdings,
  solver failures, exclusions, or non-recommendation boundaries
- Replacing necessary financial terms inside advanced analytical controls or the audit trail
- Claiming WCAG conformance without cross-browser and assistive-technology validation

## Implementation approach

- Extend the typed frontend presentation adapter with risk-basis, evidence-copy, and capability
  projections. Do not rewrite analytics strings at their source.
- Use explicit capability-key mappings rather than broad search-and-replace rules so an unknown
  status remains visible instead of being silently mistranslated.
- Add a shared disclosure visual treatment using existing typography, borders, color, focus, and
  motion tokens.
- Keep material risk lists outside the calculation disclosure. Translate only their investor-
  facing wording; preserve symbols, values, and analytical outcomes.
- Add focused tests for the translation mappings, plain first-read copy, disclosure behavior,
  retained technical detail, and hidden raw model identifiers.

## Acceptance criteria

- Primary UI copy does not expose `governed index-proxy mix`, `reviewed daily evidence`,
  `cash-flow-reviewed daily valuation returns`, raw risk model IDs, or `Needs tax lots`.
- Estimated performance is visibly labeled as estimated and explains the cash-flow timing
  limitation without calling it an exact time-weighted return.
- Risk first-read copy states whether results use daily market prices or asset-type assumptions.
- Risk exclusions and material limitations remain visible when the calculation disclosure is
  closed.
- Ledoit-Wolf, 252-period annualization, and the shrinkage coefficient remain inspectable under
  `How risk is calculated` when historical evidence is present.
- Data & assumptions shows plain-language capability statuses and focused calculation
  disclosures while retaining the full technical audit trail.
- Native disclosures are keyboard operable, visibly focused, responsive, and expanded in print.
- Focused frontend tests and `make check` pass.

## Milestones

- [x] Audit affected UI copy, tests, current disclosures, and analytical guardrails.
- [x] Record the visual, content, interaction, and implementation plan.
- [x] Implement typed presentation mappings and investor-language copy.
- [x] Implement contextual native methodology disclosures and styles.
- [x] Add focused regression tests and update governing design documentation.
- [x] Run focused validation and the complete repository harness.
- [x] Review the final diff against the analytical and accessibility guardrails.

## Decision log

- 2026-07-18: Keep material estimate, proxy, missing-data, exclusion, and current-snapshot
  boundaries visible; collapse construction detail only.
- 2026-07-18: Keep analytics and API terminology stable and translate at the typed presentation
  boundary.
- 2026-07-18: Retain the capability manifest only in Data & assumptions, where it supports
  deliberate inspection; do not restore a global workspace strip.
- 2026-07-18: Prefer `Evidence quality` to `Confidence` in first-read risk copy because the value
  describes input specificity, not a probability or guarantee.

## Progress log

- 2026-07-18: Added typed presentation mappings for risk basis, evidence phrases, and the Data &
  assumptions capability manifest while leaving analytics and API strings unchanged.
- 2026-07-18: Reworked Risk so daily-market-price versus asset-type-assumption evidence leads;
  limitations, exclusions, and history exceptions remain visible; and model ID, estimator,
  observations, annualization, shrinkage, and detailed inputs sit under `How risk is calculated`.
- 2026-07-18: Split the Data & assumptions methodology wall into focused risk/rebalancing,
  performance, and style-exposure disclosures; added a matching Performance-report disclosure;
  and expanded all methodology disclosures in print.
- 2026-07-18: Replaced prominent `governed`, `reviewed daily evidence`, covariance-first, raw
  model-ID, normalized-snapshot, `Needs tax lots`, and `tear sheet` presentation copy with
  concrete investor language while retaining technical terms in the audit trail.
- 2026-07-18: `make check` passed with 259 Python tests, 23 skill-script tests, 151 frontend
  tests, Ruff, formatting, mypy, ESLint, TypeScript, documentation, architecture, API contract,
  frontend-style, publication-safety, production-build, and real-browser smoke checks.

## Validation commands

```bash
pnpm --dir apps/web test -- --run
make check
```

## Remaining external validation

- Cross-browser keyboard review and VoiceOver/NVDA inspection before claiming production
  accessibility
- Investor comprehension testing for the translated estimate, proxy-risk, and passive-replica
  explanations
