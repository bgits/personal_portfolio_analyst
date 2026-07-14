# Quality score

Updated: 2026-07-14

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity CSV parsers, tested BalanceHistory JSON ingestion, and strict normalized style-factor CSV parsing | Validate against additional real exports and a governed factor source |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates, and strict normalized factor-profile validation with complete-coverage and freshness gates | Validate additional real exports and a governed production factor source |
| Analytics | B | Tested deterministic proxy risk, risk-first comparisons, typed benchmark alignment, weighted style-factor exposure, and constrained factor guardrail transitions | Add factor covariance, security-specific risk, governed factor returns, and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Six-view responsive surface with a dedicated Factors workspace, Factor guardrails mode, and a browser-validated print-ready paired Performance tear sheet | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first; pasted responses, raw portfolio uploads, and raw factor-profile CSVs are discarded while normalized records persist | Required auth, tenant controls, and licensing review before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.

The paired benchmark report passed the repository harness, API and component regressions,
synthetic desktop/mobile browser checks, document-overflow inspection, console inspection,
and print-media chart inspection on 2026-07-14.

The factor capability has synthetic analytics, API, persistence, and frontend regressions for
weighted exposure, atomic complete-coverage and freshness gates, long-only scope, factor-risk
unavailability, constrained transitions, fixed unsupported holdings, basis completeness, and
empty solver-failure results. These tests do not upgrade the missing production factor source,
factor covariance, specific-risk, or factor-return evidence.
