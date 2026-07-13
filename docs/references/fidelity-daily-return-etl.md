# Fidelity daily-return reconstruction ETL

Status: feasibility assessed; implementation not started  
Evidence date: 2026-07-13  
Scope: Fidelity activity and balances CSV exports supplied for one brokerage account

## Decision

The supplied activity and balances exports cannot produce a daily portfolio-return
series by themselves.

- The activity export is an event ledger, not a valuation history.
- The balances export is one current snapshot, not a sequence of daily balances.
- The activity window contains positions that clearly predate the export, but neither
  file provides their opening or current security-level quantities.
- Neither file contains historical security prices or historical total account value.

A **reconstructed daily return estimate** is feasible for the covered window after
adding all of the following:

1. a Fidelity positions export dated at the reconstruction anchor;
2. daily security prices and a trading calendar;
3. explicit action, identifier, and corporate-action mappings;
4. external-cash-flow classification; and
5. reconciliation against the current balance and month-end statements.

The result must not be labeled provider-verified or exact time-weighted performance.
It becomes analytically usable only after every material holding is valued and the
reconstructed account value passes reconciliation gates.

## Observed source profile

The private CSVs remain outside the repository. The reproducible aggregate audit is
in `notebooks/fidelity_export_feasibility.ipynb`; it does not display account numbers,
holdings, descriptions, or dollar balances.

### Activity export

| Check | Observed result | ETL implication |
|---|---:|---|
| Parsed activity rows | 592 | Sufficient to exercise a real action classifier |
| Run-date coverage | 2025-07-18 through 2026-07-10 | Only about one year was exported |
| Distinct activity dates | 208 | Activity is not a daily valuation calendar |
| Weekdays in the span with no activity | 48 of 256 | Quiet days still require positions and prices |
| Distinct nonblank security identifiers | 71 | Requires an identifier-resolution layer |
| Exact duplicate rows | 0 | No observed duplicate-removal requirement in this file |
| Unclassified action rows after prefix mapping | 0 | The observed action vocabulary is fully classifiable |
| Symbols with only non-trade activity | 39 | Opening inventory exists outside the export window |
| Dividend symbols without a buy in the window | 34 | The export cannot establish initial quantities |
| Sell symbols without a buy in the window | 11 | A current or opening positions anchor is mandatory |

The file is UTF-8 with a byte-order mark. The 13-column activity header is on the
third physical row, followed by data, separators, and a legal footer. The parser must
locate the header signature and accept only rows matching its width; it must not
assume that the first row is the header or treat footer text as activity.

`Run Date`, `Action`, `Description`, `Type`, `Quantity`, `Amount ($)`, and
`Cash Balance ($)` are populated on all 592 activity rows. `Price ($)` is populated
only for priced position movements, and `Settlement Date` is populated for the 56
observed buys and sells. This sparsity is action-dependent rather than automatically
a data-quality failure.

### Balances export

| Check | Observed result | ETL implication |
|---|---:|---|
| Snapshot date | 2026-07-13 | One end-of-window checkpoint |
| Balance metrics | 17 | Includes account, margin, cash, and borrowing measures |
| Metrics with day-change values | 9 | At most one prior-day comparison, not a time series |
| Total account value present | Yes | Supports final NAV reconciliation |
| Margin market value present | Yes | Supports final component reconciliation |
| Security-level symbols or quantities | No | Cannot anchor the position ledger |

## The activity rows are not all economic trades or flows

The activity classifier rolls the observed 18 action prefixes into five portfolio-level
groups:

| Portfolio-level group | Rows | Share | Required treatment |
|---|---:|---:|---|
| Securities-lending bookkeeping | 271 | 45.8% | Preserve for audit; neutralize at whole-account position and flow grain |
| Income and expenses | 187 | 31.6% | Include in investment P&L; do not classify as external flow |
| Cash-core sweep and reinvestment | 72 | 12.2% | Treat as internal cash-to-position movement |
| Buys and sells | 56 | 9.5% | Apply quantity and reported cash deltas on trade date |
| Corporate actions | 6 | 1.0% | Resolve through an explicit corporate-action mapping or block the affected dates |

