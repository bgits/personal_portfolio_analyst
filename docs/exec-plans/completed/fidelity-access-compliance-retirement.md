# Fidelity authenticated-access compliance retirement

Status: Completed
Started: 2026-07-19
Completed: 2026-07-19

## Outcome

Retire every supported workflow that uses an AI assistant, browser control, developer tools,
or another third-party tool to access an authenticated Fidelity session. Keep a manual-only,
user-initiated import that validates inputs already in the user's possession without
changing the local analytics, cash-flow review, privacy, or synthetic-demo boundaries.

## Non-goals

- Adding a replacement scraper, browser extension, unofficial API, or credential integration
- Changing unrelated market-data, factor-provider, or Codex return-view workflows
- Rewriting completed plans to conceal the retired implementation history
- Weakening return-evidence, cash-flow-review, or raw-upload retention safeguards

## Evidence and constraints

- Fidelity's Terms of Use, updated July 1, 2026, prohibit third-party access tools that
  automate or assist obtaining, downloading, transferring, or transmitting Fidelity account
  information unless Fidelity expressly approves, authorizes, or provides them.
- The retired setup dialog offered a generated Codex prompt and instructed users to obtain an
  internal response through browser developer tools.
- Three retired repository skills instructed agents to control an authenticated Fidelity tab.
- The reviewed-evidence service supports deterministic BalanceHistory JSON and normalized
  `date,account_value` CSV parsing, positions parsing, conservative activity normalization, and
  local cash-flow review.
- Future automated Fidelity access requires Fidelity's written authorization or an approved
  Fidelity Access integration.

## Milestones

- [x] Make user-supplied local inputs the only account setup and update path.
- [x] Remove the Codex setup prompt, endpoint, CLI harness, and repository browser skills.
- [x] Update current architecture, product, design, security, reliability, import, and
  operations documentation while retaining historical plans with retirement notes.
- [x] Add a repository compliance check and focused regression tests.
- [x] Run `make check` and resolve every failure.

## Acceptance criteria

- [x] The application presents no guided or AI-assisted Fidelity access option or prompt.
- [x] Manual BalanceHistory JSON paste plus positions and activity/cash-flow file import remains
  usable.
- [x] No active repository skill or current documentation instructs authenticated Fidelity
  browser automation, developer-tools capture, HAR capture, or internal-endpoint access.
- [x] The repository harness rejects reintroduction of the retired access workflows.
- [x] Current documentation states the written-authorization or approved-Fidelity-Access gate.
- [x] Local analytics, privacy safeguards, cash-flow review, and synthetic demo remain intact.
- [x] `make check` passes.

## Progress log

- 2026-07-19: Inspected the setup UI, API transports, Codex CLI, three repository Fidelity
  skills, current and historical documentation, execution-plan lifecycle, Make targets,
  repository checks, and focused frontend/API/parser tests before editing.
- 2026-07-19: Confirmed that the deterministic reviewed-evidence boundary can use a local
  `date,account_value` CSV without any Fidelity session access.
- 2026-07-19: Replaced the setup method selector and response paste with one manual three-file
  workflow; updated create and update transports to require the user-selected account-values
  CSV.
- 2026-07-19: Removed the assistant import API, CLI harness, generated prompt, and all three
  repository Fidelity browser skills while retaining the typed offline analytics parsers and
  synthetic tests.
- 2026-07-19: Added current compliance documentation, historical-plan retirement notes, and a
  harness check with positive rejection tests and a repository-wide regression.
- 2026-07-19: `make check` passed with 277 Python tests, 160 frontend tests, lint, type,
  documentation, architecture, API-contract, style, compliance, publication, production-build,
  and real-browser smoke validation.
- 2026-07-19 follow-up: Restored the manual BalanceHistory response textarea and deterministic
  parser transport after identifying the account-values CSV requirement as a regression. The
  response must already be in the user's possession; current UI and documentation provide no
  browser-capture, internal-endpoint, or automated-acquisition instructions.

## Decision log

- 2026-07-19: Replace the pasted internal-response input with a user-selected normalized daily
  account-values CSV so all three required inputs cross the same manual file boundary.
- 2026-07-19: Remove the Codex-specific API and CLI rather than rename them; the manual endpoint
  owns the supported reviewed-evidence workflow.
- 2026-07-19: Exclude completed and inactive execution plans from the active compliance scan so
  historical records remain accurate while current surfaces fail closed.
- 2026-07-19 follow-up: Supersede the normalized-CSV-only setup decision with the original
  manual BalanceHistory JSON paste for the daily-value leg. This does not restore assistant,
  browser-control, or authenticated-session acquisition support.

## Validation commands

```bash
pnpm --dir apps/web test -- --run src/components/UploadDialog.test.tsx
uv run pytest tests/test_api.py tests/test_fidelity_access_compliance.py
make check
```

## Remaining external inputs

- None for the retirement. Any future automated Fidelity integration is blocked pending
  Fidelity's written authorization or an approved Fidelity Access integration.
