# Pre-publication privacy and security cleanup

Status: Inactive — history rewrite and publication handoff deferred
Started: 2026-07-16
Inactivated: 2026-07-19
Source scan revision: `0bd481a63ffcc856670717d0b8268ad52e1beb70`
Implementation baseline: `e5cdc6c896fd080a913377c289f7a3c71c665eac`

> Compliance retirement — 2026-07-19: References below to repository Fidelity skills and
> browser-derived inputs describe the historical baseline. Authenticated-session automation has
> since been removed; manual import of files already possessed by the user remains supported. Any
> future automated Fidelity integration requires Fidelity's written authorization or an approved
> Fidelity Access integration.

## Outcome

Produce a GitHub-ready repository that contains only synthetic financial examples, no
personal filesystem details, no Fidelity-derived report artifacts, and no reachable Git
history containing the removed material. Preserve the useful implementation history on
`main` through a targeted full-history rewrite rather than replacing it with a new root
history. Add proportionate controls that keep future private Fidelity outputs out of Git and
close the concrete local-service attack paths that survived the security review.

The work has two release gates:

1. **First remote push gate:** the current tree and the complete public Git history are clean,
   private-output controls are enforced, and the publication-safety harness passes. This gate
   applies even when the initial GitHub repository is private because a push still crosses the
   local privacy boundary.
2. **Broader beta gate:** the localhost Host/Origin boundary, SPA file containment, and CSV
   export protections are implemented and regression-tested. These runtime items do not need
   to delay writing the plan or preparing the sanitized snapshot, but they must be complete
   before distributing the application to other users.

## Selected design and constraints

We will preserve the useful `main` commit sequence through a targeted full-history rewrite.
The rewrite will remove the three publication artifacts from every reachable commit, replace
private text and personal paths in historical files, and sanitize any affected commit
messages. Commit topology, ordering, timestamps, authorship, and unaffected diffs will remain
available to future agents wherever the redaction permits.

All current-tree cleanup and runtime hardening will be implemented in this Codex worktree
first. This worktree may use a normal temporary implementation branch, but it will not create
a replacement public-history branch. Local `main` remains unchanged until the worktree has
passed focused tests, `make publication-check`, the complete `make check` harness, and
critical local browser smoke tests. If local `main` advances, those changes must be integrated
into this worktree and the complete validation gate rerun before promotion.

The rewrite will run in an isolated staging clone rather than directly inside the current
multi-worktree repository. The original repository will be preserved as an owner-only Git
bundle outside the project with mode `0600`, but neither that bundle nor an original-history
ref may be attached to the GitHub remote.

This design accepts several tradeoffs:

- rewritten commits receive new object IDs, so old commit links and signatures will not
  remain valid;
- `git blame` and commit diffs remain useful for unaffected lines, but redacted files and
  commits will necessarily differ;
- a targeted rewrite has more residual exposure risk than a one-root public baseline because
  every historical commit must be inspected and transformed correctly;
- preserving context is still valuable enough to accept that added verification work.

We will preserve the history reachable from `main` by default. Additional local branches and
tags are excluded from the public repository unless they are explicitly selected and pass the
same rewrite and verification process.

## Non-goals

- Public multi-user hosting, authentication, tenant isolation, or managed encrypted storage
- Reopening the capped deep security scan or treating every deferred reliability issue as a
  publication blocker
- Removing the local Fidelity import capability or its privacy-preserving methodology
- Publishing raw Fidelity files, private validation results, or the owner-only history bundle
- Preserving original commit hashes, cryptographic signatures, or unreviewed local branch refs
- Creating a new public root branch or squashing the repository to one baseline commit
- Pushing to GitHub, changing repository visibility, or deleting the old local repository
  without a separate explicit user confirmation

## Evidence and constraints

- Codex Security scan `a4f1a040-c4a7-403e-94de-ad92cc806b7b` found seven actionable
  families after validation and attack-path calibration.
- The publication blockers are three tracked Fidelity-derived notebook/report artifacts,
  live account-workflow metadata in tracked plans and references, and incomplete controls
  around private output destinations.
- The tracked publication artifacts are:
  - `notebooks/fidelity_export_feasibility.ipynb`
  - `docs/generated/fidelity-daily-return-feasibility/artifact.json`
  - `docs/generated/fidelity-daily-return-feasibility/report.html`
