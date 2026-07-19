# Codex-led Fidelity account setup

Status: Completed
Started: 2026-07-13
Completed: 2026-07-14
Archived: 2026-07-19

> Compliance retirement — 2026-07-19: This plan records the implementation that existed at
> completion. Its authenticated-session collection workflow, repository skills, generated prompt,
> API route, and CLI harness have since been removed and are no longer supported. Manual import of
> files already possessed by the user remains supported. Any future automated Fidelity integration
> requires Fidelity's written authorization or an approved Fidelity Access integration.

## Outcome

Make Codex the private Fidelity extraction and ETL engine while keeping Portfolio
Analyst's local web application as the durable review and analysis workspace. A user
can ask Codex to collect current positions, daily account values, and complete activity
coverage, resolve every external-flow review candidate, and attach one validated daily
return series to the local dashboard.

## Non-goals

- Collecting Fidelity credentials, MFA codes, cookies, request headers, or account IDs
- Treating current positions, cost basis, or unadjusted balance changes as returns
- Allowing the browser application to automate a signed-in brokerage session directly
- Sending transaction descriptions, holdings, balances, or cash-flow amounts through
  Codex diagnostics
- Calling date-only flow-adjusted returns exact TWR
- Public multi-user hosting, brokerage mutations, or trade execution

## Evidence and constraints

- The positions leg is a current Fidelity Portfolio Positions CSV parsed at the existing
  typed ingestion boundary.
- The daily value leg is the account-neutral output from `$fidelity-balance-history`.
- The flow leg is the privacy-minimized output from `$fidelity-cash-flow-history`.
- Raw files stay outside the repository with owner-only permissions. The API parses them
  in memory and persists only normalized holdings and the validated derived return series.
- A missing review attestation, any `needs_review` row, a date gap, or an unmapped flow
  blocks the Codex import atomically.
- The browser cannot invoke repository skills itself. The web setup dialog therefore
  produces a deterministic Codex prompt; Codex completes the workflow through the local
  harness and API.

## Architecture

```text
Authenticated Fidelity tab
  -> fidelity-positions-export
  -> fidelity-balance-history
  -> fidelity-cash-flow-history
  -> review and reconciliation
  -> make codex-import
  -> local FastAPI typed boundaries
  -> normalized SQLite records
  -> web dashboard
```

## Milestones

- [x] Add and validate the `fidelity-positions-export` skill with privacy-minimized
  diagnostics and an observed UI reference.
- [x] Add a guarded `make codex-import` entrypoint and a local API endpoint accepting the
  three validated CSV legs plus an explicit flow-review attestation.
- [x] Persist the validated daily return series and project it through the dashboard API.
- [x] Lead new analyses with `Guided import (AI assistant)` while retaining manual
  BalanceHistory paste plus two-file upload as `Import files yourself` and as the safe
  default for existing-account updates.
- [x] Add accessible, skill-aligned acquisition help for all three manual evidence inputs.
- [x] Support multi-select browsing, multi-file drag-and-drop, and individual removal for
  both manual CSV collections.
- [x] Normalize raw Fidelity Activity exports through the local API, preview ambiguous
  candidates without source descriptions, and require explicit boundary classifications.
- [x] Render daily return evidence, methodology, coverage, volatility, and drawdown in the
  Performance and Data & Methodology views.
- [x] Add synthetic skill, API, repository, analytics, and frontend coverage.
- [x] Run `make check` and browser-validate the setup and daily-performance states.

## Acceptance criteria

- The positions skill never requests or records credentials, account identifiers, or
  portfolio values in diagnostics.
- The Codex import rejects non-CSV inputs. The manual import rejects malformed or
  unrecognized BalanceHistory JSON. Both reject missing review confirmation, unresolved
  flows, invalid values, gaps, and unmapped flows without creating a portfolio.
- A successful Codex import stores normalized holdings and a complete daily return series,
  but no raw upload, source transaction description, or account identifier.
- The dashboard distinguishes cash-flow-reviewed daily valuation returns from daily
  Modified Dietz estimates and never labels either as verified TWR.
- The account setup dialog defaults new analyses to guided import and names Codex desktop
  only in supporting requirement and handoff copy. `Import files yourself` starts with pasted
  BalanceHistory response JSON, followed by positions and raw Activity or reviewed cash-flow
  CSV collections. Raw activity is conservatively normalized and every
  ambiguous candidate is explicitly classified before coverage can be confirmed. Both CSV
  cards accept multiple files through browsing or desktop drop,
  show every selected filename, allow individual removal, and reject non-CSV files inline.
  Each input exposes hover and keyboard-focus guidance for obtaining the matching evidence
  from Fidelity. Guided import retains its evidence steps and copyable deterministic prompt.
  Existing-account updates default to file import because the guided harness does not yet
  support the update preflight-and-apply contract.
- All committed financial data is synthetic and `make check` passes.

## Decision log

- 2026-07-13: Keep the React/FastAPI application rather than creating a new desktop shell.
- 2026-07-13: Use repo-scoped Codex skills plus a local HTTP handoff before packaging a
  distributable plugin.
- 2026-07-13: Let the API recalculate daily returns from account values and reviewed flows
  instead of trusting a precomputed return CSV.
- 2026-07-13: Keep detailed cash-flow review outside the model conversation; Codex emits
  only privacy-minimized counts, date ranges, issue codes, and readiness status.
