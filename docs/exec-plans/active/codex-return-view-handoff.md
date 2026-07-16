# Codex-assisted return-view handoff

Status: Complete
Started: 2026-07-16

## Outcome

Let an investor move a large Maximum-Sharpe return-view worksheet between Portfolio Analyst,
a spreadsheet, and Codex without retyping every modeled asset. The existing Black-Litterman
editor gains three secondary actions:

- export every modeled asset to a reviewable CSV;
- import a completed CSV and immediately update the local view-adjusted frontier; and
- create a temporary local Codex handoff that opens an editable, prefilled Codex prompt,
  lets Codex work on the same CSV, and returns the completed draft to the original browser
  for explicit investor review and application.

The CSV is the shared contract for both routes. Codex launch uses the documented desktop deep
link with a temporary local working directory instead of putting portfolio rows in a URL.

## Non-goals

- Automatically generating expected returns, confidence, rationales, or research evidence
- Sending a Codex prompt without the investor reviewing and submitting it
- Letting Codex apply a completed draft or approve a financial assumption on the investor's behalf
- Persisting return views, imported CSV rows, handoff tokens, or completed drafts in SQLite
- Supporting relative, basket, horizon-specific, scenario-probability, or valuation-model views
- Adding hosted multi-user handoffs, remote storage, authentication claims, or collaboration
- Allowing arbitrary callback URLs, non-loopback browser origins, shell commands, or filenames
- Replacing the in-browser editor or making Codex required for Maximum-Sharpe analysis

## Evidence and constraints

- Codex desktop deep links support an absolute `path` plus a URL-encoded `prompt`; the prompt
  prepopulates the composer and remains editable instead of sending automatically.
- A portfolio may contain dozens of modeled assets. The deep link therefore points Codex at a
  temporary directory containing `return-views.csv`; it does not carry holdings or views in the
  URL.
- The browser already proxies `/api` to the local API in development. Handoff origins are
  restricted to `http://127.0.0.1` and `http://localhost`, with an optional port and no path,
  query, fragment, credentials, or non-HTTP scheme.
- Raw import files are parsed in memory and discarded. A Codex handoff is an explicit
  user-requested exception: one temporary CSV and one sanitized metadata file live outside
  SQLite for at most two hours, use owner-only permissions, and are deleted on expiry.
- The completion endpoint requires a scoped random token. Only a one-way token digest is stored
  in the temporary metadata; the plaintext token appears only in the create response and the
  prefilled prompt.
- CSV rows are bounded, symbols must be unique and in the active modeled universe, returns must
  be between -100% and +300%, and confidence must be between 1% and 99%.
- Blank expected-return cells mean no direct view. Confidence, rationale, source URL, and
  as-of date may remain blank. Only expected return and confidence enter Black-Litterman.
- Spreadsheet formula prefixes are guarded on export and normalized on import.
- The original browser polls only while a handoff is pending. A completed handoff becomes a
  reviewable draft with Apply and Dismiss actions; no posterior request runs until Apply.

## Visual thesis

One quiet utility rail beneath the assumption heading: file portability and Codex collaboration
read as secondary tools, while the return editor and frontier remain dominant. The handoff state
uses one inline progress/review strip rather than a card grid or modal.

## Content plan

1. Existing Black-Litterman heading, explanation, and Clear action
2. Compact Export CSV, Import CSV, and Work in Codex action rail
3. Inline pending, ready, expired, dismissed, or error handoff state
4. Existing local model status, search, column labels, and asset ledger
5. Existing user-assumption and non-recommendation boundary

## Interaction thesis

- Export downloads the current full worksheet without changing model state.
- Import validates the complete file locally, fills only supported rows, and lets the existing
  debounced posterior update communicate the frontier change.
- Work in Codex creates the handoff, exposes a durable Open Codex link, and attempts to open the
  desktop app. The user can edit the prefilled prompt before submitting it.
- While Codex works, the original browser polls in the background. When a completed CSV arrives,
  the rail says how many direct views are ready and requires Apply.
- Apply updates all modeled rows atomically. Dismiss discards the browser draft but does not
  modify the active return views.

## Milestones

- [x] Audit the current Maximum-Sharpe editor, API proxy, privacy contract, and Codex deep-link
  behavior.
- [x] Record the CSV, temporary-storage, scoped-token, loopback-origin, and investor-approval
  contract.
