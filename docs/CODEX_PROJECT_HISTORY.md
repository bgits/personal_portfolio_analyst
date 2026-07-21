# How Codex was used to build Personal Portfolio Analyst

Reviewed through commit `094247d` on 2026-07-20. The numerical census is intentionally frozen at
that revision so later media and documentation commits do not silently change the historical
account.

## Executive summary

Codex was used as a repository-scoped engineering collaborator across the full life of Personal
Portfolio Analyst. It did much more than generate isolated code. The repository record shows it
helping to establish the product and architecture, turn requests into execution plans, implement
analytics and application features across Python and React, write tests and documentation, run
the validation harness, inspect the application in a real browser, diagnose problems found in
private validation, conduct quality and security reviews, integrate parallel branches, and retire
an earlier feature when the compliance boundary changed.

The human owner remained the product and evidence authority. The owner supplied the initial
research, private validation inputs, design references, provider configuration, feedback, and
approval for consequential choices. Git authorship also remains under Barry Gitarts rather than a
bot identity. The defensible conclusion is therefore not that Codex autonomously authored a fixed
percentage of the project. It is that the project was built through a sustained human–Codex
workflow in which Codex performed a large share of the repository work while the human supplied
intent, evidence, judgment, and approval.

The most important enabling choice was to make the repository itself the durable working memory.
[`AGENTS.md`](../AGENTS.md) maps an agent to narrow sources of truth; the product, architecture,
design, security, and reliability documents own decisions; execution plans preserve scope,
progress, and rationale; and `make check` turns repeated expectations into executable gates. The
repository explicitly describes this as an application of OpenAI's harness-engineering approach
in [`references/harness-engineering.md`](references/harness-engineering.md).

## What was reviewed

This account is reconstructed principally from repository evidence rather than the contents of
chat transcripts. A privacy-minimized census of local Codex session headers was used only to count
substantive sessions and identify their recorded model contexts. The review covered:

- all 119 commits reachable from reviewed commit `094247d`, from 2026-07-13 through 2026-07-20,
  including all eight merge commits;
- all 45 execution plans, totaling 8,467 lines: 41 completed, four deliberately inactive, and no
  active plans at the reviewed revision;
- 175 substantive local Codex sessions associated with the project. Recorded interactive model
  contexts used GPT-5.6 Sol, Terra, or Luna throughout; the census also includes one Codex
  automatic-review context and excludes one empty launcher record with no turn context;
- the current product and engineering sources of truth: [`AGENTS.md`](../AGENTS.md),
  [`README.md`](../README.md), [`ARCHITECTURE.md`](../ARCHITECTURE.md),
  [`product-specs/v1-dashboard.md`](product-specs/v1-dashboard.md), [`DESIGN.md`](DESIGN.md),
  [`SECURITY.md`](SECURITY.md), [`RELIABILITY.md`](RELIABILITY.md),
  [`QUALITY_SCORE.md`](QUALITY_SCORE.md), and [`PLANS.md`](PLANS.md);
- the current analytics, ingestion, FastAPI, SQLite, React, test, fixture, and harness structure;
- representative diffs at the initial build, major feature integrations, quality remediation,
  security hardening, compliance retirement, demo-data bundling, export work, and current tip;
- local Git metadata left by the Codex workflow: 34 task-named `codex/*` branch refs, 35 Codex
  snapshot refs, and 70 turn-diff checkpoint refs.

At the reviewed revision the repository contains 288 tracked files. The full history is one rooted
lineage, not a collection of unrelated generated snapshots. Of the 119 commits, 105 touch project
documentation, 101 touch Python or frontend test files, and 59 touch execution plans. Those counts
fit the plan-and-harness workflow recorded in the plans themselves.

### Limits of the evidence

The repository does not contain the original Codex conversations, local session archive, or a
prompt-to-diff attribution ledger. Commit author fields identify Barry Gitarts, split between two
email addresses, and do not identify which lines were typed by the human or produced through
Codex. Internal Codex refs and the session census are strong evidence of the working environment,
but they are local metadata and may not survive an ordinary clone. Private portfolio inputs, exact
validation results, and the original owner-supplied research are intentionally absent for privacy.
This document therefore describes the observable workflow and outcomes without inventing an
authorship percentage or reconstructing unseen prompts.

