# Fidelity import schema resilience

Status: Completed
Started: 2026-07-20
Completed: 2026-07-20

## Outcome

Make every supported Fidelity onboarding input insensitive to presentation-only schema drift
such as capitalization, column order, common spaces/separators, a UTF-8 byte-order mark,
preamble rows, and additive unknown columns. Preserve conservative financial interpretation by
rejecting missing required fields, duplicate normalized headers, multiple aliases for one
financial field, malformed transaction-width rows, and non-finite values.

## Non-goals

- Guessing the meaning of renamed fields that do not match a governed alias
- Accepting a different delimiter, non-UTF-8 encoding, or a different Fidelity product/export
- Reconstructing missing values or treating ambiguous columns as equivalent
- Accessing Fidelity, obtaining exports, or changing the manual file-only compliance boundary
- Changing return methodology, activity classification, or analytical availability gates

## Evidence and constraints

- A July 2026 Fidelity Positions export change altered header capitalization without changing
  field meaning.
- Positions already matched common aliases case-insensitively and read values by header name,
  but raw Activity headers and BalanceHistory observation keys remained case-sensitive.
- Multiple synonymous columns could previously be selected implicitly, and overlapping Activity
  files with different column orders could evade exact-row deduplication.
- Raw inputs remain untrusted, in-memory, and fail-closed under the repository's privacy and
  analytical reliability rules.

## Milestones

- [x] Map Positions, Activity, reviewed cash-flow, daily-value, monthly-history, and
  BalanceHistory ingestion behavior.
- [x] Add shared conservative field-name normalization and ambiguity rejection.
- [x] Make raw Activity parsing and overlap deduplication independent of column order.
- [x] Add permutation, capitalization, punctuation, BOM, preamble, additive-column, ambiguity,
  duplicate-JSON-field, row-width, and non-finite regression coverage.
- [x] Synchronize product, Fidelity import, reliability, architecture, and quality documentation.
- [x] Pass focused tests and the complete `make check` harness.

## Acceptance criteria

- The observed title-case-to-sentence-case Positions change imports identically.
- Supported CSV and BalanceHistory fields resolve independently of case and field order.
- Spaces, underscores, hyphens, camel case, common currency suffixes, BOMs, preambles, and
  additive unknown columns do not change normalized financial output.
- Overlapping Activity rows deduplicate identically even when their column order changes.
- Duplicate normalized headers or synonymous financial columns are rejected with an explicit
  ambiguity error; required fields are never selected by arbitrary dictionary or set order.
- Existing classifications, review gates, normalized outputs, privacy boundaries, and full
  repository validation remain green.

## Decision log

- 2026-07-20: Normalize only presentation syntax and a small governed alias catalog. Unknown
  semantic renames continue to fail closed because accepting the wrong financial column is more
  dangerous than asking for an importer update.
- 2026-07-20: Ignore additive unknown columns but reject duplicate normalized names, including
  two known aliases for the same canonical financial field.
- 2026-07-20: Require only the raw Activity fields actually needed for conservative cash-flow
  classification; description, transaction type, and settlement date remain optional identity
  evidence for overlap deduplication.

## Validation commands

```bash
uv run pytest tests/test_ingest.py tests/test_daily_returns.py tests/test_api.py
make check
```

## Progress log

- 2026-07-20: Confirmed Positions was already case- and order-insensitive for known labels, then
  identified case sensitivity in Activity and BalanceHistory plus silent ambiguity and
  order-sensitive Activity overlap deduplication.
- 2026-07-20: Added one shared schema resolver and applied it across all supported portfolio and
  return-evidence tabular boundaries. Focused Positions and daily-return parser tests pass.
- 2026-07-20: The integrated import/API suite passed 78 tests. `make check` passed with 294 Python
  tests, 161 frontend tests, lint, typing, documentation lifecycle, architecture, API-contract,
  publication-safety, production-build, and real-browser validation.

## Remaining external inputs

None. Arbitrary future semantic renames require a reviewed synthetic or user-supplied schema
example before they can be added safely to the governed alias catalog.
