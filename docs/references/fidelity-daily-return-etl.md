# Fidelity daily-return ETL

Status: implemented as a local analytics-library pipeline and private-output CLI
Evidence boundary: user-supplied daily account values plus fully reviewed external flows

## Decision

For the dashboard, parse a pasted BalanceHistory response JSON already in the user's possession
plus Fidelity Activity exports as external-flow evidence. The offline CLI may instead parse a
normalized daily account-values CSV already held by the user. Do not reconstruct holdings or
historical prices when daily account values are available.

The two inputs answer different questions:

```text
BalanceHistory JSON or normalized account-values CSV -> measured value on each valuation date
Activity export -> what value crossed the measured account boundary
```

Balance changes are not returns until activity review is complete. The pipeline refuses
to write output while any candidate remains `needs_review` or the caller has not
explicitly confirmed completion of the flow review.

## Input contracts

### Daily account values

The dashboard accepts the supported BalanceHistory response JSON shape and immediately normalizes
it into the same typed observations. It never persists the raw response. The offline CLI accepts:

Required columns:

```text
date,account_value
```

- `date` uses ISO `YYYY-MM-DD`.
- `account_value` must be finite and positive.
- Column names are case-, common-separator-, and order-independent; duplicate normalized or
  synonymous columns are rejected as ambiguous.
- Dates must be unique and are normalized into ascending order.
- A calendar gap greater than the configured tolerance is blocking until explained.

### Cash-flow candidates

Required columns:

```text
date,flow_amount,direction,status
```

Optional columns used by the ETL:

```text
timing_weight,rule
```

Reviewed-flow and raw Activity column matching is case-, common-separator-, and order-independent.
Raw Activity overlap deduplication uses canonical field order rather than source column position.
Additive unknown columns are ignored, while ambiguous normalized headers and missing required
fields fail closed.

Allowed statuses:

| Status | Treatment |
|---|---|
| `explicit_external_flow` | Include after sign and direction validation |
| `resolved_external_flow` | Include after human boundary review |
| `resolved_non_external` | Exclude from external flows |
| `needs_review` | Block the complete return series |

The signed convention is deposits positive and withdrawals negative. Every included
external flow must map to a daily valuation date. Multiple flows on one date are
preserved and aggregated only for the return calculation.

## Return calculation

On a date with no external flow:

```text
r_t = NAV_t / NAV_(t-1) - 1
```

When only the date of one or more external flows is known:

```text
net_flow_t      = sum(flow_i)
weighted_flow_t = sum(weight_i * flow_i)

r_t = (NAV_t - NAV_(t-1) - net_flow_t)
      / (NAV_(t-1) + weighted_flow_t)
```

The default weight is `0.5`. This is a daily Modified Dietz estimate, not exact
time-weighted return. A non-positive denominator or a result at or below negative 100%
blocks the series.

The first valuation establishes the wealth-index base and has no daily return.
Subsequent returns are geometrically linked. Annualized volatility uses sample daily
standard deviation times `sqrt(252)`. Maximum drawdown uses the linked wealth index.
The ETL deliberately remains unaware of risk-free inputs. The later strategy tear sheet
uses a disclosed fixed 4.00% annual effective assumption for Sharpe-family metrics until an
aligned daily risk-free series replaces it.

## Evidence labels

| Label | Meaning |
|---|---|
| `initial_value` | Starting NAV; no return interval exists |
| `daily_valuation` | Reviewed interval with no external flow |
| `modified_dietz_estimate` | Date-only external flow was timing-weighted |
| `unavailable` | A validation or evidence gate blocked the series |

Neither daily valuation nor Modified Dietz labels claim provider-verified TWR.

## Offline operator workflow

1. Select a complete normalized daily account-values CSV already on the device.
2. Select Activity files the user downloaded directly for the identical account boundary and
   date range.
3. Review each candidate against the source activity. Change its status only after
   deciding whether value crossed the measured portfolio boundary.
4. Add `timing_weight` only when supported; otherwise retain the documented default.
5. Run:

```bash
make daily-returns \
  BALANCE_CSV=.private/daily_account_values.csv \
  CASH_FLOW_CSV=.private/reviewed_cash_flow_candidates.csv \
  OUTPUT=.private/daily_returns.csv \
  FLOW_REVIEW_COMPLETE=1
```

Use `OVERWRITE=1` only after approving replacement of an existing output. Optional
`FLOW_WEIGHT` and `MAX_CALENDAR_GAP_DAYS` values pass through to the CLI. The Make
target refuses to run unless `FLOW_REVIEW_COMPLETE=1` is supplied explicitly. The CLI
writes atomically with mode `0600` and emits diagnostics containing counts, dates,
status, and issue codes rather than customer balances, flow amounts, descriptions,
account labels, identifiers, or file paths.

## Module boundaries

- `portfolio_analyst/types.py`: stable daily-value, flow, point, and series records
- `portfolio_analyst/ingest/daily_history.py`: untrusted CSV parsing and normalization
- `portfolio_analyst/analysis/daily_returns.py`: pure return and metric calculation
- `scripts/build_daily_return_history.py`: private local file adapter

The dependency direction remains `types -> ingest -> analysis -> service -> UI`.
Analytics does not import CSV, service, storage, or Fidelity session code.

## Current validation state

Private validation demonstrated that unresolved activity blocks output and that the same ETL
can generate a private series only after every account-boundary movement is reviewed. No
customer values are stored in the repository. The series remains an estimate because flow timing
is available only by date. A provider-verified label would require a provider-calculated return
for the identical account and period.

The repository does not obtain Fidelity evidence for the user. Any future automated Fidelity
integration requires Fidelity's written authorization or an approved Fidelity Access integration.