## The division of labor

| Human owner | Codex engineering collaborator |
| --- | --- |
| Defined the investor problem and supplied the initial implementation guide | Converted the goal into repository-owned product, architecture, design, security, and reliability contracts |
| Supplied private validation evidence, a Tiingo key, reference designs, and feedback without committing sensitive values | Inspected private evidence through privacy-minimized workflows, implemented deterministic adapters, and kept exact values outside Git |
| Made product and external-data decisions, including history preservation and demo-data approval | Proposed options, recorded decisions and non-goals, implemented the selected path, and updated affected documents |
| Tested branches against private local state and reported visual or interaction defects | Reproduced defects, reopened plans, added regressions, and re-ran browser and repository checks |
| Retained final authority over compliance, publication, and what assumptions to apply | Conducted audits, built mechanical checks, and removed an earlier Codex-assisted Fidelity workflow when it no longer met the approved boundary |
| Reviews and explicitly applies any return assumptions prepared through the product's Codex handoff | May prepare a temporary return-view CSV, but cannot invent, approve, persist, or apply the assumptions |

This division matches the tenth core belief in
[`design-docs/core-beliefs.md`](design-docs/core-beliefs.md): human attention is reserved for
product judgment and external-data decisions.

## The agent-first development loop

The working pattern is visible repeatedly in the execution-plan progress logs:

```mermaid
flowchart LR
    H["Human goal, evidence, or feedback"] --> M["AGENTS.md and narrow source of truth"]
    M --> P["Execution plan: outcome, gates, decisions"]
    P --> I["Typed implementation across analytics, service, and UI"]
    I --> T["Focused tests and make check"]
    T --> B["Browser or privacy-safe local validation"]
    B --> R["Review, correction, and regression"]
    R --> D["Update docs, plan status, and durable checks"]
    D --> C["Commit or merge tested work"]
    R --> I
```

### 1. Start with a repository map

The first commit created not only runnable code but also `AGENTS.md`, architecture, product,
design, reliability, documentation checks, a Makefile, CI, and synthetic fixtures. This made
future Codex work navigable from files instead of relying on conversational memory. The current
dependency direction—`types -> ingest -> analysis -> service -> UI`—is both documented and
checked by `scripts/check_architecture.py`.

The repository map stayed compact while deeper decisions accumulated in focused documents. That
choice allowed Codex to open the smallest relevant source of truth rather than re-derive the
whole system for every task.

### 2. Plan consequential work before or alongside implementation

Complex changes were captured as execution plans with an outcome, non-goals, evidence and
constraints, milestones, acceptance criteria, decision log, progress log, validation commands,
and remaining external inputs. [`PLANS.md`](PLANS.md) eventually made that lifecycle mechanical:
a finished plan must move to `completed/`, intentionally deferred work must move to `inactive/`,
and `make lint` rejects inconsistent states or stale references.

The plans were working records, not static specifications. They show Codex revisiting decisions
after visual review, private validation, provider quotas, integration conflicts, and compliance
changes. For example, metric-row dragging was reopened multiple times after real interaction
exposed release and performance defects, automatic preparation was reopened after a quota-limited
security-history pass was dropped, and the publication plan was revised when the owner chose to
preserve useful Git history.

### 3. Implement vertically across the stack

Codex work routinely crossed all five architectural layers while keeping calculations in typed,
deterministic Python modules:

- ingestion parsers for Fidelity positions, activity, balance history, monthly history, reviewed
  flows, normalized factors, public factor returns, and market prices;
- analytics for concentration, covariance, risk contribution, stress, Modified Dietz returns,
  benchmark comparison, tear-sheet statistics, constrained optimization, factors, passive
  replication, efficient frontiers, Black-Litterman views, and leverage scenarios;
- a local FastAPI and SQLite boundary with migrations, transactions, durable jobs, caching,
  snapshot fingerprints, revisions, exports, and temporary handoffs;
- a React dashboard with route-level workspaces, accessible controls, responsive and print
  layouts, and browser-local presentation state;
- tests, fixtures, documentation, CI, architecture checks, publication/compliance checks, API
  contract verification, CRAP analysis, and a real-browser smoke test.

