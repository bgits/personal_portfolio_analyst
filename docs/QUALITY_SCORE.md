# Quality score

Updated: 2026-07-14

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity CSV parsers plus tested BalanceHistory JSON ingestion | Validate against additional real exports |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates | Add statement PDF fixtures |
| Analytics | B | Tested deterministic proxy risk, risk-first comparisons, and a typed Tiingo adjusted-close benchmark adapter with cached no-lookahead alignment | Add governed factor returns and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Five-view responsive surface with a white consumer shell, readable type, a designer-reference decision summary, an explicitly ordered active-versus-passive key-stat rail, and a browser-validated print-ready paired Performance tear sheet | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first, pasted responses and raw uploads discarded | Required auth and tenant controls before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.

The designer-reference redesign and paired benchmark report passed the repository harness
with 68 Python and 22 frontend tests, focused metric-order, comparison-gating, risk-readout,
reading-order, and mobile-drawer regressions, deterministic synthetic browser checks from
1440 through 390 px including the compact-header boundary, contrast, document-overflow and
console inspection, reduced-motion behavior, and print-media inspection on
2026-07-14.
