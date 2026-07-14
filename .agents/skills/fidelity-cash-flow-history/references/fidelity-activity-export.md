# Fidelity Activity export contract

This contract was observed from Fidelity's Activity & Orders web client. It is not a supported public API and may change without notice.

## UI behavior

- Activity & Orders exposes a **Download as CSV** action.
- A custom query can cover at most 365 inclusive calendar days.
- Custom history can reach five years back; older activity is directed to Documents.
- The export follows the account or account group selected in the Portfolio UI.
- Keeping all activity categories enabled preserves evidence needed to distinguish external flows from trades and internal movements.

Use contiguous windows with no overlap. For a 730-day example beginning 2024-01-01:

```text
2024-01-01 through 2024-12-30
2024-12-31 through 2025-12-30
```

## Observed CSV fields

The parser requires:

```text
Run Date
Action
Symbol
Description
Type
Amount ($)
Settlement Date
```

Other observed fields include price, quantity, commissions, fees, accrued interest, and cash balance. The normalized cash-flow output intentionally excludes the source description, account metadata, and cash balance.

## Classification policy

Auto-classify only unmistakable cash movements whose symbol is blank and whose sign agrees with the action:

- incoming: electronic funds received, incoming wire, direct deposit, check received, or contribution;
- outgoing: electronic funds paid or sent, outgoing wire, check paid, or withdrawal.

Route these to review:

- transferred or transfer-of-assets actions;
- journaled or journal actions;
- delivered-to or delivered-from actions;
- adjustments with no symbol;
- distributions with no symbol;
- explicit cash phrases carrying a security symbol;
- explicit cash phrases with missing or contradictory amount signs.

Exclude symbol-bearing distributions because they are normally security income or corporate actions, not investor withdrawals. Exclude purchases, sales, dividends, interest, taxes, fees, margin interest, money-market sweeps, collateral changes, and securities-lending movements from external cash flow.
Exclude exact zero-amount activity because it cannot change a cash-flow-adjusted return; do not route mathematically inert administrative entries to review.

These rules intentionally favor review over false certainty. Fidelity wording can vary by account type and transaction channel.

## Return integration

The output is evidence for external flows, not a completed return series. Apply a documented timing convention when joining a resolved flow to daily account value. A common close-to-close convention is:

```text
daily_return[t] = (ending_value[t] - external_flow[t]) / ending_value[t-1] - 1
```

Use this only when the flow is aligned to the same valuation interval and the denominator is positive. If intraday flow timing materially matters and no valuation exists around the flow, label a Modified Dietz result as an estimate rather than time-weighted return.
