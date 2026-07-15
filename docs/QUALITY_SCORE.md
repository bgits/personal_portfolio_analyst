# Quality score

Updated: 2026-07-14

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity CSV parsers plus tested BalanceHistory JSON ingestion | Validate against additional real exports |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates | Add statement PDF fixtures |
| Analytics | B | Deterministic proxy risk with typed low-confidence evidence, modeled-universe contribution explanations, an exact capped correlation/covariance projection, fixed current-snapshot shocks, risk-first comparisons, and a typed Tiingo adjusted-close benchmark adapter | Add governed per-security adjusted histories, shrinkage validation, factor returns, and a sourced risk-free series; empirical position covariance remains proxy-limited |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Five-view responsive surface with modeled-capital-versus-modeled-risk interpretation, an accessible proxy matrix with exact scope disclosure, explicit shock evidence on Risk, and a print-ready paired Performance tear sheet | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first, pasted responses and raw uploads discarded | Required auth and tenant controls before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.

The paired benchmark report passed the repository harness, API and component regressions,
synthetic desktop/mobile browser checks, document-overflow inspection, console inspection,
and print-media chart inspection on 2026-07-14.