- The introducing history includes commit `07ea3c3`; current-tree deletion alone would leave
  its blobs retrievable from Git history.
- The user has selected preservation of the useful implementation history over the lower-risk
  one-root public-baseline option.
- Representative private filenames such as positions, BalanceHistory, cash-flow-candidate,
  and daily-return outputs are not comprehensively ignored. SQLite files are ignored, but a
  configured database can still be placed at an unsafe tracked path.
- The local FastAPI application accepts arbitrary Host values, mutating routes do not own an
  explicit Origin/capability control, the SPA fallback does not prove path containment, and
  the holdings CSV export does not neutralize spreadsheet formula prefixes.
- No live credential, API token value, brokerage password, MFA secret, or account number was
  confirmed by the completed scan.
- Local `main` advanced after the source scan. The implementation baseline above preserves the
  same affected publication artifacts and security boundaries, so no new discovery round is
  required before planning.

## Security invariants

- Every tracked financial fixture or example is synthetic and visibly labeled as such.
- No tracked file or distributable Git history contains live account-derived counts, dates,
  holdings cases, portfolio weights, source hashes, private filenames, or personal paths.
- Private Fidelity inputs and derived outputs are outside the repository or inside one
  dedicated ignored private-data root.
- A private-output command refuses an unsafe repository destination before reading or writing
  customer data.
- Private output files and SQLite state are owner-readable and owner-writable only.
- The repository harness detects regressions in the publication boundary before CI succeeds.
- The rewritten public Git object database has no reference to the removed notebook or
  generated report paths and no old branch or tag can make them reachable.
- The rewritten `main` retains the meaningful sequence and rationale of the original
  implementation commits, except where redaction requires a content or message change.
- The local API rejects untrusted Host values and browser-originated mutations from untrusted
  origins while retaining supported CLI and local development workflows.
- Static file resolution cannot escape `apps/web/dist`.
- CSV exports treat holding text as data, never as a spreadsheet formula.

## Ordered work packages

### Work package 0: Freeze the boundary and preserve recoverability

- [x] Attach this worktree to `codex/pre-publication-security-cleanup` from the current local
  `main` tip. This is an implementation branch only, not a replacement public-history branch.
- [x] Keep all cleanup implementation, tests, documentation changes, and review fixes in this
  worktree until the worktree integration gate passes.
- [x] Record the starting local `main` commit in this plan and leave the primary `main`
  checkout unchanged during implementation.
- [x] Confirm again that no Git remote is configured.
- [x] Create an owner-only Git bundle outside the repository containing the current private
  history, set it to mode `0600`, and record its checksum in a private handoff rather than in
  tracked documentation.
- [ ] Record the pre-rewrite `main` commit subjects, parent relationships, author identities,
  timestamps, and touched paths in a private comparison manifest.
- [x] Inventory tracked files and candidate private-output names using filenames and metadata
  only; do not reopen or echo raw private Fidelity inputs.

Acceptance:

- The implementation branch starts from the recorded local `main` tip.
- The primary local `main` worktree contains none of the unvalidated cleanup changes.
- The private bundle can be verified locally with `git bundle verify`.
- The bundle path, checksum, and any private filenames are absent from the repository diff.
- The private comparison manifest is owner-only and outside the repository.

### Work package 1: Sanitize the tracked snapshot

- [x] Remove the executed feasibility notebook and both generated feasibility report
  artifacts from the tracked tree.
- [x] Preserve any generally useful methodology as ordinary documentation using synthetic
  labels and examples; do not retain executed cells, source hashes, or live audit summaries.
- [x] Replace live account counts, coverage dates, holdings cases, fitted weights, solver
  outcomes, and capture results with synthetic or non-specific wording in:
  - `docs/exec-plans/completed/codex-fidelity-import.md`
  - `docs/exec-plans/completed/daily-return-etl.md`
  - `docs/exec-plans/inactive/factor-automation.md`
  - `docs/exec-plans/completed/factor-exposure-rebalance.md`
  - `docs/exec-plans/completed/historical-security-risk.md`
  - `docs/exec-plans/completed/passive-factor-replica.md`
  - `docs/exec-plans/completed/risk-matrix.md`
  - `docs/exec-plans/completed/scoped-factor-guardrails.md`
  - `docs/exec-plans/inactive/tiered-factor-evidence.md`
  - `docs/exec-plans/inactive/v1-mvp.md`
  - `docs/references/fidelity-daily-return-etl.md`
  - `.agents/skills/fidelity-positions-export/references/fidelity-positions-export.md`
