# Quality score

Updated: 2026-07-15

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity CSV parsers plus tested BalanceHistory JSON ingestion | Validate against additional real exports |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates | Add statement PDF fixtures |
| Analytics | B | Tested deterministic proxy risk, risk-first comparisons, and a typed Tiingo adjusted-close benchmark adapter with cached no-lookahead alignment | Add governed factor returns and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Five-view responsive surface whose default route leads with the governed active-versus-passive decision, followed by a separate current snapshot; the detailed tear sheet pairs its primary chart stack with a complete benchmark-to-strategy metric workspace, supports searchable custom views reordered from chips or pointer-following table-row cards, and preserves narrow and print reading order | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first, pasted responses and raw uploads discarded | Required auth and tenant controls before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.

The Dashboard-first decision summary and detailed benchmark workspace passed the repository
harness with 68 Python and 34 frontend tests, including stale-relative-value gating, page-role,
metric-order, catalog-completeness, fuzzy metric discovery, pinned-view restoration, user-defined
row ordering, responsive state continuity, narrow DOM-order, and Growth-navigation regressions.
Deterministic synthetic browser checks at 1440, 1024, 820, and 390 px covered the Dashboard,
chart-and-metric workspace, metric search, pinning, chip and row-handle reordering, drag-source
and insertion feedback, pointer-following row cards, 180 ms displaced-row animation, empty-result
and keyboard behavior, 1024 px section navigation, document overflow, console inspection,
reduced-motion behavior, and print-media selected-table continuity through 2026-07-15. Held-frame
checks confirmed the overlay remained under the pointer and within the viewport, row grips sat
5 px inside the table, and native text selection remained empty at desktop and 390 px. A live
`joint` regression moved Alpha after its source row changed position and released outside the
table; the overlay, placeholder, and insertion state all settled, with Escape verified as a
recovery path and no console errors or warnings. A repeated live-row CPU profile traced drag
jank to whole-report Recharts rerenders. After isolating the metric rail state, script work fell
from 18,531 ms to 192 ms and p95 frame time from 50 ms to 9.2 ms for the identical gesture.
