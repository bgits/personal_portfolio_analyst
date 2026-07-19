# Import Fidelity data

Personal Portfolio Analyst needs current holdings, daily account values, and complete account
activity for one Fidelity account or account group. The app checks that the dates and account
information fit together before it saves an analysis.

## Choose a setup path

Open the dashboard, select **Set up account**, and choose either:

- **Guided import (AI assistant):** Give the analysis a local display name, copy the generated
  instructions, and paste them into a Codex task opened from this repository. You sign in to
  Fidelity yourself. The assistant gathers and checks the three inputs, then asks you to resolve
  any transfers before attaching the account to the local dashboard.
- **Import files yourself:** Collect the three inputs below, add them in the setup window, review
  every flagged activity item, and confirm that the activity covers the complete period.

## Before you begin

- Use the same Fidelity account or account group for all three inputs.
- Keep the Positions files at the same point in time when more than one file is needed.
- Make the Activity & Orders exports cover the entire daily balance-history period without gaps.
- Store private files outside this repository or under its ignored `.private/` directory.

## 1. Copy daily account values

1. In Fidelity, open **Portfolio Summary** and find the **Balance** chart.
2. Open browser developer tools, then choose **Network → Fetch/XHR**.
3. Filter for `BalanceHistory` and switch the chart to its longest available range.
4. Select the successful request, open **Response**, and copy only the response JSON.
5. Paste that response into **Paste BalanceHistory response** in the setup window.

Never copy request headers, cookies, request variables, authorization values, or cURL commands.

## 2. Download current positions

1. In Fidelity, open **Portfolio → Positions**.
2. Select the intended account or account group and confirm the holdings table is populated.
3. In the table actions or overflow menu, choose **Download**.
4. Add the resulting Positions CSV to the setup window.

Use the Positions download—not a balances, activity, orders, tax-lot, or statement export. When
multiple Positions files are needed, they must describe the same account group and point in time.

## 3. Download account activity

1. In Fidelity, open **Activity & Orders** for the same account.
2. Choose a custom date range matching the daily balance history and keep every activity category
   enabled.
3. Select **Download → Download as CSV**.
4. Fidelity exports cover up to 365 days, so longer periods need multiple files with contiguous
   date ranges and no gaps.
5. Add every Activity & Orders CSV to the setup window.

## Review and import

1. Select **Review selected activity**.
2. For every flagged item, choose **External deposit**, **External withdrawal**, or
   **Not external**.
3. Confirm that every flagged item was reviewed and that the activity covers the full account and
   date range.
4. Enter a local account display name and select **Import data**.

The app does not silently guess how a questionable transfer should be treated. Missing dates,
unresolved activity, mismatched inputs, and unsupported rows block or limit the affected result.

## What stays private

- The app never asks for Fidelity passwords or verification codes and cannot place trades.
- The dashboard checks original responses and files locally but does not save copies. Guided
  import keeps source files only in the private directory you choose.
- Only the account history, holdings, review decisions, and analysis needed by the dashboard are
  saved in the local application database.
- Optional external market-data and factor services receive only the limited fields described in
  [Security and privacy](SECURITY.md).

For exact accepted file shapes and analytical gates, see the
[V1 dashboard specification](product-specs/v1-dashboard.md#inputs).
