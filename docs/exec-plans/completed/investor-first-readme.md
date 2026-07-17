# Investor-first README and documentation split

Status: Completed
Started: 2026-07-16
Completed: 2026-07-16

## Outcome

Make the repository landing page explain the investor decision first: whether active stock
picking beat a comparable passive approach by enough to justify its added risk and effort.
The README will lead with the product promise, supported questions, evidence workflow,
privacy boundaries, a two-command local start, and plain-language limitations.

Provider setup, factor methodology, cache operations, storage, and dependency detail will
remain available through focused developer documents instead of competing with the product
story. Missing product screenshots may use explicit synthetic-data placeholders until
publication-ready assets exist.

## Non-goals

- Changing application behavior, analytics, data gates, provider contracts, or security rules
- Claiming a hosted demo, automated Fidelity login, verified time-weighted returns, investment
  advice, or trade execution
- Creating screenshots from private portfolio data
- Simplifying technical documentation by removing analytical or licensing boundaries
- Replacing the product specification, architecture, security, or reliability sources of truth

## Evidence and constraints

- The product north star is benchmark-relative and risk-adjusted: absolute results and current-
  holdings diagnostics support that decision but do not lead it.
- The primary reviewed daily-return workflow requires current positions, BalanceHistory daily
  values, and complete Activity & Orders coverage with every ambiguous money movement resolved.
- The monthly-history template is a legacy optional input and produces Modified Dietz estimates,
  not verified time-weighted returns.
- The product is local-first. It does not collect brokerage passwords or MFA codes, automate
  login, execute trades, or persist raw uploads by default.
- Current provider integrations and factor outputs have important privacy, freshness,
  completeness, methodology, and licensing boundaries that must remain explicit in their new
  documents.
- README visuals must use only synthetic data. Until those assets are prepared, placeholders
  must say so and must not create broken image links.

## Milestones

- [x] Audit the current README against the product specification, design direction, security
  rules, reliability guardrails, application vocabulary, and documentation conventions.
- [x] Rewrite the README around investor value, supported questions, the evidence workflow,
  privacy, quick start, limitations, and developer links.
- [x] Add focused provider configuration, factor methodology, and operations documents for the
  technical material removed from the landing page.
- [x] Add the new documents to the repository knowledge map and verify that every README link
  resolves.
- [x] Pass documentation checks and the complete `make check` harness.

## Acceptance criteria

- The first screen of the README states whom the product is for, what decision it supports, and
  its local/private/advisory boundary before mentioning implementation details.
- The README includes the active-versus-passive questions, a five-step workflow, a required-data
  table, Fidelity acquisition guidance, a screenshot-tour placeholder, privacy boundaries,
  two-command quick start, limitations, and developer documentation links.
- The README does not contain environment-variable schemas, provider quotas, cache-sync
  commands, regression construction, exact factor freshness thresholds, SQLite details,
  dependency direction, or Barra/model-licensing detail.
- `docs/provider-configuration.md` owns API keys, quota configuration, provider endpoint rules,
  and the provider data-sharing boundary.
- `docs/factor-methodology.md` owns evidence tiers, regression and freshness gates, coverage
  semantics, and factor-model labeling boundaries.
- `docs/operations.md` owns cache synchronization and operator validation commands.
- Screenshot placeholders call for synthetic data and do not point to nonexistent assets.
- `make check` passes.

## Decision log

- 2026-07-16: Treat the README as a product landing page with a small contributor on-ramp, not
  as the complete operator or methodology manual.
- 2026-07-16: Describe the bundled illustrative portfolio as a local demo; do not imply that a
  hosted demo exists.
- 2026-07-16: Keep Fidelity acquisition guidance in the README because it is part of the user
  journey, while linking to the product specification for exact parser contracts.
- 2026-07-16: Use explicit synthetic screenshot placeholders until reviewed assets are created.
- 2026-07-16: Link data-model and import-format entries to their existing source-of-truth
  sections instead of creating duplicate contracts.

## Progress log

- 2026-07-16: Audited the README, product specification, design, security, reliability,
  architecture, active plans, Make targets, setup interface, and primary navigation labels.
- 2026-07-16: Created this execution plan before editing the landing page or splitting its
  technical content.
- 2026-07-16: Rewrote the README around the investor decision, evidence workflow, acquisition
  guidance, privacy boundary, synthetic visual placeholders, local demo, limitations, and
  contributor links.
- 2026-07-16: Added focused provider configuration, style-factor methodology, local operations,
  and contributing documents, then linked them from the repository documentation index.
- 2026-07-16: Verified the documentation map and local links. `make check` passed with 224
  Python tests, 23 Fidelity-skill tests, 105 frontend tests, lint, type checks, documentation
  and architecture checks, publication-safety checks, and the production build.

## Validation commands

```bash
uv run python scripts/check_docs.py
make check
```

## Remaining external inputs

- Publication-ready, synthetic-data screenshots or a short GIF for the README hero and tour
- A hosted demo URL, if the project later offers one
- External legal and market-data licensing review before any public hosted release
