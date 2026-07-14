# Fidelity BalanceHistory observed contract

This contract was observed from Fidelity's Portfolio Summary web client. It is not a supported public API and may change without notice.

## Network request

- Method: `POST`
- URL path: `/ftgw/digital/portfolio/api/BalanceHistory`
- Operation name: `BalanceHistory`
- Chart ranges observed in the client: `1M`, `YTD`, `1Y`, `3Y`
- Variables: `range` and `acctList`
- Account-list entries contain an account number and account type. Treat both as private financial data and never put them in skill files, logs, examples, or diagnostics.

The client operation is structurally:

```graphql
query BalanceHistory($range: String, $acctList: [AccountInput]) {
  balanceHistory(range: $range, acctList: $acctList) {
    sysMsg { type code message detail source }
    balHistoryDetail {
      requestedDateRangeGainLoss
      requestedDateRangeGainLossPct
      balances { date value }
    }
  }
}
```

Expected response location:

```text
data.balanceHistory.balHistoryDetail.balances[]
```

Some responses expose `balHistoryDetail` at the top level instead. Each balance observation contains `date` and `value`; the parser finds either shape without requiring account metadata.

## Interpretation

The chart is a daily account-value history, not a daily investment-return history. Deposits, withdrawals, and transfers can change the value even when the portfolio has no gain or loss. A direct `value[t] / value[t-1] - 1` calculation is invalid whenever external flows occur.

Fidelity states that historical Balance information uses overnight pricing, which can differ from regular market prices. Preserve this provenance in downstream metadata.

A separately observed performance request asks for time-weighted (`TW`) account performance but returns cumulative standard-period figures for the UI. It was not observed to expose a daily return series. Do not combine cumulative figures with Balance observations to manufacture daily returns.

## Privacy-safe capture

Prefer the selected request's **Response** JSON:

1. In Chrome DevTools Network, filter `BalanceHistory`.
2. Toggle the chart to the longest available range to issue a fresh request.
3. Select the request and copy only the **Response** JSON.
4. Do not copy request headers, cookies, request variables, or a cURL command.

Use a sanitized HAR with response content only when it excludes sensitive request data. Delete any raw capture after extracting and validating the private output CSV.

## Drift handling

If the request is absent or the parser reports an unknown schema:

1. Reconfirm the user is on Portfolio Summary and the Balance chart was toggled.
2. Inspect current first-party assets and the response body without exposing secrets.
3. Update this reference, parser tests, and parser together.
4. Continue to name the output `account_value`; do not rename it `return` because the transport changed.

If the rendered chart's selected range is longer than the validated response span, treat the response span as authoritative. Re-trigger the range selection and capture a new response; do not reconstruct the missing dates from the chart or from changes in account value.