The initial root commit alone changed 66 files and added 9,134 lines, creating the complete
Python/FastAPI/SQLite/React skeleton plus its documentation and harness. Later work was generally
split into narrower feature or refinement commits and merged from task-scoped branches.

### 4. Turn claims into gates

Financial software makes plausible-looking mistakes especially dangerous. Codex was constrained
by rules that refuse to infer performance from current holdings, refuse to call Modified Dietz
time-weighted return, reject non-finite evidence, disclose exclusions and solver failures, and
keep provider-backed or proxy evidence distinctly labeled. These rules appear in the repository
map, product spec, reliability contract, typed models, tests, and UI copy.

The validation harness grew with the application. The first V1 progress log records 17 Python and
two frontend tests. The code-quality remediation later ran 246 Python tests, 23 repository-skill
checks, 115 frontend tests, contract and architecture checks, a production build, publication
safety, and browser smoke. The latest full check recorded in the plans ran 294 Python and 161
frontend tests, along with lint, typing, documentation lifecycle, architecture, API-contract,
publication-safety, production-build, and browser validation.

The full `make check` rerun for this history passed with 303 Python tests, 177 frontend tests, the
production build, and the real-browser dashboard smoke in addition to every repository check.

The repeated instruction was not merely “run tests.” When a new class of mistake appeared, Codex
encoded it as a parser rejection, unit/integration test, documentation rule, architecture check,
or repository scan. Examples include spreadsheet-formula neutralization, stale worker fencing,
OpenAPI transport fingerprints, Fidelity-access compliance scanning, private-path rejection, and
execution-plan lifecycle validation.

### 5. Validate the actual interface

Plan logs repeatedly record browser validation at desktop, narrow mobile, reduced-motion, print,
keyboard, focus, overflow, and console states. Some tests used deterministic synthetic data;
others used copied private databases with provider access disabled so the real application state
could be exercised without copying personal values into Git.

This mattered because user feedback found issues that ordinary unit tests did not: dragged rows
could remain floating when released outside the reordered source, Recharts panels rerendered
during every drag frame, a capped risk matrix looked like the entire model, a poster-like typeface
was too heavy, and provider quota pauses could lose visible progress. Codex used those findings to
change code, tests, design documentation, and plan logs together.

### 6. Use Git branches and worktrees for bounded tasks

The local repository retains task branches such as `codex/risk-page-v2`,
`codex/add-efficient-frontier-plot`, `codex/assess-code-quality-and-architecture`,
`codex/retire-ai-fidelity-import-workflows`, and `codex/verify-demo-account-data`. The history has
eight merges that integrate functional, presentation, quality, language, navigation, security,
and demo work. The security-cleanup plan explicitly required implementation and validation in a
Codex worktree before promotion to local `main`.

This provided a recoverable boundary for large changes and let the owner validate a branch against
private local state before promotion. Merge conflicts and follow-up integration commits are
preserved rather than flattened away, which makes the history look like an engineering process
instead of a single generated code drop.

## Chronological reconstruction

### July 13: bootstrap the product and its harness — 9 commits

Codex helped take the repository from Git metadata and owner-supplied research to a runnable
upload-first MVP. Commit `aff5241` established the React/Vite client, FastAPI service, SQLite
repository, deterministic analytics package, synthetic fixtures, CI, Make targets, architecture,
product/design/reliability documents, and agent map.

The same day added temporary repository skills for extracting Fidelity balance and cash-flow
history, documented why available activity and balance exports were insufficient for exact daily
performance, implemented a gated daily account-return ETL, validated it against private evidence,
and added a Codex-led Fidelity setup path. Even at this early stage, unresolved flows blocked
output and daily flow handling was labeled as a Modified Dietz estimate rather than exact TWR.

### July 14: make performance, benchmark, risk, factors, and design decision-ready — 21 commits

The Fidelity workflow was iterated into a three-part evidence contract with BalanceHistory JSON,
multi-file positions, activity review, drag-and-drop, explicit mappings, and in-memory parsing.
Codex then built the daily strategy tear sheet, disclosed the fixed 4% risk-free assumption, added
a server-side Tiingo benchmark and relative analytics, hardened dashboard projection, and added the
active-versus-passive product north star to `AGENTS.md`.

