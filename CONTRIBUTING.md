# Contributing

Personal Portfolio Analyst handles sensitive financial evidence and makes analytical claims
that require explicit data gates. Contributions should preserve both boundaries.

## Set up and validate

```bash
make setup
make check
```

Use the repository's Make targets instead of adding one-off setup or validation instructions.
If a recurring command is missing, add it to the harness.

## Before changing behavior

- Read [AGENTS.md](AGENTS.md) for the repository map and product rules.
- Open the narrowest source-of-truth document for the change.
- Add or update an execution plan when implementation decisions or scope change.
- Add tests for behavior changes and untrusted input boundaries.
- Update documentation and code together when they disagree.

## Engineering boundaries

The enforced dependency direction is `types → ingest → analysis → service → UI`. Parse
untrusted file shapes at the ingestion boundary. Keep analytics deterministic and independent
of FastAPI, SQLite, React, and service modules.

Never infer performance from current holdings or cost basis, call Modified Dietz estimates
time-weighted returns, hide missing evidence, or present proxy factor output as licensed data.
The application does not collect brokerage passwords or MFA codes and cannot execute trades.

## Financial-data safety

Only synthetic, visibly illustrative financial data may be committed. Keep private brokerage
inputs and derived outputs outside the repository or under the ignored `.private/` directory.
Do not include live holdings, balances, transactions, filenames, paths, screenshots, hashes,
or diagnostics in code, fixtures, plans, notebooks, issues, or commit messages.

Run `make publication-check` before publishing changes and read
[Security and privacy](docs/SECURITY.md) for the complete boundary.
