# Codex project history publication

Status: Completed
Started: 2026-07-21
Completed: 2026-07-21

## Outcome

Publish a layered account of how Codex and the GPT-5.6 model family were used to build Personal
Portfolio Analyst. Keep the investor-first README focused by adding one concise, high-signal
section, then link to the existing evidence-rich project history for readers who want the full
workflow, chronology, limits, and receipts.

## Non-goals

- Changing application behavior, analytics, data handling, or the product-level Codex handoff
- Claiming autonomous authorship, a generated-code percentage, or human-independent financial
  judgment
- Committing Codex conversations, private inputs, local session archives, or the optional
  project-timeline image
- Continuously updating historical headline counts after the documented review boundary

## Evidence and constraints

- The README was deliberately organized as an investor-first product landing page; the build
  story belongs after product content and before the developer-documentation index.
- `docs/CODEX_PROJECT_HISTORY.md` was prepared in another Codex worktree from repository evidence
  reviewed through commit `094247d` on 2026-07-20 and must become a tracked repository document.
- At that review boundary, Git records 119 commits across eight calendar days and the repository
  contains 45 versioned execution plans.
- The recorded harness grew from 17 Python plus two frontend tests to 303 Python plus 177 frontend
  tests, or 480 tests in the final history-document rerun.
- Local Codex session metadata supports a 175-session development census and shows GPT-5.6 model-
  family contexts throughout. The metadata is supporting evidence, not a tracked project input or
  a basis for attributing individual lines.
- The compliance-retirement claim must link to the current mechanical checker and remain aligned
  with `docs/SECURITY.md` and the completed retirement plan.

## Milestones

- [x] Add the reviewed Codex project history under `docs/` and verify its internal links.
- [x] Add the concise README section with scoped headline facts and a full-account link.
- [x] Register the history and this plan in the repository documentation map.
- [x] Pass documentation checks and the complete `make check` harness.

## Acceptance criteria

- The README contains a short `How this was built: Codex + GPT-5.6` section after investor-facing
  product content and before developer documentation.
- The section names the eight-day review window, 119 commits, 175 Codex sessions, 45 plans, and
  17-to-480 test growth, with links to `AGENTS.md`, the execution-plan directory, the Fidelity
  compliance checker, and the full history.
- The full history states its review boundary, explains the human–Codex division of labor,
  distinguishes development-time and product-time Codex use, describes evidence limits, and
  explains the session/model census without committing private session data.
- `docs/index.md` links to both the history and the completed execution plan.
- Every added Markdown link resolves and `make check` passes.

## Progress log

- 2026-07-21: Reviewed the investor-first README, documentation index and lifecycle checker, the
  completed README plans, and the 491-line history document from the source worktree.
- 2026-07-21: Reconciled the headline counts against Git, the plan tree, recorded harness results,
  and privacy-safe local Codex session metadata before editing public copy.
- 2026-07-21: Added the investor-first README summary, imported the full 491-line history under
  `docs/`, documented the frozen evidence boundary and GPT-5.6 model-family census, and registered
  the history in the documentation index.
- 2026-07-21: Verified every local link in the README and history, then passed the documentation
  lifecycle checker. The first full-harness attempt stopped because the fresh worktree lacked
  declared development tools; `make setup` restored them through the project harness.
- 2026-07-21: `make check` passed with 303 Python tests, 177 frontend tests, lint, formatting,
  typing, documentation, architecture, API-contract, stylesheet, Fidelity-access compliance,
  publication-safety, production-build, and real-browser smoke checks.

## Decision log

- 2026-07-21: Use a short README summary plus a detailed linked document so the build story is
  visible to judges and developers without displacing the investor narrative.
- 2026-07-21: Scope the numerical headline to the history review through commit `094247d`; later
  media and documentation changes do not silently rewrite the historical census.
- 2026-07-21: Describe GPT-5.6 as a model family because the recorded sessions include Sol, Terra,
  and Luna variants. Preserve Codex automatic review as part of the session census without
  overstating its separately reported model identity.
- 2026-07-21: Keep the README text-only for this change; the numbers and full-account link provide
  the signal without adding another binary or competing with the product GIFs.

## Validation commands

```bash
uv run python scripts/check_docs.py
make check
```

## Remaining external inputs

- None. Future updates may add the optional project-timeline image if the README hierarchy is
  revisited separately.