In parallel, the product gained factor-exposure ingestion and guardrails, active-return analysis,
risk interpretation, a proxy matrix, historical covariance, tooltips, and several iterations of
the investor-facing hierarchy. Supplied QuantStats and designer references were treated as layout
and information-hierarchy inputs, while unsupported metrics and claims remained gated.

### July 15: deepen interaction, factor evidence, passive comparison, and risk exploration — 22 commits

Performance gained fuzzy metric discovery, pinning, accessible chip and table-row reordering,
pointer overlays, keyboard parity, responsive behavior, and a later render-boundary optimization.
Risk gained resumable history acquisition and a searchable, virtualized full-universe matrix.

The factor and passive-analysis branches introduced public-source factor evidence, scoped
guardrails, a governed ETF-proxy passive replica with chronological holdout, quota-aware cached
acquisition, passive-replica metrics, and replica-aware volatility matching. Functional and
presentation branches were then merged. Work on the historical frontier also established the
risk/return map later refined on July 16.

### July 16: add historical allocation research, Codex handoff, security hardening, and revisions — 15 commits

Rebalance gained feasible portfolios, a constrained efficient frontier, risk-parity, complete
allocation drill-down, and a typed near-history exception. User-authored Black-Litterman views
were first implemented as a separate mode, then integrated into Maximum Sharpe with a debounced
posterior frontier and an opt-in historical comparison.

Commit `83284e5` added the current Codex-assisted return-view workflow: export/import CSV plus a
temporary, token-scoped Codex handoff that returns a draft for explicit review. The day also added
the pre-publication security plan and implementation, local Host/Origin controls, publication and
private-path checks, spreadsheet-safe exports, portfolio revision/update work, canonical routes,
browser-local presentation persistence, and always-visible performance diagnostics.

### July 17: audit quality, refine the investor experience, and strengthen the harness — 19 commits

Codex rewrote the README around the investor decision, moved passive comparison out of Factors,
iterated heavily on factor language and presentation, made factor compilation resumable under
provider quotas, and made synthetic demo evidence explicit throughout Rebalance.

The repository added cross-language CRAP complexity and coverage analysis. A subsequent
repository-wide SOLID, DDD, analytics, persistence, frontend, churn, test, and documentation
review reproduced real correctness problems and produced the 14-milestone
[`code-quality-remediation.md`](exec-plans/completed/code-quality-remediation.md). The remediation
added finite-value boundaries, coherent transactions, live-lease fencing, atomic temporary
handoffs, isolated app construction, numbered migrations, versioned stored payloads, bounded
contexts, runtime transport validation, route chunks, style ownership, stronger architecture
rules, targeted typing, and a real-browser smoke path.

### July 18: automate preparation and simplify the product language — 15 commits

Accepted imports and updates began starting benchmark, security-history, factor, and passive
preparation automatically. Codex added a quota-aware preparation projection, then reopened the
work after live validation exposed a dropped rate-limited child. The fix introduced durable
security-history jobs, symbol checkpoints, restart-safe resume, reusable price ranges, and clearer
waiting versus ineligible states.

Other tasks removed redundant capability and methodology panels, simplified investor-facing
language, clarified navigation, added benchmark-relative stress, refreshed the README, created a
complete demo benchmark path, and installed Playwright CLI for CI browser checks. The Fidelity
onboarding language was briefly reframed as a generic assistant-led import, a decision superseded
the next day.

### July 19: make demos complete, archive plan state, and retire authenticated Fidelity assistance — 9 commits

The application added historical demo preparation, an automatically fitted demo passive replica,
a second high-return/lower-Sharpe teaching scenario, and an accessible portfolio picker. Finished
plans were moved from `active/` to `completed/`; four plans with genuine external gates were moved
to `inactive/` rather than being mislabeled complete.

Most importantly, the project audited Fidelity's updated terms and removed every supported flow
that used an AI assistant, session control, third-party tooling, or repository skills to obtain
data from an authenticated Fidelity context. Commit `4313559` deleted the three Fidelity browser
skills, the Codex import CLI and API path, and the guided UI; retained the deterministic manual
parsers; restored the user-owned BalanceHistory paste after catching a regression; and added a
repository compliance checker. The historical plans were retained with retirement notices so the
project record stayed honest.