- [x] Replace absolute home-directory and Downloads references in
  `docs/references/fidelity-account-methodology.md` with source-neutral provenance.
- [x] Replace machine-specific validation commands and dated private filename examples with
  repository-relative commands and explicit placeholders.
- [x] Update `docs/SECURITY.md` to state that plans, notebooks, generated reports, screenshots,
  diagnostics, and progress logs are subject to the same synthetic-only publication rule as
  fixtures.

Acceptance:

- The three publication artifacts are absent from `git ls-files`.
- Tracked text contains no personal home-directory path or private Downloads path.
- The sanitized documents preserve product decisions and methodology without retaining live
  account-derived evidence.
- Every committed financial example is synthetic and labeled.
- Documentation checks pass.

### Work package 2: Own the private-output boundary

- [x] Establish one repository convention, `.private/`, for optional local private outputs
  and ignore it recursively. Continue to support destinations completely outside the
  repository.
- [x] Expand `.gitignore` for sanitized HAR captures, common Fidelity-derived output names,
  temporary report outputs, and SQLite sidecar files without hiding synthetic fixtures.
- [x] Update the BalanceHistory, cash-flow, positions, and daily-return workflows so their
  examples target `.private/` or an explicit external private directory.
- [x] Before writing output, make each private-data CLI resolve its destination and reject
  repository paths outside `.private/`.
- [x] Preserve atomic writes, no-overwrite defaults, and mode `0600`.
- [x] Make `PortfolioRepository` reject a configured in-repository database path that is not
  under `.private/` and not covered by the documented ignored SQLite convention.
- [x] Ensure newly created SQLite database, WAL, and shared-memory files are owner-only where
  the platform permits it.
- [x] Add synthetic tests for accepted external/private-root paths, rejected tracked paths,
  existing-file behavior, and final permissions.

Affected boundaries include:

- `.gitignore`
- `.agents/skills/fidelity-balance-history/scripts/parse_balance_history.py`
- `.agents/skills/fidelity-cash-flow-history/scripts/normalize_activity_cash_flows.py`
- `.agents/skills/fidelity-positions-export/SKILL.md`
- `scripts/build_daily_return_history.py`
- `scripts/import_codex_fidelity_account.py`
- `services/api/app/repo.py`

Acceptance:

- Representative private filenames are ignored when placed under `.private/`.
- Private-data commands fail before output when given an unsafe tracked destination.
- Successful outputs and database state use owner-only permissions.
- No test requires or embeds real account data.

### Work package 3: Add a publication-safety harness

- [x] Add `scripts/check_publication_safety.py` and a `make publication-check` target.
- [x] Include the publication check in `make lint` and therefore `make check`.
- [x] Inspect tracked and non-ignored candidate repository content and metadata. The check
  must never traverse ignored private directories or print matched financial values.
- [x] Detect at minimum:
  - personal absolute paths;
  - the removed feasibility artifact paths;
  - committed notebook outputs or execution results;
  - common brokerage/private export filenames outside synthetic fixtures;
  - account-number-like values and obvious credential formats;
  - live-data phrases or source fingerprints identified by the cleanup inventory;
  - financial CSV, JSON, HAR, SQLite, and report artifacts outside approved synthetic paths.
- [x] Keep any necessary allowlist narrow, path-specific, documented, and synthetic.
- [x] Add synthetic positive and negative tests for the checker.
- [x] Ensure the existing GitHub workflow runs the new check through `make check`.

Acceptance:

- Reintroducing each removed artifact class causes a deterministic harness failure.
- The checker reports only path, rule ID, and safe remediation text; it does not echo matched
  private values.
- The clean repository passes `make publication-check` and `make check`.

### Work package 4: Harden the localhost application boundary

- [x] Add strict Host validation for `localhost`, `127.0.0.1`, and the supported IPv6 loopback
  representation.
- [x] Add a small application-owned Origin policy for browser-originated state-changing
  requests. Permit the documented local web origins and same-origin production requests;
  retain CLI requests that do not carry an Origin header.
