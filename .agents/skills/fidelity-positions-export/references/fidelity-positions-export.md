# Fidelity positions export observed contract

This workflow uses Fidelity's authenticated Portfolio Positions page. It is not a supported
public API and its labels or download placement may change.

## UI behavior

- The selected Portfolio account or account group determines the holdings included in the
  Positions view and downloaded file.
- A read-only download or export control produces a CSV of the currently selected positions.
- The export can include a preamble before the actual header and may include total or pending
  rows that are not holdings.
- Export only after verifying the selected account boundary and a populated positions table.
- Never use adjacent trade, transfer, buy, sell, or account-management actions.

## Accepted CSV evidence

The Portfolio Analyst parser searches the first 30 lines for a recognizable header. It
requires a symbol/ticker column and a current-value/market-value column. It can also consume:

- description or security name;
- quantity or shares;
- current price;
- total cost basis;
- security or asset type; and
- price date.

Rows that cannot provide a parseable market value become validation issues. Duplicate symbols
are aggregated and disclosed. Missing cost basis remains unknown, never zero. Unsupported
security types stay visible with an exclusion reason.

## Privacy-safe handling

Rename the downloaded file with an account-neutral date, move it outside the repository, and
set mode `0600`. Validation diagnostics may contain counts, date coverage, and issue codes but
must not contain holdings, symbols, descriptions, values, account metadata, filenames, or
paths. The local API parses the file in memory and persists normalized holdings only.

## Drift handling

If the download control is absent or the validator reports an unknown schema:

1. Reconfirm the selected account and Positions view from the rendered page.
2. Inspect visible page wording and the downloaded header without exposing customer rows.
3. Update this reference, the ingestion parser, synthetic fixtures, and tests together.
4. Do not substitute a balances, activity, orders, tax-lot, or statement export.