The classifier groups actions as follows:

- `YOU BOUGHT` and `YOU SOLD`: security quantity changes and internal cash changes.
- `PURCHASE INTO CORE ACCOUNT`, `REDEMPTION FROM CORE ACCOUNT`, and
  `REINVESTMENT`: internal core-position movements, not contributions or withdrawals.
- `DIVIDEND RECEIVED`, `INTEREST FULLY PAID`, and `LONG-TERM CAP GAIN`:
  investment income.
- `FEE CHARGED`, `FOREIGN TAX PAID`, and `MARGIN INTEREST`: investment expenses
  for a net-of-fee return; never add them back as withdrawals.
- `YOU LOANED`, `LOAN RETURNED`, and collateral mark-to-market rows: securities-
  lending subaccount bookkeeping. These movements must not change whole-account
  beneficial ownership or create external flows.
- Distributions, cash in lieu, option expiry, mergers, splits, spinoffs, symbol changes,
  and other reorganizations: explicit corporate-action records that require resolved
  predecessor/successor quantities and identifiers.
- Deposits, withdrawals, and transfers: external flows only when value crosses the
  selected portfolio boundary. Transfers between accounts included in one portfolio
  must net to zero.

No action in the supplied one-year window was labeled as an external deposit,
withdrawal, or electronic transfer. That is an observed property of this export, not
a safe default for future files.

## Required input contract

### Fidelity inputs

1. **Activity CSV**
   - Export the maximum available history for every included account.
   - Preserve both run date and settlement date.
   - Use reported amount as the cash delta; displayed price-times-quantity is a
     validation check because displayed prices may be rounded.
2. **Positions CSV**
   - Export on the same date as the balances snapshot.
   - Require security identifier, description, quantity, current price, market value,
     security type, and price date when provided.
   - Anchor reconstruction by reversing activity from the current quantities, or by
     rolling forward from a verified opening snapshot.
3. **Balances CSV**
   - Record the download date and normalized current balance measures.
   - Use total account value, market value, cash, debit, and accrued-interest measures
     only as checkpoints; do not treat one day-change column as a historical series.
4. **Monthly statements**
   - Use ending account value and external-flow summaries to reconcile month ends.
   - Do not manufacture daily observations between statements.

### Reference data

- Exchange trading calendar and account timezone, initially `America/New_York`.
- Stable asset master mapping Fidelity symbols/CUSIPs/options to provider identifiers.
- Daily USD closing prices for every owned security on every valuation date.
- Corporate-action records for splits, mergers, spinoffs, expirations, and identifier
  changes.
- Daily risk-free series and total-return benchmark series when Sharpe, beta, tracking
  error, or information ratio is requested.

Price data used for NAV must be either unadjusted plus explicit split actions, or
**split-adjusted but not dividend-adjusted**. Because Fidelity dividends are already
cash ledger events, using a dividend-adjusted price would double-count total return.

## Normalized records

Raw uploads are parsed in memory and discarded. Only typed normalized records enter
persistence.

### `ledger_event`

| Field | Meaning |
|---|---|
| `account_key` | Local HMAC or opaque identifier; never a raw account number |
| `source_fingerprint` | SHA-256 of the private input for reproducibility |
| `event_fingerprint` | Hash of normalized event fields plus occurrence ordinal |
| `source_row` | Physical row number for local error reporting only |
| `run_date` | Economic/trade date |
| `settlement_date` | Optional cash-settlement date |
| `action_code` | Stable normalized action enum |
| `asset_id` | Resolved internal asset identifier, nullable only with an issue |
| `quantity_delta` | Whole-account economic position change |
| `cash_delta` | Reported `Amount ($)` after parsing |
| `external_flow` | Cash or securities crossing the selected portfolio boundary |
| `income_or_expense` | Investment P&L cash component |
| `internal_bookkeeping` | Core, lending, collateral, or included-account transfer flag |
| `requires_review` | Unresolved or ambiguous event gate |