- [x] Reject untrusted Host values before routing and reject untrusted browser origins before
  mutation.
- [x] Keep the default API listener bound to loopback and document that changing the bind
  address is unsupported without an authenticated deployment boundary.
- [x] Add focused tests covering trusted local development, CLI imports, hostile Host values,
  hostile Origin values, and unaffected read-only behavior.
- [x] Defer a per-run capability token unless packaging or a broader local distribution makes
  Host/Origin enforcement insufficient.

Acceptance:

- Requests with an attacker-controlled Host are rejected.
- Browser-originated mutations from an untrusted Origin are rejected without changing local
  state.
- Existing local UI and CLI workflows continue to pass.

### Work package 5: Close the remaining concrete file/export paths

- [x] Resolve SPA fallback paths and prove the selected file remains under `apps/web/dist`
  before returning a `FileResponse`; otherwise return the application index or a safe error.
- [x] Add traversal regression cases using encoded and unencoded path segments.
- [x] Add one CSV-cell escaping helper that prefixes values beginning with `=`, `+`, `-`, or
  `@` before writing spreadsheet-consumable exports.
- [x] Apply the helper to untrusted text columns in the holdings CSV export and add regression
  coverage.
- [x] Preserve ordinary symbol/name display and CSV structure for benign values.

Acceptance:

- No request path can select a file outside `apps/web/dist`.
- Formula-shaped holding text is emitted as inert spreadsheet data.
- Existing valid static routes and CSV downloads remain compatible.

### Work package 6: Worktree validation and promotion to local main

- [x] Run the focused privacy, Host/Origin, traversal, CSV, output-path, and permission tests.
- [x] Run `make publication-check`.
- [x] Run `make check`.
- [x] Start the application from this worktree and browser-smoke-test account setup with
  synthetic inputs, dashboard navigation, holdings CSV download, ordinary SPA routes, and
  rejected hostile-path behavior.
- [x] Review this worktree's complete diff and tracked-file list before involving local
  `main`.
- [x] Refresh local `main`. If it advanced, merge or rebase those changes into this worktree,
  resolve conflicts here, and rerun every focused and complete validation step.
- [x] Present the validated worktree result to the user before promotion.
- [x] Promote the exact tested commit sequence to local `main` from the primary checkout,
  preferring a fast-forward when possible and otherwise preserving the cleanup commits through
  a normal merge.
- [x] Rerun `make publication-check` and `make check` on local `main` after promotion to prove
  the primary checkout matches the tested result.

Acceptance:

- All implementation and regression fixes were completed and reviewed in this worktree.
- No cleanup change reached local `main` before the worktree passed the complete gate.
- The promoted local `main` tree matches the tested worktree tree.
- Focused tests, browser smoke tests, `make publication-check`, and `make check` pass both
  before and after promotion.

### Work package 7: Rewrite and verify the preserved public history

- [ ] Start only from the validated and promoted local `main` tip from work package 6.
- [ ] Pause parallel writes to local `main` during the rewrite window and record its exact tip.
- [ ] Build an owner-only rewrite specification outside the repository covering:
  - paths that must be removed from every commit;
  - exact private text and personal paths that require replacement;
  - commit messages that require sanitized wording;
  - the author-name and email policy selected for public history.
- [ ] Create an isolated staging clone from the validated local `main`, remove any inherited
  remotes, and run a pinned `git filter-repo` version against the history reachable from
  `main`.
- [ ] Preserve parent topology, commit ordering, timestamps, authorship, unaffected commit
  messages, and unaffected file changes. Retain a sanitized empty commit when its message
  carries useful architectural context; prune it only when it no longer provides meaningful
  context.
- [ ] Remove the feasibility notebook and generated report paths from every rewritten commit.
- [ ] Apply the private replacement specification to historical documentation, notebooks,
  generated text, and commit messages without writing replacement source values into tracked
  files or logs.
- [ ] Compare the rewritten history with the private pre-rewrite manifest and document every
  intentionally changed, retained-empty, or pruned commit.
- [ ] Expire staging reflogs, remove original-history refs, and repack/prune the staging object
  database before treating it as the public candidate.
- [ ] Run the full-history secret/privacy scan against the rewritten public candidate.
- [ ] Confirm `git rev-list --objects --all` does not contain the removed notebook or generated
  report paths.
