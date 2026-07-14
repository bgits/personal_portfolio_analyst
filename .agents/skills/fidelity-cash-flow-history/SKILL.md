---
name: fidelity-cash-flow-history
description: Export, merge, and conservatively classify Fidelity Activity & Orders CSV history for any account. Use when an authenticated Fidelity session must provide deposits, withdrawals, transfers, journals, or other external-flow evidence over the same dates as BalanceHistory before constructing daily returns.
---

# Fidelity Cash Flow History

Obtain Fidelity activity over a target date range and produce a private cash-flow candidate CSV. Accept only explicit external cash movements automatically; route ambiguous transfers and in-kind activity to review.

## Non-negotiable boundary

- Never ask for or retain a password, MFA code, cookie, authorization header, CSRF token, copied cURL command, or browser-profile secret.
- Never commit downloaded activity, normalized customer cash flows, account labels, account identifiers, transaction descriptions, or balances.
- Keep raw exports and normalized output outside the repository with owner-only permissions.
- Do not equate Fidelity's UI categories or the word `distribution` with external cash flow.
- Do not calculate daily returns until every review candidate is resolved and the flow-adjusted series is reconciled.
- Do not place trades, transfer funds, or otherwise mutate a Fidelity account.

## Workflow

### 1. Establish the target period

Read the start and end dates from the validated Fidelity BalanceHistory output. Use the same selected Fidelity account or account group for Activity & Orders. Never print the account fragment, label, or identifier into diagnostics.

### 2. Export contiguous activity windows

Use the Chrome control skill to claim the authenticated Portfolio Summary tab and preserve its account-selection fragment when navigating to `/ftgw/digital/portfolio/activity`. Verify the intended selection from the page without recording it.

Fidelity's custom Activity filter accepts any period of at most 365 inclusive calendar days going back five years. Split longer targets into adjacent, non-overlapping windows:

```text
next_start = prior_end + 1 calendar day
next_end   = min(next_start + 364 calendar days, target_end)
```

For each window:

1. Open the time filter and select **Custom**.
2. Fill the ISO dates using the `From date*` and `To date*` labels. The current UI may
   expose `#input-from-date` and `#input-to-date`, but label-based targeting is more stable
   after reopening the filter.
3. Apply the range and verify both the displayed filter and loaded record count.
4. Leave all activity categories enabled; classification happens after export.
5. Select **Download** and then **Download as CSV**.
6. Immediately rename the file to an account-neutral form such as `Fidelity_Activity_YYYY-MM-DD_to_YYYY-MM-DD.csv` and set mode `0600`.

Downloading a CSV is read-only account access. Never open transfer or trade actions.

### 3. Normalize cash-flow candidates

Run:

```bash
python .agents/skills/fidelity-cash-flow-history/scripts/normalize_activity_cash_flows.py \
  Fidelity_Activity_2024-01-01_to_2024-12-30.csv \
  Fidelity_Activity_2024-12-31_to_2025-12-30.csv \
  --expected-start 2024-01-01 \
  --expected-end 2025-12-30 \
  --output /private/path/fidelity_cash_flow_candidates.csv
```

The parser:

- locates Fidelity's header after any account metadata;
- validates the expected schema and dates;
- merges and deduplicates multiple exports;
- verifies declared date windows from account-neutral filenames when possible;
- accepts only explicit external cash phrases with a blank symbol and consistent amount sign;
- routes transfers, journals, deliveries, adjustments, and ambiguous cash distributions to `needs_review`;
- excludes trades, income, fees, taxes, financing-subaccount mechanics, and symbol-bearing security distributions;
- redacts account-like tokens from the action text;
- writes only candidate rows with owner-only permissions;
- emits diagnostics without paths, account metadata, descriptions, or dollar amounts.
- omits exact zero-amount administrative activity because it cannot affect a return.

Read [references/fidelity-activity-export.md](references/fidelity-activity-export.md) when changing the UI steps, schema, or classification rules.

### 4. Resolve and reconcile

Review every `needs_review` row against its source transaction. Classify an event as external only when value entered or left the measured account boundary. Treat transfers between subaccounts inside that boundary as internal.

Use the signed convention:

- deposit into the measured account: positive external flow;
- withdrawal from the measured account: negative external flow.

Do not infer a zero-flow period merely because the explicit-flow output is empty. Reconcile candidate flows against the BalanceHistory path and any Fidelity provider-calculated performance. Explain unresolved differences before computing returns.

## Test the parser

After changes, run:

```bash
python .agents/skills/fidelity-cash-flow-history/scripts/test_normalize_activity_cash_flows.py
```

Keep every committed test synthetic and free of account identifiers.