The same day replaced runtime synthetic demo paths with a narrow, attributed, versioned bundle of
observed market and public factor returns. Startup can now reconstruct both hypothetical demos and
their passive comparisons without credentials or network access.

### July 20: finish portability, schema resilience, passive-leverage analysis, and polish — 9 commits

Codex added a request-scoped leveraged passive comparison, volatility matching, financing drag,
and a chart-only drag preview whose server result remains authoritative. Follow-up commits moved
the ready-state action to the top of Passive comparison, clarified borrowing labels, and improved
the interaction.

The product gained revision-aware export packages containing deterministic, focused CSVs with
explicit unavailable states and privacy/formula guards. Fidelity parsing was consolidated around
a case-, separator-, and order-independent schema resolver that rejects ambiguity and semantic
drift. The final commits added directional performance tones and analytic gradients for the
maximum-Sharpe solver, each with regression coverage.

## Codex as part of the product, not just the build process

The repository contains two very different product integrations, and conflating them would give a
misleading account.

### Retired: Codex-led Fidelity collection

The original [`codex-fidelity-import.md`](exec-plans/completed/codex-fidelity-import.md) made
Codex a private extraction and ETL engine. It used repository skills, a generated prompt, a local
CLI/API handoff, and an authenticated Fidelity browser session. The workflow evolved from
Codex-first to manual-first, briefly returned as a generic “guided import,” and was completely
retired on July 19 by
[`fidelity-access-compliance-retirement.md`](exec-plans/completed/fidelity-access-compliance-retirement.md).

The current application accepts only JSON and files the user already possesses and explicitly
selects. `make fidelity-access-check` mechanically rejects reintroduction of the retired access
patterns. This is an important example of Codex being used to audit and remove a feature it had
helped build when external compliance evidence changed.

### Current: review-before-apply return-view assistance

The current [`codex-return-view-handoff.md`](exec-plans/completed/codex-return-view-handoff.md)
supports a much narrower use. From the Black-Litterman editor, an investor can export a return-view
worksheet, import one, or create a temporary local Codex handoff. The handoff uses an owner-only,
two-hour working directory, a scoped token digest, loopback origin checks, atomic publication, and
expiry cleanup. The prompt explicitly tells Codex not to invent expected returns.

Codex can help research or structure the worksheet, but the result comes back only as “Codex
draft ready.” The investor must review and click Apply before analytics runs. Views and results
are not stored in SQLite, sent to a market-data provider, or allowed to alter the historical
evidence. Unlike the retired Fidelity flow, this does not access a brokerage session or obtain
account data.

## What the execution plans collectively show

The plan set documents several recurring modes of Codex use:

- **Initial construction:** build a complete but bounded vertical slice, including repository
  navigation and validation from the first commit.
- **Research translation:** turn owner-supplied methodology, design references, public factor
  sources, and provider behavior into explicit typed contracts without copying private source
  material into Git.
- **Feature engineering:** implement analytics, persistence, API, and UI together while keeping
  evidence and solver gates visible.
- **Design iteration:** translate references, then adjust typography, hierarchy, interaction,
  accessibility, mobile, print, and language after browser and human review.
- **Operational engineering:** handle quotas, restarts, caches, leases, background work, schema
  migrations, immutable revisions, and exact export lineage.
- **Diagnosis and remediation:** audit the existing code, reproduce defects, prioritize by risk,
  land compatibility-preserving refactors, and expand the harness.
- **Security and compliance:** keep private inputs out of Git, harden local-service boundaries,
  preserve recoverability, enforce publication safety, and retire disallowed data-access paths.
- **Documentation stewardship:** keep code, product claims, source-of-truth documents, plan
  status, and public-facing copy synchronized.

The four inactive plans are also evidence of restraint. The V1 plan is inactive because real
export validation remains external; factor automation and tiered factor evidence retain provider,
licensing, fundamentals, fund look-through, and completion-sleeve gates; and the publication plan
retains history-rewrite and external publication approvals. Codex did not mark these external
requirements complete merely because most local implementation existed.

## Plan census

Every execution plan present at the reviewed revision is accounted for below.

### Foundation, ingestion, and portfolio lifecycle

- [`v1-mvp.md`](exec-plans/inactive/v1-mvp.md) — **Inactive:** implemented upload-first product;
  real-export validation remains external.