- [ ] Inspect every reachable commit for personal paths, live account-derived metadata,
  private filenames, source hashes, credentials, and account-number-like values.
- [ ] Confirm there are no unreviewed branches, tags, replace refs, remotes, submodules, or Git
  LFS objects carrying original content.
- [ ] Confirm the rewritten commit subjects and topology still communicate the product and
  implementation sequence to future agents.
- [ ] Fresh-clone the rewritten candidate and rerun `make publication-check`, `make check`, and
  the critical browser smoke tests.
- [ ] Present the verified rewritten repository, the history comparison, and the owner-only
  bundle status to the user before replacing the canonical local checkout or configuring
  GitHub.
- [ ] Update this plan's progress and decision logs with exact validation results.
- [ ] Move this plan to `docs/exec-plans/completed/` only after both applicable release gates
  pass.
- [ ] Ask for explicit GitHub repository name, owner, and visibility before configuring a
  remote or pushing.

Acceptance:

- The public candidate preserves the meaningful `main` history without retaining a reachable
  original-history ref.
- Every historical artifact deletion and text replacement is represented in the private
  rewrite manifest and verified against the resulting commits.
- A fresh clone of the rewritten history passes `make publication-check`, `make check`, and
  the critical browser smoke tests.
- The old repository and private bundle remain local and are not referenced by the public
  candidate.
- Commit IDs are expected to change, but unaffected commit order, authorship, timestamps,
  messages, and diffs remain available.
- No remote is added and no push occurs without explicit user approval.

## Compatibility and migration

- Product behavior and analytical calculations should remain unchanged by work packages 1–5,
  except for the intended rejection of unsafe Host, Origin, path, and CSV cases.
- Existing private files remain usable from their current external paths.
- In-repository private outputs must move to `.private/`; the implementation should return a
  clear remediation message rather than silently relocating user data.
- Local browser and CLI requests remain supported after Host/Origin enforcement.
- The rewritten public history preserves the meaningful commit ancestry but uses new object
  IDs. Old hashes, signatures, and links are not compatible; the owner-only bundle is the
  recovery and audit mechanism.
- Existing worktrees remain attached to the original private object database until the user
  approves migration. After approval, archive or remove those worktrees so they cannot be
  mistaken for the public canonical repository.

## Tactical protections during migration

- Do not create a GitHub remote before work package 7 passes.
- Do not promote worktree changes to local `main` before work package 6 passes.
- Do not use `git push --all`, `git push --mirror`, or push local tags from the private
  repository.
- Do not add the GitHub remote to the original private repository; add it only to the verified
  rewritten repository.
- Do not stage ignored or untracked private files while sanitizing documentation.
- Do not paste private values into issue descriptions, commit messages, plan progress logs, or
  test fixtures.
- Do not delete the original repository or private bundle until the fresh public clone passes
  all checks and the user approves the transition.

## Milestones

- [x] M1: Current tracked snapshot is sanitized.
- [x] M2: Private-output destinations and permissions are enforced.
- [x] M3: Publication-safety checks are part of the repository harness.
- [x] M4: Localhost Host/Origin regressions are closed in the worktree.
- [x] M5: SPA containment and CSV export regressions are closed in the worktree.
- [x] M6: The complete worktree gate passes and the exact tested tree is promoted to local
  `main`.
- [ ] M7: Rewritten `main` preserves useful history and passes full tree and per-commit
  privacy verification.
- [ ] M8: User approves remote configuration and the final publication handoff.

## Acceptance criteria

- No tracked or reachable public-history object contains the removed feasibility artifacts.
- No tracked content contains personal paths or known live account-derived metadata.
- The rewritten history retains meaningful commit context for future agents, with every
  intentional history change recorded privately.
- All committed financial examples are synthetic and visibly illustrative.
- Every private-data output route is ignored or outside the repository and uses owner-only
  permissions.
- `make publication-check` detects representative privacy regressions without echoing values.
- Host, Origin, path-containment, and CSV-formula regression tests pass.
- All source, documentation, and test changes pass the complete gate in this worktree before
  reaching local `main`.
- The promoted local `main` tree matches the exact tested worktree tree and passes the harness
  again.
- `make check` passes in a fresh clone of the rewritten public candidate.
- The user explicitly approves the GitHub destination and visibility before any push.

## Decision log

