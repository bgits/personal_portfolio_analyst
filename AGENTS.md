# Repository map

This repository is optimized for agent legibility. Start here, then open only the source-of-truth document needed for the task.

## Product north star

Help a self-directed investor decide whether active stock picking has beaten a comparable
passive benchmark on a risk-adjusted basis by enough to justify the added time, effort,
concentration, and downside risk. Benchmark-relative outcomes and risk-adjusted comparisons
therefore lead the product hierarchy; absolute performance and deeper diagnostics explain
the result without overstating the evidence.

## Read first

- Product scope and data gates: `docs/product-specs/v1-dashboard.md`
- Architecture and dependency rules: `ARCHITECTURE.md`
- Visual and interaction direction: `docs/DESIGN.md`
- Security and financial-data rules: `docs/SECURITY.md`
- Inactive security cleanup: `docs/exec-plans/inactive/pre-publication-security-cleanup.md`
- Reliability and analytical guardrails: `docs/RELIABILITY.md`
- Fidelity data import guide: `docs/fidelity-import.md`
- Completed Performance report documentation plan: `docs/exec-plans/completed/performance-report-documentation.md`
- Completed Fidelity import schema-resilience plan:
  `docs/exec-plans/completed/fidelity-import-schema-resilience.md`
- Completed portfolio export package plan:
  `docs/exec-plans/completed/portfolio-export-package.md`
- Inactive V1 implementation plan: `docs/exec-plans/inactive/v1-mvp.md`
- Completed historical market-data demo plan:
  `docs/exec-plans/completed/historical-demo-market-data.md`
- Completed bundled complete-demo history plan:
  `docs/exec-plans/completed/bundled-demo-history.md`
- Inactive data redistribution plan: `docs/exec-plans/inactive/third-party-data-redistribution.md`
- Completed code-quality remediation plan: `docs/exec-plans/completed/code-quality-remediation.md`
- Completed longitudinal update plan:
  `docs/exec-plans/completed/longitudinal-portfolio-updates.md`
- Completed consumer-investor reskin plan:
  `docs/exec-plans/completed/consumer-investor-reskin.md`
- Completed style-factor exposure and guardrail plan:
  `docs/exec-plans/completed/factor-exposure-rebalance.md`
- Inactive automated factor-evidence plan: `docs/exec-plans/inactive/factor-automation.md`
- Completed automatic onboarding preparation plan:
  `docs/exec-plans/completed/automatic-analysis-preparation.md`
- Inactive tiered public-source factor plan:
  `docs/exec-plans/inactive/tiered-factor-evidence.md`
- Completed scoped factor-guardrail plan:
  `docs/exec-plans/completed/scoped-factor-guardrails.md`
- Completed historical passive-replica plan:
  `docs/exec-plans/completed/passive-factor-replica.md`
- Completed leveraged passive-comparison plan:
  `docs/exec-plans/completed/leveraged-passive-comparison.md`
- Completed drag-preview, frontier candidate, demo window, what-if mix, and ulcer optimizer plans: `docs/exec-plans/completed/passive-leverage-drag-preview.md`,
  `docs/exec-plans/completed/frontier-candidate-assets.md`, `docs/exec-plans/completed/demo-analysis-window.md`, `docs/exec-plans/completed/what-if-mix.md`, `docs/exec-plans/completed/ulcer-mix-optimizer.md`
- Historical, compliance-retired Codex-led Fidelity import plan:
  `docs/exec-plans/completed/codex-fidelity-import.md`
- Completed Fidelity access compliance-retirement plan:
  `docs/exec-plans/completed/fidelity-access-compliance-retirement.md`
- Current quality assessment: `docs/QUALITY_SCORE.md`
- Harness-engineering mapping: `docs/references/harness-engineering.md`

## Code map

- `packages/analytics/portfolio_analyst/`: deterministic ingestion and analysis
- `services/api/app/`: SQLite repository and HTTP boundary
- `apps/web/`: React dashboard
- `fixtures/`: synthetic, non-customer input files
- `scripts/`: repository and architecture checks
- `tests/`: analytics and boundary tests

Dependency direction is:

`types -> ingest -> analysis -> service -> UI`

Analytics code must not import FastAPI, SQLite, React, or service modules. Parse
untrusted file shapes at the ingestion boundary before analysis.

## Commands

- `make setup`: install Python and web dependencies
- `make dev`: start API and web development servers
- `make test`: run Python and web tests
- `make lint`: run Ruff, TypeScript, ESLint, and repository checks
- `make check`: run the complete local validation harness
- `make build`: build the production web application
- `make performance-docs-media`: capture deterministic synthetic Performance documentation images
- `make crap`: rank complex, under-tested Python and frontend functions

Use the bundled project tools through these commands instead of inventing one-off
commands. If a command is missing, add it to the harness.

## Non-negotiable product rules

- Never infer account performance from current holdings or cost basis.
- Never label Modified Dietz estimates as time-weighted returns.
- Never call proxy risk or factor outputs historical, licensed, or Barra data.
- Never hide missing data, unsupported holdings, solver failures, or exclusions.
- Never collect brokerage passwords, MFA codes, or execute trades.
- Fidelity setup accepts only files the user already possesses and explicitly selects. Never use
  an AI assistant, browser control, session capture, automated download, unofficial API, or
  credential integration to obtain Fidelity account information.
- Any future automated Fidelity integration requires Fidelity's written authorization or an
  approved Fidelity Access integration.
- Raw uploads are parsed in memory and are not persisted by default.
- Customer-like fixtures and demo accounts must be synthetic and visibly illustrative. The only
  observed-data exception is under `services/api/app/data/`; it is outside the code license and
  needs documented upstream rights before further redistribution.
- Exclude infrastructure and implementation jargon from UI and presentation layers. Use
  plain language that helps investors make decisions; retain precise financial-modeling
  terminology when it is necessary for analytical accuracy and transparency.

## Change discipline

- Update the active execution plan when implementation decisions or scope change.
- When an execution plan's acceptance criteria are met, mark it completed, add its completion
  date, move it to `docs/exec-plans/completed/`, and update references in the same change.
- When unfinished plan work is deliberately deferred, mark it inactive, add its inactivation
  date, move it to `docs/exec-plans/inactive/`, and update references in the same change.
- Add tests with behavior changes and boundary parsers.
- Prefer small typed modules and explicit adapters over implicit global behavior.
- Run `make check` before handing work back.
- If documentation and code disagree, fix both in the same change.
