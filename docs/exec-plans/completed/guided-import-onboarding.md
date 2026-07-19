# Guided import onboarding

Status: Completed
Started: 2026-07-18
Completed: 2026-07-18
Archived: 2026-07-19

> Compliance retirement — 2026-07-19: This plan remains an accurate historical record, but the
> guided assistant option and generated setup prompt have since been removed. Manual import of
> files already possessed by the user is now the only supported Fidelity setup path. Any future
> automated Fidelity integration requires Fidelity's written authorization or an approved
> Fidelity Access integration.

## Outcome

Lead new Fidelity account setup with the job the user is trying to complete, not the
name of the tool that performs it. The setup dialog presents `Guided import (AI assistant)`
as the first and default method for a new analysis, keeps Codex desktop as a plainly
disclosed requirement in supporting copy, and describes validation and local storage in
language a self-directed investor can understand without implementation knowledge.

## Scope

- Rename the Codex-led account-setup choice to `Guided import (AI assistant)` and place it
  before the file-import choice.
- Default new analyses to guided import while retaining file import as the default for an
  existing-account update until the guided handoff supports update preflight and apply.
- Replace Codex-, API-, ETL-, normalization-, atomicity-, SQLite-, and revision-oriented
  onboarding copy with task, review, and local-privacy language.
- Rename account-setup entry points so they open the setup workflow rather than promising a
  specific tool before the user chooses a method.
- Preserve the deterministic Codex prompt, analytical methodology labels, evidence gates,
  local-only processing, and explicit investor review requirements.

## Non-goals

- Changing Fidelity ingestion formats, validation behavior, storage, or return methodology
- Removing Codex from the workflow or hiding that Codex desktop is required
- Changing the separate expert `Work in Codex` return-view handoff
- Extending the Codex import harness to update an existing portfolio

## Design direction

- Visual thesis: a calm setup dialog led by `Guided import`, with the underlying assistant
  presented as supporting context rather than the product concept.
- Content plan: setup method, four short collection and review steps, account name, one
  primary action, and a local privacy disclosure.
- Interaction thesis: retain the existing tab transition and clipboard confirmation; add no
  ornamental motion for a hierarchy-and-copy change.

## Milestones

- [x] Make guided import the first and default new-analysis setup method.
- [x] Rewrite guided, manual, readiness, update-preview, and privacy copy in plain language.
- [x] Rename account-setup entry points and update focused behavior tests.
- [x] Update product, design, and owning execution-plan documentation.
- [x] Pass the focused frontend tests and complete local validation harness.

## Acceptance criteria

- A new setup opens on `Guided import (AI assistant)` and does not use Codex as the primary
  label, heading, or call to action.
- Supporting copy says that guided import requires Codex desktop and continues to state that
  the user signs in and never provides a password or verification code to the assistant.
- File import says that the three required pieces are checked together before anything is
  saved, without mentioning the API, atomic writes, normalization, ETL, or SQLite.
- Existing-portfolio setup continues to default to the update-safe file-import path.
- Tests cover the new default, the Codex disclosure, manual fallback, and update-safe default.
- Financial methodology and missing-evidence disclosures remain precise.

## Validation commands

```bash
cd apps/web && pnpm exec vitest run src/components/UploadDialog.test.tsx \
  src/pages/OverviewPage.test.tsx src/pages/PerformancePage.test.tsx
make check
```

## Decision log

- 2026-07-18: Lead with the onboarding job rather than the assistant brand. Use
  `Guided import (AI assistant)` as the primary name and reserve `Codex desktop` for the
  requirement and handoff instructions.
- 2026-07-18: Default only new analyses to guided import. Existing-account updates continue
  to open file import because the guided harness currently creates an import and does not
  participate in the update preflight-and-apply contract.
- 2026-07-18: Keep technical terms that identify an actual Fidelity control or a necessary
  financial concept, but remove internal application architecture from user-facing copy.

## Progress log

- 2026-07-18: Audited the setup dialog, account-setup entry points, frontend tests, design
  direction, product specification, and Fidelity import plan.
- 2026-07-18: Implemented the guided-import default for new analyses, retained file import
  for update-safe existing-account setup, rewrote onboarding and local-privacy copy, and
  renamed Dashboard and Performance setup actions.
- 2026-07-18: Added behavior coverage for the new default, the supporting Codex desktop
  disclosure, the manual fallback, plain-language readiness, and the existing-account
  exception. Focused validation passed 24 tests.
- 2026-07-18: `make check` passed with 259 Python tests, 23 skill tests, 148 frontend tests,
  lint, type, documentation, architecture, API-contract, publication-safety, production-build,
  and real-browser smoke checks.