- 2026-07-13: Persist normalized daily return points because they are required to render
  the local dashboard; never persist raw Fidelity uploads.
- 2026-07-14: Give the manual setup tab the same three-part evidence contract as the Codex
  prompt. Keep separate transport shapes and provenance labels while sharing validation and
  SQLite storage.
- 2026-07-14: Make manual BalanceHistory paste plus two-file upload the recommended and
  default setup tab; retain Codex as the guided collection alternative.
- 2026-07-18: Replace the tool-led `Use Codex` onboarding hierarchy with `Guided import
  (AI assistant)`, make it the default for new analyses, and demote Codex desktop to
  supporting requirement and handoff copy. Preserve manual import as the default for an
  existing-account update until the guided harness can update without creating a duplicate.
- 2026-07-14: Keep the account display name adjacent to each tab's submit action and render
  the exact unmet prerequisites beside a disabled manual-import button. The display name is
  required transport metadata, not a fourth evidence leg.
- 2026-07-14: Accept raw Activity & Orders exports at the manual ingestion boundary. Return
  only date, signed amount, generic rule, and suggested direction for local candidate review;
  require explicit deposit, withdrawal, or non-external resolution before final import.
- 2026-07-13: Temporarily exclude an unvalued nine-character CUSIP-like position with a
  disclosed warning. Never infer its value or treat it as zero; other unvalued symbol-like
  rows remain blocking.

## Progress log

- 2026-07-13: Traced the current file-only upload dialog, the guarded daily-return CLI, the
  Fidelity skill contracts, and the absence of a positions-export skill.
- 2026-07-13: Selected a Codex-first setup flow with the local web application as the
  analysis and methodology surface.
- 2026-07-13: Added the positions-export skill, privacy-minimized validator, atomic Codex
  import endpoint and CLI harness, daily-series SQLite projection, and Codex-first setup UI.
- 2026-07-13: `make check` passed with 31 Python and four frontend tests, lint, type,
  documentation, architecture, and production-build checks. The new skill validator and
  its three synthetic tests also passed.
- 2026-07-13: Browser-validated the Codex prompt handoff, manual fallback, daily Modified
  Dietz evidence view, short-range chart labels, responsive 390 px layout, zero horizontal
  document overflow, and a clean console using a temporary synthetic database.
- 2026-07-13: Forward-validated the authenticated Fidelity Positions UI with private evidence.
  Fixed a null-symbol crash caused by a short trailing summary row, added a synthetic
  regression, and confirmed that a placeholder-valued symbol-like row remains blocked unless
  it satisfies the explicitly disclosed temporary exclusion policy.
- 2026-07-13: Privately validated multi-year BalanceHistory coverage and contiguous Activity &
  Orders windows. The workflow detected the review candidates required for account-boundary
  classification without copying their counts, dates, filenames, holdings, or values into Git.
- 2026-07-14: Replaced the stale positions/monthly-history manual form with required
  positions, daily account values, and reviewed cash-flow uploads. Added a required review
  attestation, a dedicated manual-evidence API route, manual provenance, and persistence
  coverage while continuing to discard raw files.
- 2026-07-14: Made the response-only Fidelity BalanceHistory JSON paste step one in the
  manual form. The typed ingestion boundary accepts the observed top-level and nested
  response shapes, persists normalized values through the existing daily-point storage,
  and discards the pasted source after import.
- 2026-07-14: Added question-mark tooltips to all three manual evidence inputs. Their copy is
  grounded in the repository Fidelity skills and exposes the same guidance on keyboard focus.
- 2026-07-14: Increased tooltip readability and moved the floating surfaces outside the
  scrollable dialog so desktop help opens beside, rather than over, the import controls.
- 2026-07-14: Added drag-and-drop to the Positions and reviewed cash-flow CSV cards,
  including drag-over feedback, filename confirmation, and non-CSV rejection.
- 2026-07-14: Extended both cards and the manual API boundary to accept multiple CSVs.
  Selected files render as individually removable rows; every file is parsed in memory and
  the normalized results are merged only after all inputs pass validation.
- 2026-07-14: Moved the selected-file rows inside each dashed upload boundary so filenames
  and removal actions remain visibly grouped with their evidence collection.
- 2026-07-14: Fixed the silent disabled-button state exposed after all three manual evidence
  legs and the review attestation were complete but the off-screen display name was blank.
  Added an accessible readiness message and a frontend regression test.
- 2026-07-18: Renamed the Codex-led setup path to `Guided import (AI assistant)`, moved it
  first and made it the new-analysis default, renamed setup entry points, and rewrote dialog
  validation, cash-flow review, update-preview, and privacy copy in plain language.
- 2026-07-14: Confirmed the history files selected in the reported UI were raw Fidelity
  Activity exports rather than normalized candidates. Added raw-schema detection,
  conservative normalization, a local preview endpoint and review UI, resolution-aware final
  import, synthetic analytics/API/frontend coverage, and retained the existing atomic gates.

## Validation commands

```bash
python "$CODEX_HOME/skills/.system/skill-creator/scripts/quick_validate.py" \
  .agents/skills/fidelity-positions-export
make check
```

## Remaining external inputs

- Explicit completion of every remaining cash-flow boundary review before the guarded
  daily-return import
- Provider-calculated return evidence before any provider-verified performance label