- [`daily-return-etl.md`](exec-plans/completed/daily-return-etl.md) — **Completed:** gated daily
  value and reviewed-flow ETL with Modified Dietz labeling.
- [`codex-fidelity-import.md`](exec-plans/completed/codex-fidelity-import.md) — **Completed,
  historically retired:** Codex-led Fidelity setup and local handoff.
- [`guided-import-onboarding.md`](exec-plans/completed/guided-import-onboarding.md) — **Completed,
  historically retired:** job-first assistant onboarding language.
- [`fidelity-access-compliance-retirement.md`](exec-plans/completed/fidelity-access-compliance-retirement.md)
  — **Completed:** manual-only Fidelity boundary and regression enforcement.
- [`fidelity-import-schema-resilience.md`](exec-plans/completed/fidelity-import-schema-resilience.md)
  — **Completed:** presentation-drift tolerance with ambiguity rejection.
- [`longitudinal-portfolio-updates.md`](exec-plans/completed/longitudinal-portfolio-updates.md) —
  **Completed:** stable portfolio IDs, preflight, immutable revisions, and exact decision reuse.
- [`portfolio-export-package.md`](exec-plans/completed/portfolio-export-package.md) — **Completed:**
  revision-aware CSV and ZIP analytical exports.

### Performance, benchmark, product, and navigation

- [`strategy-tear-sheet.md`](exec-plans/completed/strategy-tear-sheet.md) — **Completed:** complete
  daily performance report from reviewed evidence.
- [`tiingo-benchmarks.md`](exec-plans/completed/tiingo-benchmarks.md) — **Completed:** configured,
  cached, aligned benchmark evidence.
- [`quantstats-comparison-parity.md`](exec-plans/completed/quantstats-comparison-parity.md) —
  **Completed:** paired benchmark report structure and supported diagnostics.
- [`consumer-investor-reskin.md`](exec-plans/completed/consumer-investor-reskin.md) — **Completed:**
  active-versus-passive hierarchy and readable visual system.
- [`designer-reference-redesign.md`](exec-plans/completed/designer-reference-redesign.md) —
  **Completed:** reference-led shell and decision summary.
- [`dashboard-decision-first-metrics-workspace.md`](exec-plans/completed/dashboard-decision-first-metrics-workspace.md)
  — **Completed:** Dashboard decision surface and detailed Performance workspace.
- [`performance-metric-view-filters.md`](exec-plans/completed/performance-metric-view-filters.md) —
  **Completed:** fuzzy discovery and accessible, reorderable custom metric views.
- [`route-navigation-and-persistence.md`](exec-plans/completed/route-navigation-and-persistence.md)
  — **Completed:** canonical routes, deep links, and bounded browser-local state.
- [`investor-first-readme.md`](exec-plans/completed/investor-first-readme.md) — **Completed:**
  decision-first repository landing page and documentation split.
- [`readme-publication-refresh.md`](exec-plans/completed/readme-publication-refresh.md) —
  **Completed:** concise product promise and publication hierarchy.
- [`investor-language-accessibility.md`](exec-plans/completed/investor-language-accessibility.md)
  — **Completed:** plain first-read language with technical disclosures retained.
- [`navigation-clarity.md`](exec-plans/completed/navigation-clarity.md) — **Completed:** predictable
  destination labels and Performance section index.

### Risk and allocation research

- [`risk-page-v2.md`](exec-plans/completed/risk-page-v2.md) — **Completed:** risk interpretation,
  evidence, and deterministic position shocks.
- [`risk-matrix.md`](exec-plans/completed/risk-matrix.md) — **Completed:** compact and full-universe
  correlation/covariance inspection.
- [`historical-security-risk.md`](exec-plans/completed/historical-security-risk.md) — **Completed:**
  cache-backed Ledoit-Wolf historical covariance with proxy fallback.
- [`benchmark-stress.md`](exec-plans/completed/benchmark-stress.md) — **Completed:** request-scoped
  benchmark-decline sensitivity from holding betas.
- [`efficient-frontier-rebalance.md`](exec-plans/completed/efficient-frontier-rebalance.md) —
  **Completed:** governed historical frontier, feasible mixes, presets, and allocation ledger.