- [x] Add deterministic CSV export/import helpers and boundary tests.
- [x] Add ephemeral handoff creation, status, completion, expiry, prompt, and deep-link behavior.
- [x] Add the utility rail, hidden file input, polling, review/apply flow, and responsive styles.
- [x] Update product, design, security, reliability, methodology, and quality documentation.
- [x] Run focused tests, `make check`, and local browser validation.

## Acceptance criteria

- Export contains every modeled symbol exactly once with symbol, name, current weight,
  expected-return percent, confidence percent, rationale, source URL, and as-of date columns.
- A valid imported CSV fills return and confidence drafts and triggers one debounced
  Black-Litterman update; blank rows remain blank.
- Unknown or duplicate symbols, missing required columns, invalid numbers, oversized files,
  excessive rows, and out-of-range values fail with plain-language errors and do not partially
  change browser drafts.
- Exported spreadsheet-sensitive text cannot execute as an unguarded formula.
- Work in Codex creates owner-only temporary files, returns a documented `codex://` deep link,
  and never writes views, rows, tokens, or drafts to SQLite.
- The prompt tells Codex what may be edited, forbids invented returns, provides the exact scoped
  completion request, and explains how to reopen the local Portfolio Analyst browser surface.
- Only loopback browser origins are accepted. Completion requires the correct handoff token and
  portfolio ID; expired, unknown, mismatched, and already-completed handoffs fail closed.
- The browser retains a visible Open Codex fallback if automatic external-protocol navigation is
  blocked.
- A completed Codex file appears as a draft. Codex cannot press Apply, run the posterior model,
  or turn the result into a recommendation.
- The utility rail remains usable at 390 px, produces no document-level horizontal overflow,
  respects reduced motion, and does not displace the frontier as the dominant visual.
- `make check` passes.

## Decision log

- 2026-07-16: Use CSV as the single portable boundary for spreadsheet and Codex workflows.
- 2026-07-16: Use a documented Codex desktop deep link with a temporary local directory. Do not
  encode a large portfolio worksheet into the URL.
- 2026-07-16: Keep prompt submission editable and user-triggered. The documented deep link
  prepopulates but does not auto-send.
- 2026-07-16: Use original-browser polling plus an explicit Apply action. Codex may return a
  draft but cannot approve financial assumptions.
- 2026-07-16: Restrict completion to a scoped token and loopback origin, store only a token digest,
  and expire temporary handoffs after two hours.

## Progress log

- 2026-07-16: Audited the committed Maximum-Sharpe editor, frontend API boundary, Vite `/api`
  proxy, local API upload helpers, active Black-Litterman plan, and current test coverage.
- 2026-07-16: Verified the current Codex desktop deep-link contract and selected the temporary
  working-directory handoff so the prompt stays editable and large portfolios do not enter the
  URL.
- 2026-07-16: Added the typed CSV builder/parser, spreadsheet-text guards, one-megabyte upload
  cap, modeled-universe validation, 250-row and 100-direct-view limits, arbitrary 1%-99%
  confidence support, client download/import behavior, and custom-confidence rendering.
- 2026-07-16: Added two-hour owner-only handoff directories, loopback-origin validation, scoped
  token digests, create/status/complete endpoints, replay and expiry gates, documented Codex
  deep links, editable prompts, original-browser polling, a visible Open Codex fallback, and an
  explicit Apply/Dismiss review state.
- 2026-07-16: Exercised the complete route against the local `joint` database. A two-row CSV
  imported one SEZL direct view at 24% expected return and 75% confidence across the 75-asset
  modeled universe. The posterior frontier settled, Work in Codex exposed the temporary
  worksheet and prompt, the scoped completion request produced `Codex draft ready`, and Apply
  preserved the one-view posterior state. At 390 px, document scroll width was 375 px inside a
  390 px viewport and the browser console had zero warnings or errors.
- 2026-07-16: `make check` passed with 198 Python tests and 93 frontend tests, plus Ruff,
  formatting, TypeScript, ESLint, documentation, architecture, and the production build.

## Validation commands

```bash
uv run pytest tests/test_return_view_handoffs.py tests/test_api.py
pnpm --dir apps/web test -- --run src/pages/RebalancePage.test.tsx
make check
make dev
```

## Remaining external inputs

- Product review before enabling the same handoff for hosted or non-loopback deployments
- Legal and financial-content review before offering any automatic expected-return research
- Cross-browser verification of external `codex://` protocol handling outside Codex desktop
