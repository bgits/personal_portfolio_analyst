# V1 dashboard product specification

## Outcome

A user can upload a supported Fidelity positions export and reach a trustworthy,
visually clear portfolio overview in under five minutes. Optional monthly history
unlocks explicitly labeled performance estimates.

## Supported V1 accounts and holdings

- Personal brokerage, IRA, Roth IRA, and HSA exports
- Long-only stocks, ETFs, mutual funds, and cash
- One to 250 normalized positions

Options, shorts, bonds, CDs, annuities, private holdings, and multi-currency
positions may be displayed but are not promised full model coverage.

## Inputs

### Required positions CSV

The parser recognizes common Fidelity labels for symbol, description, quantity,
price, current value, cost basis, security type, and price date. It tolerates a
preamble and currency formatting. Rows that cannot be safely interpreted become
validation issues.

### Optional monthly history CSV

Required columns:

`period_end, beginning_value, ending_value, contributions, withdrawals`

Optional columns:

`fees, benchmark_return`

History produces Modified Dietz estimates. It does not claim exact TWR.

## Capability gates

| Capability | Required evidence |
|---|---|
| Allocation and concentration | Valid positions and positive total value |
| Proxy risk and transitions | Supported positive-value holdings |
| Performance estimate | Valid contiguous monthly history |
| Verified performance | Not implemented; requires provider return or exact valuation evidence |
| Tax-aware transition | Not implemented; requires lot-level cost basis |

## Views

- Overview
- Risk
- Rebalance Lab
- Performance
- Data & Methodology

## Non-goals

- Brokerage login automation
- Trading or order generation
- Maximum-Sharpe optimization
- Licensed Barra claims
- Public multi-tenant hosting
- Tax advice or personalized investment advice

## Acceptance criteria

- Standard synthetic Fidelity exports import without manual mapping.
- Displayed market values reconcile to the normalized holdings sum.
- Data and model limitations are adjacent to affected results.
- Risk targets are long-only and sum to one within numerical tolerance.
- Performance never appears when history validation fails.
- The complete repository passes `make check`.