Use a fingerprint plus an occurrence ordinal rather than dropping identical-looking
rows. Two legitimate same-day events can share every economic field.

### Supporting records

- `balance_snapshot(account_key, as_of_date, metric_code, value, day_change)`
- `position_snapshot(account_key, as_of_date, asset_id, quantity, market_value)`
- `price_point(asset_id, valuation_date, close_usd, adjustment_policy, source)`
- `daily_account_value(account_key, valuation_date, cash, securities_value,
  liabilities, accrued_items, nav, pricing_coverage, reconciliation_status)`
- `daily_return(account_key, valuation_date, nav, external_flow, daily_return,
  cumulative_return, evidence_status)`

## ETL stages

### 1. Detect and validate private files

- Identify file type from header signatures rather than filenames.
- Strip UTF-8 BOM and normalize line endings.
- Reject missing, duplicate, or changed required columns.
- Ignore blank/footer rows only after the recognized data header.
- Compute a source fingerprint and reject accidental repeated imports idempotently.
- Never log raw descriptions, rows, account identifiers, or balances.

### 2. Parse at the ingestion boundary

- Parse dates as `MM/DD/YYYY` and currency using parentheses as negative signs.
- Preserve the original action only in process memory; persist the normalized enum.
- Emit issues for malformed dates, unparseable amounts, unknown action prefixes, or
  row-width drift.
- Keep analytics free of CSV, HTTP, SQLite, or Fidelity-specific parsing concerns.

### 3. Normalize economic events

- Apply the explicit action table above.
- Aggregate same-day deltas only after every source row has a stable identity.
- Neutralize securities-lending transfers and collateral rows at whole-account grain.
- Treat core sweeps as internal transfers between cash and the core position.
- Treat fees, taxes, and margin interest as return-reducing expenses.
- Block dates touched by unresolved corporate actions or identifiers.

### 4. Reconstruct positions and cash

Preferred approach for these exports:

1. Anchor quantities from the current positions export.
2. Walk normalized position deltas backward from the anchor date to the start of the
   activity window.
3. Re-run the same events forward and require exact recovery of the anchor quantities.
4. Aggregate cash deltas by run date for economic performance; retain settlement-date
   cash separately for brokerage reconciliation.
5. Carry positions and cash across quiet trading days.

