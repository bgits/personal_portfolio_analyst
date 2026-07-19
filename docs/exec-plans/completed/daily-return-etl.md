# Daily account-return ETL

Status: Completed
Started: 2026-07-13
Completed: 2026-07-13
Archived: 2026-07-19

> Compliance retirement — 2026-07-19: The deterministic CSV parser, cash-flow review, and return
> calculation remain supported for files already possessed by the user. The historical skill-based
> Fidelity acquisition steps referenced below have been removed and must not be used. Any future
> automated Fidelity integration requires Fidelity's written authorization or an approved
> Fidelity Access integration.

## Outcome

Build a deterministic, local-first ETL that converts validated daily account values
and fully reviewed external cash-flow candidates into an evidence-labeled daily return
history. The ETL must expose unresolved activity as a blocking issue, use a documented
Modified Dietz timing assumption when only a flow date is known, and write private
customer output with owner-only permissions.

## Non-goals

- Treating balance changes as returns before external-flow review is complete
- Calling a date-only flow adjustment exact time-weighted return
- Reconstructing holdings or sourcing market prices when provider daily NAV is available
- Calculating Sharpe ratio without an aligned daily risk-free return series
- Persisting raw uploads, customer activity, account labels, or account identifiers
- Adding brokerage login, transfer, or trade functionality

## Evidence and constraints

- The daily value boundary is the account-neutral `date,account_value` output from the
  Fidelity BalanceHistory skill.
- The flow boundary is the privacy-minimized candidate output from the Fidelity Activity
  skill. `needs_review` rows block the return series.
- A zero-row candidate file is not proof that no external flows occurred. The caller must
  explicitly confirm that activity review is complete.
- Values and flows must cover the same account boundary and every external flow must map
  to a valuation date.
- Only synthetic financial records may be committed. Private validation inputs and ETL
  outputs remain outside the repository.
- The analytics package remains independent of FastAPI, SQLite, browser automation, and
  Fidelity-specific session state.

## Milestones

- [x] Add typed daily account-value, cash-flow, return-point, and return-series records.
- [x] Parse untrusted daily value and candidate flow CSVs at the ingestion boundary.
- [x] Emit explicit issues for duplicate dates, invalid values, unsupported statuses,
  sign contradictions, unresolved candidates, gaps, and unmapped flows.
- [x] Calculate ordinary daily valuation returns on no-flow dates.
- [x] Calculate daily Modified Dietz estimates on dated external-flow dates with an
  explicit default timing weight.
- [x] Calculate cumulative wealth, annualized daily volatility, and maximum drawdown only
  for an available series.
- [x] Add a CLI that writes atomic `0600` CSV output and privacy-minimized diagnostics.
- [x] Add synthetic parser, calculation, gating, and CLI tests.
- [x] Validate the strict blocking behavior against the private Fidelity inputs.
- [x] Run `make check`.

## Acceptance criteria

- Two or more ordered, unique, positive daily account values are required.
- Flow review must be explicitly confirmed and no `needs_review` candidate may remain.
- External flows use the signed convention: deposits positive, withdrawals negative.
- Every external flow maps to a daily valuation date and has a timing weight in `[0, 1]`
  or receives the documented default weight.
- A non-positive Modified Dietz denominator blocks output.
- Unavailable or partial evidence never produces performance metrics or an output CSV.
- Available output includes date, account value, net external flow, daily return,
  cumulative return, and evidence status.
- Output is written atomically with mode `0600`; replacement requires explicit approval.
- Diagnostics contain counts, dates, status, and issue codes, but no balances, amounts,
  transaction descriptions, account labels, identifiers, or input paths.
- All committed tests are synthetic and `make check` passes.

## Decision log

- 2026-07-13: Use provider daily NAV as the valuation leg; do not rebuild holdings and
  prices when that evidence is available.
- 2026-07-13: Keep CSV parsing in `ingest` and all return calculations in a pure
  `analysis` module.
- 2026-07-13: Require an explicit `flow_review_complete` attestation in addition to an
  empty unresolved-candidate set.
- 2026-07-13: Use a configurable `0.5` flow weight when only the date is known and label
  affected results `Modified Dietz estimate`, never exact TWR.
- 2026-07-13: Keep Sharpe out of this ETL until a same-date daily risk-free input contract
  exists.

## Progress log

- 2026-07-13: Confirmed with private validation inputs that a complete ordered daily value
  history and date-aligned flow candidates reach the intended gates; unresolved candidates
  remain blocking.
- 2026-07-13: Created this execution plan before implementation.
- 2026-07-13: Implemented typed daily-value and cash-flow ingestion, strict evidence
  gates, ordinary and daily Modified Dietz returns, cumulative wealth, annualized
  volatility, maximum drawdown, and a private atomic CSV writer.
- 2026-07-13: Added a guarded `make daily-returns` entrypoint that requires an explicit
  `FLOW_REVIEW_COMPLETE=1` attestation.
- 2026-07-13: Added ten synthetic daily-return and CLI tests. The complete harness passed
  with 27 Python tests and two frontend tests.
- 2026-07-13: Ran the CLI against private validation inputs. It recognized the available
  history, reported unresolved candidates and the missing review attestation, exited blocked,
  and wrote no customer return file.
- 2026-07-13: After the owner resolved every boundary movement, the workflow generated a
  private daily return series with the documented date-level Modified Dietz treatment; no
  private values were written to the repository.
- 2026-07-13: Clarified that the percentage attached to Fidelity's Balance chart is
  balance growth, not a provider-return comparator. It is not a reconciliation gate for
  the cash-flow-adjusted daily series.

## Validation commands

```bash
uv run pytest tests/test_daily_returns.py tests/test_daily_return_cli.py
uv run ruff check packages services tests scripts
uv run ruff format --check packages services tests scripts
make check
```

## Remaining external inputs

- An aligned daily risk-free return series to replace the tear sheet's fixed 4.00% annual
  assumption; the daily-return ETL itself remains risk-free-input agnostic
- Provider-calculated return evidence or valuations around intraday flows before any
  affected date is labeled exact TWR
- A provider-calculated return for the identical account and period if
  provider-verification is desired; Balance-chart growth is not a return comparator
