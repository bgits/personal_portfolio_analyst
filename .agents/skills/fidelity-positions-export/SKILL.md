---
name: fidelity-positions-export
description: Download and privacy-safely validate a current Fidelity Portfolio Positions CSV from an authenticated Chrome session. Use when Portfolio Analyst needs the holdings snapshot leg of a Fidelity account setup, a fresh positions export, current allocation inputs, or a Codex-led import alongside BalanceHistory and Activity cash-flow evidence.
---

# Fidelity Positions Export

Export the current holdings snapshot without collecting credentials or treating holdings as
performance evidence. Produce one private Fidelity positions CSV and privacy-minimized
validation diagnostics.

## Non-negotiable boundary

- Never ask for or retain a password, MFA code, cookie, authorization header, CSRF token,
  account number, copied cURL command, or browser-profile secret.
- Treat positions as a current snapshot for allocation and risk analysis, never as daily
  return history.
- Never print holdings, symbols, descriptions, quantities, prices, cost basis, market
  values, account labels, identifiers, filenames, or private paths into the conversation.
- Keep the downloaded CSV outside the repository in a user-selected private directory with
  mode `0600`. Never place customer data in fixtures, examples, or the skill directory.
- Do not place trades, open trade tickets, transfer funds, or mutate the Fidelity account.

## Workflow

### 1. Confirm the selected account boundary

Use the Chrome control skill to claim the user's existing signed-in Fidelity Portfolio tab.
Confirm the intended account or account group from the rendered page without recording its
label or identifier. Open the Positions view and verify that it shows a populated current
holdings table.

Read [references/fidelity-positions-export.md](references/fidelity-positions-export.md) when
the download control, page wording, or CSV shape needs verification. Treat the UI as an
observed, unsupported contract that Fidelity may change.

### 2. Download one current positions CSV

Use the page's read-only download or export control for positions. Do not use browser-profile
storage or inspect request headers. After the download completes:

1. Move it immediately to the user-selected private directory.
2. Give it an account-neutral name such as `Fidelity_Positions_2026-07-13.csv`.
3. Set mode `0600`.
4. Do not open the file in a spreadsheet application unless the user asks.

If Chrome file downloads require permission, ask only for the documented file-download
permission. Do not broaden website or filesystem access.

### 3. Validate without echoing customer data

From the Portfolio Analyst repository, run:

```bash
uv run python .agents/skills/fidelity-positions-export/scripts/validate_positions_export.py \
  /private/path/Fidelity_Positions_2026-07-13.csv
```

Review only the emitted readiness status, holding count, supported count, snapshot-date
coverage, issue-code counts, and private-file-mode result. The validator must not emit
holdings, values, account metadata, filenames, or paths. Stop on an unrecognized schema,
empty portfolio, non-positive total value, excessive holding count, insecure file mode, or
any high/critical parsing issue.

### 4. Hand off to Portfolio Analyst

For a snapshot-only import, use the dashboard's manual file path and let the local API parse
the CSV in memory.

For a complete Codex-led setup:

1. Use `$fidelity-balance-history` for the matching daily account-value leg.
2. Use `$fidelity-cash-flow-history` for complete matching activity coverage.
3. Resolve every `needs_review` cash-flow candidate with the user.
4. Run the repository's guarded `make codex-import` command with the three private CSV paths,
   an account display name, and `FLOW_REVIEW_COMPLETE=1` only after review is actually complete.
5. Report the created local portfolio ID, evidence status, observation count, and date span;
   do not report balances, returns, holdings, flow amounts, descriptions, or private paths.

## Test the validator

After changing the validator, run:

```bash
uv run python .agents/skills/fidelity-positions-export/scripts/test_validate_positions_export.py
```

Keep every test synthetic and free of account identifiers.

