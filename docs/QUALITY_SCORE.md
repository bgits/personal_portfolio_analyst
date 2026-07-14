# Quality score

Updated: 2026-07-14

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity CSV parsers plus tested BalanceHistory JSON ingestion | Validate against additional real exports |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates | Add statement PDF fixtures |
| Analytics | B | Tested deterministic proxy risk, risk-first comparisons, and a typed Tiingo adjusted-close benchmark adapter with cached no-lookahead alignment | Add governed factor returns and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, gated benchmark-relative metrics, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Five-view responsive surface with a browser-validated, print-ready Performance tear sheet | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first, pasted responses and raw uploads discarded | Required auth and tenant controls before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.