- 2026-07-16: Superseded the initial clean-root recommendation after the user prioritized
  retaining implementation context for future agents.
- 2026-07-16: Preserve the history reachable from `main` through a targeted rewrite in an
  isolated staging clone. Keep the original repository and owner-only bundle private, and
  publish only the verified rewritten history.
- 2026-07-16: Accept new commit hashes and additional verification work in exchange for
  preserving commit order, rationale, authorship, and useful blame context.
- 2026-07-16: Implement and validate every cleanup and runtime change in this Codex worktree
  before promotion. Local `main` receives only the exact commit sequence that passed focused
  tests, browser smoke tests, `make publication-check`, and `make check`.
- 2026-07-16: Treat private and public GitHub repositories as the same first-push privacy
  boundary; sanitize before either.
- 2026-07-16: Keep the publication cleanup separate from hosted multi-user security.
- 2026-07-16: Use strict Host and Origin enforcement as the first localhost control. Revisit a
  per-run capability token when packaging, non-developer distribution, or browser constraints
  make that additional control worthwhile.
- 2026-07-16: Keep analytical correctness and resource-hardening candidates in the reliability
  backlog unless a later deployment model establishes a lower-privileged attacker path.

## Progress log

- 2026-07-16: Completed the capped deep security review at source revision `0bd481a`.
- 2026-07-16: Fast-forwarded this worktree to local `main` at `d9c3b22`, then integrated the
  subsequently advanced local `main` tip at `e5cdc6c` before implementation validation.
- 2026-07-16: Created this execution plan. No cleanup implementation or GitHub push has
  occurred yet.
- 2026-07-16: Revised the history strategy at the user's direction. The plan now preserves
  useful `main` history through a targeted full-history rewrite rather than creating a new
  public root history.
- 2026-07-16: Added an explicit worktree-first integration gate. No cleanup implementation
  reaches local `main` until it has been completed and regression-tested in this worktree.
- 2026-07-16: Created and verified an owner-only recovery bundle outside the repository. Its
  location and checksum remain private and are not recorded in tracked files.
- 2026-07-16: Removed the three Fidelity-derived publication artifacts, sanitized tracked
  account-workflow documentation, and added `.private/` destination enforcement plus owner-only
  file and SQLite permissions.
- 2026-07-16: Added the publication-safety harness, strict local Host/Origin controls, SPA path
  containment, and spreadsheet-safe CSV text handling with synthetic regression tests.
- 2026-07-16: Focused Python and skill suites passed, including 44 combined API/privacy tests
  and 23 private-ingestion skill tests. The repository harness passed with 223 Python tests,
  93 frontend tests, lint, documentation, architecture, publication safety, and production
  build checks.
- 2026-07-16: Browser smoke testing passed for synthetic dashboard navigation, account setup,
  holdings CSV download, narrow navigation, and hostile SPA path fallback. The browser console
  reported zero errors and zero warnings. Live request probes rejected an untrusted Host with
  HTTP 400 and an untrusted mutating Origin with HTTP 403 while trusted and originless local
  requests returned HTTP 200.
- 2026-07-16: The user successfully tested the cleanup branch against a private copy of the
  local-main database and approved promotion.
- 2026-07-16: Fast-forwarded local `main` from `e5cdc6c` to the tested cleanup commit
  `849c872`. Reran the complete harness from the primary checkout using a separate temporary
  database: publication safety, lint, documentation, architecture, 223 Python tests, 23
  private-ingestion skill tests, 93 frontend tests, and the production build all passed. The
  real local-main database was not opened or modified during this validation.

## Validation commands

The implementation should expose the final checks through the repository harness:

```bash
make publication-check
make check
git status --short
git ls-files
git rev-list --objects --all
```

The history-rewrite work package must use a pinned `git filter-repo` version, run an approved
full-history secret/privacy scanner, and record both tool versions and results in this plan
without copying any matched secret or private value into tracked text.

## Remaining external inputs

- GitHub owner, repository name, and private/public visibility
- User confirmation of the public Git author name and whether to use a GitHub no-reply email
- Any local branch or tag, beyond `main`, that must be preserved and independently sanitized
- Explicit approval before adopting the rewritten repository as the canonical local checkout
- Explicit approval before deleting or archiving the original local repository and worktrees
- Explicit approval before adding a remote or pushing rewritten `main`
