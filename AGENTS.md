# Repository map

This repository is optimized for agent legibility. Start here, then open only the
source-of-truth document needed for the task.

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
- Pre-publication security cleanup plan:
  `docs/exec-plans/active/pre-publication-security-cleanup.md`
- Reliability and analytical guardrails: `docs/RELIABILITY.md`
- Fidelity data import guide: `docs/fidelity-import.md`
- Current implementation plan: `docs/exec-plans/active/v1-mvp.md`
- Historical market-data demo plan: `docs/exec-plans/active/historical-demo-market-data.md`
- Completed code-quality remediation plan: `docs/exec-plans/completed/code-quality-remediation.md`
- Longitudinal update plan: `docs/exec-plans/active/longitudinal-portfolio-updates.md`
- Consumer-investor reskin plan: `docs/exec-plans/active/consumer-investor-reskin.md`
- Style-factor exposure and guardrail plan: `docs/exec-plans/active/factor-exposure-rebalance.md`
- Automated factor-evidence plan: `docs/exec-plans/active/factor-automation.md`
- Automatic onboarding preparation plan:
  `docs/exec-plans/active/automatic-analysis-preparation.md`
- Tiered public-source factor plan: `docs/exec-plans/active/tiered-factor-evidence.md`
- Scoped factor-guardrail plan: `docs/exec-plans/active/scoped-factor-guardrails.md`
- Historical passive-replica plan: `docs/exec-plans/active/passive-factor-replica.md`
- Codex-led Fidelity import plan: `docs/exec-plans/active/codex-fidelity-import.md`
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
- `make codex-import`: attach Codex-prepared Fidelity evidence to the local dashboard
- `make test`: run Python and web tests
- `make lint`: run Ruff, TypeScript, ESLint, and repository checks
- `make check`: run the complete local validation harness
- `make build`: build the production web application
- `make crap`: rank complex, under-tested Python and frontend functions

Use the bundled project tools through these commands instead of inventing one-off
commands. If a command is missing, add it to the harness.

## Non-negotiable product rules

- Never infer account performance from current holdings or cost basis.
- Never label Modified Dietz estimates as time-weighted returns.
- Never call proxy risk or factor outputs historical, licensed, or Barra data.
- Never hide missing data, unsupported holdings, solver failures, or exclusions.
- Never collect brokerage passwords, MFA codes, or execute trades.
- Raw uploads are parsed in memory and are not persisted by default.
- Sample data must be synthetic and visibly labeled as illustrative.
- Exclude infrastructure and implementation jargon from UI and presentation layers. Use
  plain language that helps investors make decisions; retain precise financial-modeling
  terminology when it is necessary for analytical accuracy and transparency.

## Change discipline

- Update the active execution plan when implementation decisions or scope change.
- Add tests with behavior changes and boundary parsers.
- Prefer small typed modules and explicit adapters over implicit global behavior.
- Run `make check` before handing work back.
- If documentation and code disagree, fix both in the same change.
