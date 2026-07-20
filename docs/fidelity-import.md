# Import Fidelity data

Personal Portfolio Analyst supports one Fidelity setup method: manually paste JSON and select
files already in your possession. The application does not sign in to Fidelity, control a
Fidelity page, capture an authenticated session, or obtain account information on your behalf.

This boundary follows Fidelity's current [Terms of Use](https://www.fidelity.com/terms-of-use),
which restrict unapproved third-party tools that automate or assist obtaining, downloading,
transferring, or transmitting Fidelity account information.

## Inputs you need

Open the dashboard and select **Set up account**. Provide all three inputs for the same Fidelity
account or account group:

1. A BalanceHistory response JSON object already in your possession.
2. One or more current Positions CSVs from the same point in time.
3. One or more Activity & Orders CSVs covering the balance-history period, or reviewed cash-flow
   CSVs with `date,flow_amount,direction,status` columns.

The app validates these inputs together before it saves an analysis. If you do not already possess
complete balance history and account activity, daily performance remains unavailable; the app does
not retrieve the missing evidence.

## BalanceHistory response JSON

Paste a response JSON object already in your possession. It must contain exactly one positive
account value for each valuation date. This synthetic example shows the accepted shape only:

```json
{
  "balHistoryDetail": {
    "balances": [
      {"date": "07/17/2026", "value": 100000.00},
      {"date": "07/18/2026", "value": 100250.00}
    ]
  }
}
```

- Each balance must contain a supported date and a finite, positive value.
- Dates must be unique. The parser normalizes them into ascending order.
- `balances`, `date`, and `value` are matched without regard to capitalization, common separators,
  or object-field order. Other wrapper names and nesting may change without affecting discovery.
- Exact duplicate JSON fields and two fields that normalize to the same required meaning are
  rejected as ambiguous.
- Unexplained calendar gaps greater than the supported tolerance block the return series.
- Paste only the response object. Never paste credentials, cookies, headers, or other session
  data.

The raw response is parsed in memory and discarded. Use only JSON you already possess and are
authorized to use. Do not ask an assistant or other third-party tool to obtain it from an
authenticated Fidelity session.

After a successful import, open **Data & assumptions** and select **Export balance history** to
download the current revision's normalized values as a CSV with `date,account_balance` columns.
The rows contain only the valuation dates and account values supplied through the accepted JSON;
the app does not fill missing dates or recreate the discarded response.

The same page can export daily performance, the current normalized holdings, or a full analysis
package. Daily performance combines accepted values, reviewed flows, derived returns, and any
available exact-date comparison evidence. The ZIP keeps different datasets in focused CSV files
and records their portfolio revision and evidence status in `manifest.csv`. Archived revision
cards download the analysis saved with that revision; they never borrow newer holdings or model
evidence. None of these downloads recreates the raw BalanceHistory response, positions files, or
Activity & Orders rows.

## Positions CSVs

Download positions yourself through the Fidelity interface, then select the resulting CSV files
in the setup window. Every selected file must describe the same account boundary and point in
time. Do not substitute balances, activity, orders, tax-lot, or statement exports.

Positions require a recognized symbol/ticker field and current/market-value field. Common labels
for description, quantity, last price, cost basis, security type, and price date are optional.
Capitalization and column order do not matter. Spaces, underscores, hyphens, camel case, common
`($)` currency suffixes, a UTF-8 byte-order mark, a header within the first 30 rows, and additive
unknown columns are tolerated. A duplicate normalized header or both `Current Value` and
`Market Value` in the same file are ambiguous and rejected rather than resolved by position.

## Activity and cash-flow CSVs

Download Activity & Orders files yourself through the Fidelity interface. Use the same account
boundary and a date range that fully covers the pasted balance history. Longer periods may need
multiple contiguous files. Keep every activity category so review does not silently omit a
possible deposit, withdrawal, transfer, journal, delivery, adjustment, or distribution.

The app can also accept a reviewed cash-flow CSV with:

```text
date,flow_amount,direction,status
```

For raw Activity & Orders files, select **Review selected activity**. For every flagged item,
choose **External deposit**, **External withdrawal**, or **Not external**, then confirm that the
complete account and date range was reviewed. The app does not silently guess how a questionable
transfer should be treated.

Raw Activity requires run date, action, symbol, and amount fields. Description, transaction type,
settlement date, account number, and account name are used when present to distinguish overlapping
rows, but their absence does not block classification. Header capitalization, common separators,
column order, a UTF-8 byte-order mark, a preamble, and additive unknown columns do not affect the
result. Overlapping exports remain deduplicated after a column reorder. ISO, four-digit-year U.S.,
and two-digit-year U.S. run dates are accepted. Ambiguous synonymous headers, non-finite amounts,
and malformed transaction rows are rejected.

## Schema-change boundary

The importer deliberately distinguishes presentation drift from a semantic contract change.
Known meaning with different case, order, or common punctuation is normalized. A newly named field
whose meaning is not in the governed alias catalog fails with a missing-column error; it is not
guessed from its location or sample values. A different delimiter, non-UTF-8 encoding, different
Fidelity export type, or changed value semantics requires a reviewed importer update and synthetic
regression fixture. This makes future unsupported changes visible without risking a plausible but
incorrect portfolio.

## Privacy and compliance boundary

- JSON is pasted and files are selected by the user, then parsed locally in memory. The raw JSON
  and original uploads are discarded.
- The app never asks for Fidelity passwords, verification codes, cookies, or account-session
  secrets and cannot place trades.
- Only normalized holdings, account values, reviewed cash-flow decisions, and analysis needed by
  the local dashboard are saved.
- Missing dates, unresolved activity, mismatched inputs, and unsupported rows block or limit the
  affected result.
- The retired assistant and browser-automation workflows are not supported, even when the user is
  already signed in.
- Any future automated Fidelity integration requires Fidelity's written authorization or an
  approved Fidelity Access integration.

For exact accepted file shapes and analytical gates, see the
[V1 dashboard specification](product-specs/v1-dashboard.md#inputs).
