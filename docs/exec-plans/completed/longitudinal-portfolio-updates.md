# Longitudinal portfolio updates and analysis history

Status: Completed
Started: 2026-07-16
Completed: 2026-07-18
Archived: 2026-07-19

## Outcome

Turn the current one-time Fidelity import into a returning-investor workflow. A user can
update an existing portfolio without creating a duplicate, inspect the proposed changes
before anything is stored, reuse only exact prior cash-flow classifications, and return to
the prior analysis after the new revision is accepted.

The stable portfolio remains the product object. Each accepted evidence bundle advances an
immutable revision number and the prior dashboard is archived. Snapshot-bound factor and
passive-replica outputs are invalidated when their input portfolio changes so old evidence
cannot appear current. Automatically initiated work for the prior revision never blocks a more
trusted account update; the accepted update supersedes it and queues new snapshot-bound work.

## Scope

- Add an update preflight that parses the complete three-part Fidelity evidence bundle in
  memory and reports holdings, valuation-range, and analysis invalidation changes.
- Require the preflight fingerprint and current revision number when applying an update.
- Replace normalized portfolio inputs atomically while preserving the portfolio ID.
- Archive the prior dashboard as an immutable revision and expose revision-list/detail APIs.
- Remember exact reviewed cash-flow decisions using a privacy-safe evidence fingerprint;
  ambiguous or changed candidates must still be reviewed.
- Make the existing account the default setup path and show a post-update “What changed?”
  summary on Dashboard.

## Non-goals

- Persisting raw Fidelity files, pasted BalanceHistory JSON, transaction descriptions, or
  brokerage credentials.
- Automatically merging different account boundaries.
- Restoring an archived revision as the current portfolio.
- Reusing factor models or passive replicas across a changed holdings or return snapshot.
- Adding user-configurable benchmark selection; that remains the next highest-leverage
  setup improvement after the longitudinal update loop.

## Evidence and constraints

- Both reviewed Fidelity import boundaries previously ended at `create_portfolio`, so every
  refresh created a second selector entry and had no prior-analysis identity.
- Current normalized holdings, daily-return points, factor models, and passive replicas are
  keyed by portfolio ID. A stable ID can therefore support updates without changing analytics.
- Raw evidence must remain in memory only. Revision history can contain normalized dashboard
  output because those same normalized fields are already permitted in local SQLite.
- Factor and passive-replica results are snapshot-bound and cannot be inherited across an
  updated holdings or daily-series fingerprint.

## Milestones

- [x] Add revision, update, and reviewed-decision persistence contracts.
- [x] Add preflight, atomic apply, and revision retrieval API routes.
- [x] Add update-first setup, change confirmation, and post-update summary UI.
- [x] Add backend and frontend behavior tests.
- [x] Update architecture, reliability, security, product, and design documentation.
- [x] Pass the complete local validation harness.

## Acceptance criteria

- Applying an update keeps the same portfolio ID and increments its revision exactly once.
- A stale revision number or mismatched preflight fingerprint returns a conflict without
  changing current data.
- The prior dashboard remains retrievable after an update.
- Holdings and daily-return inputs are replaced together in one SQLite transaction.
- Factor and passive-replica results from the prior snapshot do not appear on the new one.
- Exact reviewed cash-flow candidates can reuse prior decisions; changed candidates cannot.
- Raw evidence remains in memory only, and the revision archive contains only normalized
  dashboard output already permitted in local SQLite.
- Dashboard explains the accepted revision’s material changes immediately after apply.

## Progress log

- 2026-07-16: Added the persistence contract, preflight/apply routes, revision reads, exact
  cash-flow decision reuse, update-first setup workspace, and Dashboard change summary.
- 2026-07-16: Added API and component coverage for stable identity, revision archival, stale
  apply rejection, decision reuse, preflight confirmation, and apply handoff.
- 2026-07-16: Passed `make check` and visually verified the full-page create/update workspace
  at desktop and 390-pixel mobile widths. The visual pass removed underlying-page scroll while
  the workspace is open.

## Decision log

- 2026-07-16: Use one stable portfolio ID with monotonically increasing revisions rather
  than treating every import as a new portfolio.
- 2026-07-16: Archive the prior normalized dashboard at apply time and treat the live
  dashboard as the current revision. This keeps reads simple while making every superseded
  analysis immutable and retrievable.
- 2026-07-16: Use optimistic concurrency with both an expected revision number and a
  deterministic normalized-evidence fingerprint.
- 2026-07-16: Reuse cash-flow decisions only for an exact fingerprint of normalized candidate
  fields, including the source row. A false negative is preferable to a silently incorrect
  external-flow classification.
- 2026-07-16: Initially rejected portfolio updates while snapshot-bound factor or passive-replica
  jobs were active.
- 2026-07-18: Superseded that decision for automatic onboarding work. An accepted update now
  archives the prior dashboard, removes prior-revision child rows in the same transaction, and
  queues new jobs. Late workers cannot attach because their row, lease, and input fingerprint no
  longer match the current revision.

## Validation commands

- `uv run pytest tests/test_api.py`
- `pnpm --dir apps/web test -- --run`
- `make check`

## Remaining external inputs

- One current anonymized returning-account update should be exercised after release to verify
  Fidelity’s cumulative Activity export preserves the conservative source-row fingerprint often
  enough to be useful. A mismatch is safe and only asks the investor to review again.