- [`black-litterman-rebalance.md`](exec-plans/completed/black-litterman-rebalance.md) — **Completed,
  superseded:** standalone absolute return-view workflow.
- [`black-litterman-frontier-integration.md`](exec-plans/completed/black-litterman-frontier-integration.md)
  — **Completed:** return views integrated into Maximum Sharpe and the posterior frontier.
- [`codex-return-view-handoff.md`](exec-plans/completed/codex-return-view-handoff.md) — **Completed:**
  CSV portability and temporary review-before-apply Codex drafts.

### Factors, passive comparison, and automatic preparation

- [`factor-exposure-rebalance.md`](exec-plans/completed/factor-exposure-rebalance.md) — **Completed:**
  normalized style evidence, exposures, and constrained guardrails.
- [`factor-automation.md`](exec-plans/inactive/factor-automation.md) — **Inactive:** local lifecycle
  complete; governed provider, licensing, and completion sleeves deferred.
- [`tiered-factor-evidence.md`](exec-plans/inactive/tiered-factor-evidence.md) — **Inactive:** public
  vertical slice complete; governed direct-source adapters deferred.
- [`scoped-factor-guardrails.md`](exec-plans/completed/scoped-factor-guardrails.md) — **Completed:**
  scenarios limited to fully evidenced factors and approved destinations.
- [`passive-factor-replica.md`](exec-plans/completed/passive-factor-replica.md) — **Completed:**
  governed ETF-proxy fit with frozen weights and chronological holdout.
- [`tiingo-quota-resilience.md`](exec-plans/completed/tiingo-quota-resilience.md) — **Completed:**
  shared quota ledger and resumable passive acquisition.
- [`factor-compilation-quota-resume.md`](exec-plans/completed/factor-compilation-quota-resume.md)
  — **Completed:** checkpointed, self-resuming factor generation.
- [`automatic-analysis-preparation.md`](exec-plans/completed/automatic-analysis-preparation.md)
  — **Completed:** import-triggered, globally visible, durable preparation.
- [`leveraged-passive-comparison.md`](exec-plans/completed/leveraged-passive-comparison.md) —
  **Completed:** risk-scaled ETF or replica scenarios with financing assumptions.
- [`passive-leverage-drag-preview.md`](exec-plans/completed/passive-leverage-drag-preview.md) —
  **Completed:** immediate chart feedback with authoritative server reconciliation.

### Demo, quality, security, and publication

- [`demo-rebalance-frontier.md`](exec-plans/completed/demo-rebalance-frontier.md) — **Completed:**
  complete governed Rebalance path for the illustrative demo.
- [`historical-demo-market-data.md`](exec-plans/completed/historical-demo-market-data.md) —
  **Completed:** coherent observed-price hypothetical demo scenario.
- [`demo-passive-replica.md`](exec-plans/completed/demo-passive-replica.md) — **Completed:** local,
  automatically prepared demo passive replica.
- [`high-return-low-sharpe-demo.md`](exec-plans/completed/high-return-low-sharpe-demo.md) —
  **Completed:** teaching scenario where absolute and risk-adjusted results disagree.
- [`bundled-demo-history.md`](exec-plans/completed/bundled-demo-history.md) — **Completed:** narrow,
  attributed, versioned offline demo return snapshots.
- [`code-quality-remediation.md`](exec-plans/completed/code-quality-remediation.md) — **Completed:**
  correctness, bounded contexts, migrations, contracts, and harness strengthening.
- [`pre-publication-security-cleanup.md`](exec-plans/inactive/pre-publication-security-cleanup.md)
  — **Inactive:** local hardening complete; history rewrite and publication handoff deferred.

## Overall assessment

Personal Portfolio Analyst is best understood as a product built with Codex through an explicit
engineering harness, not as a one-shot AI-generated application. The repository shows rapid
implementation, but it also shows planning, typed boundaries, repeated testing, human feedback,
private-data discipline, branch integration, refactoring, and the willingness to reverse an
earlier design when compliance evidence changed.

The lasting contribution of Codex is therefore both the application and the system that makes the
application changeable: a navigable knowledge hierarchy, versioned decisions, deterministic
analytics, visible evidence gates, synthetic regression fixtures, executable repository rules,
and a test-and-browser loop that converts corrections into durable project memory.