Fidelity documents that performance reporting values trades on trade date rather than
waiting for settlement. The reconstruction should use run date for economic holdings
and settlement date only for cash-settlement checks. See Fidelity's
[Performance methodology](https://www.fidelity.com/webcontent/ap002390-mlo-content/20.04/help/learn_performancereporting.shtml).

### 5. Value each trading day

For every supported valuation date:

```text
securities_value_t = sum(quantity_asset,t * close_usd_asset,t)
NAV_t = cash_t + securities_value_t + accrued_items_t - liabilities_t
```

- Use end-of-day quantities after trade-date events.
- Use no price proxy for an unsupported holding.
- Do not silently forward-fill a market price across an open trading day.
- Mark non-trading-day ledger events and apply them at the next supported valuation
  boundary while retaining the original date.
- Model accrued margin interest separately when the balance or statement includes it;
  monthly postings alone may understate daily liabilities between postings.

### 6. Remove only external cash-flow effects

With no external flow on day `t`:

```text
r_t = NAV_t / NAV_(t-1) - 1
```

When only the date—not the intraday time—of an external flow is available, use a
daily Modified Dietz estimate:

```text
r_t = (NAV_t - NAV_(t-1) - flow_t) / (NAV_(t-1) + weight_t * flow_t)
```

Defaulting `weight_t` to `0.5` is an explicit estimate, not exact TWR. If valuations
immediately before external flows become available, split the day into subperiods and
geometrically link the subperiod returns.

### 7. Reconcile before publishing metrics

The pipeline must pass all of these gates:

- Current position quantities recover the positions anchor exactly within instrument
  precision.
- All material holdings have resolved identifiers and prices on every valuation date.
- Reconstructed final NAV matches the balance snapshot within a documented,
  configurable tolerance.
- Reconstructed month-end NAV matches statements, with every difference attributed to
  price source, accrued interest, timing, an excluded holding, or a parsing issue.
- External flows reconcile to statement additions/subtractions after internal transfers
  and fees are removed from the flow definition.
- No date affected by an unresolved corporate action contributes a return.

Tolerance values should be calibrated from multiple real accounts before becoming
hard-coded product policy. Until that calibration exists, any unexplained difference is
a blocking issue rather than a silently accepted residual.

### 8. Produce evidence-labeled output

| Status | Meaning | Metrics allowed |
|---|---|---|
| `verified_provider` | Fidelity or another authorized provider supplied the return/NAV | Provider-supported metrics |
| `reconstructed` | Complete ledger, price, flow, and reconciliation gates passed | Daily metrics labeled reconstructed |
| `partial` | Some positions, dates, or events are unresolved | Coverage diagnostics only |
| `unavailable` | No inventory anchor or valuation evidence | No performance metrics |

For a complete reconstructed daily series:

- volatility uses daily sample standard deviation times `sqrt(252)`;
- Sharpe uses daily portfolio return minus a same-date daily risk-free return, then
  annualizes by `sqrt(252)`;
- maximum drawdown uses the daily cumulative wealth index, not month-end values;
- beta and tracking error use an aligned benchmark total-return calendar; and
- all metrics state the observation count, date range, exclusions, and evidence status.

## Proposed module boundaries

Keep the repository dependency direction `types -> ingest -> analysis -> service -> UI`:

- `portfolio_analyst/ingest/fidelity_activity.py`: header detection and typed activity parsing
- `portfolio_analyst/ingest/fidelity_balances.py`: vertical snapshot parsing
- `portfolio_analyst/analysis/ledger.py`: action normalization and ledger roll-forward/backward
- `portfolio_analyst/analysis/valuation.py`: provider-neutral daily valuation
- `portfolio_analyst/analysis/returns.py`: flow adjustment and time-series metrics
- service adapters: market prices, corporate actions, trading calendar, and persistence

Market data must enter analytics through explicit provider interfaces. Large daily
histories belong in partitioned Parquet as anticipated by `ARCHITECTURE.md`; analytics
must not import service or storage implementations.

## Required automated tests

Use synthetic fixtures only. Minimum behavior coverage:

- BOM, preamble, footer, row-width drift, and changed header handling;
- parentheses/negative currency and optional settlement-date parsing;
- stable event fingerprinting and legitimate duplicate preservation;
- action-prefix coverage with unknown-action failure;
- buy/sell trade-date quantity and cash signs;
- core sweep and dividend reinvestment neutrality;
- securities-lending and collateral neutrality at whole-account grain;
- fees, foreign tax, and margin interest reducing net performance;
- deposit/withdrawal classification and included-account transfer netting;
- split, merger, spinoff, cash-in-lieu, and option-expiry mappings;
- reverse-then-forward quantity recovery from a positions anchor;
- missing-price, stale-price, unresolved-identifier, and incomplete-calendar gates;
- final-balance and month-end-statement reconciliation failures;
- no metrics when evidence status is `partial` or `unavailable`; and
- idempotent re-import of the same source fingerprint.

## Next collection step

Before implementing the daily engine, collect:

1. a positions CSV from the same account and date as the supplied balances export;
2. a new activity export using Fidelity's maximum available date range;
3. two or three month-end statements inside the activity window; and
4. a decision on the daily market-price and corporate-action provider.

The current files can then become private local validation inputs while all committed
tests remain synthetic.
