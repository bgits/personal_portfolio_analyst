---
name: fidelity-balance-history
description: Extract and validate Fidelity Portfolio Summary Balance chart history from an authenticated Chrome session, response-only JSON, or sanitized DevTools HAR. Use for any Fidelity account when capturing BalanceHistory data, producing daily account-value inputs, inspecting endpoint drift, or preparing NAV inputs for cash-flow-adjusted return analysis.
---

# Fidelity Balance History

Extract dated account values without collecting credentials or pretending that balance changes are investment returns. Produce a private `date,account_value` CSV plus privacy-minimized diagnostics.

## Non-negotiable boundary

- Treat Balance chart observations as account values (NAV), not daily returns.
- Never calculate returns from current holdings, cost basis, or unadjusted balance percentage changes.
- Require external cash flows before creating an investor return series. If flow timing is incomplete, label any Modified Dietz result as an estimate, never as time-weighted return.
- Never ask for or retain a password, MFA code, session cookie, authorization header, CSRF token, copied cURL command, or HAR exported with sensitive data.
- Never place customer data in fixtures, examples, the skill directory, or a repository. Write extracted data only to a user-selected private path.
- Do not place trades or mutate a Fidelity account.

## Workflow

### 1. Inspect the authenticated page

Use the Chrome control skill to claim the user's existing Fidelity Portfolio Summary tab. Confirm the intended account or account group, Balance card, chart range, observation count, and date range from the rendered page. Do not record account labels or identifiers in artifacts or diagnostics.

Inspect first-party page assets for a request whose URL path ends in `/ftgw/digital/portfolio/api/BalanceHistory`. Do not infer that an observed URL grants access outside the authenticated tab. Do not inspect browser-profile secrets.

Read [references/fidelity-endpoint.md](references/fidelity-endpoint.md) when the endpoint, request operation, or response shape needs verification. Treat the details as an observed, unsupported web contract that Fidelity may change.

### 2. Capture only the response body

Prefer a documented browser capability that returns the first-party response body without exposing request headers or credentials. When Chrome control cannot read response bodies, use the Computer Use skill to operate Chrome DevTools:

1. Open DevTools with **Command-Option-I** if it is not already open.
2. Select **Network**, enable Fetch/XHR, and filter for `BalanceHistory`.
3. Change the Balance chart range to trigger a request; choose the longest range the page currently offers.
4. Select the successful `BalanceHistory` row and open **Response**.
5. Focus the response code editor, press **Command-A**, then **Command-C**. Verify that DevTools reports the full response was selected.
6. Run the parser with `--clipboard`. It reads the JSON in memory and clears the sensitive clipboard content after loading it.

Never inspect or copy request headers, cookies, request variables, or cURL. Do not print the response body into the conversation or tool diagnostics.

### 2a. Verify range fidelity

Treat the parsed response's earliest date, latest date, and observation count as the authoritative coverage evidence. A chart that visibly displays a selected range does not prove that the captured `BalanceHistory` response covers that range.

If the response is shorter than the selected range, change the range again to trigger a fresh request and recapture only the response. If the discrepancy persists, record the shorter validated coverage as unavailable history; do not transcribe chart values, infer the missing period, or use balance growth as a substitute return series.

If DevTools automation is unavailable, ask for a response-only `.json` file. A sanitized HAR with response content is the final fallback; use it only after confirming it excludes sensitive request data.

Restore or leave DevTools according to the user's existing UI state. Finalize the controlled Chrome tab when browser work is complete.

### 3. Parse and validate

For an automated DevTools capture, run:

```bash
python .agents/skills/fidelity-balance-history/scripts/parse_balance_history.py \
  --clipboard --output /private/path/fidelity_account_values.csv
```

For a response-only file, run:

```bash
python .agents/skills/fidelity-balance-history/scripts/parse_balance_history.py \
  INPUT.json --output /private/path/fidelity_account_values.csv
```

The parser also accepts a sanitized `.har` file and chooses the parseable `BalanceHistory` response with the most observations. Add `--overwrite` only when the user has approved replacing the destination.

Review the diagnostics and confirm the source type, candidate count, observation count, date span, source ordering, and gap count. The parser fails on malformed observations, non-finite values, duplicate dates, fewer than two observations, absent response content, or an unrecognized schema. Do not silently drop failures.

### 4. Hand off to the return ETL

Use the CSV as the account-value leg of the ETL. Join it to externally sourced deposits, withdrawals, transfers, fees, and other flow classifications using a documented timing convention. Keep these layers explicit:

```text
Fidelity BalanceHistory -> daily account values
Fidelity activity export -> candidate external cash flows
reconciliation and timing policy -> cash-flow-adjusted return series
validated return series -> Sharpe, volatility, and max drawdown
```

Do not compute Sharpe ratio or return volatility from account-value changes until flows are reconciled. Compute max drawdown on a validated wealth index derived from returns; label any raw-balance drawdown as a different measure.

## Test the parser

After changing the parser, run:

```bash
python .agents/skills/fidelity-balance-history/scripts/test_parse_balance_history.py
```

Keep all test data synthetic and free of account identifiers.
