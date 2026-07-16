# Quality score

Updated: 2026-07-16

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity parsers, tested BalanceHistory JSON ingestion, strict reviewed factor CSVs, bounded Tiingo/French adapters, and a privacy-minimized normalized-provider boundary | Validate additional real exports and add governed point-in-time SEC and fund look-through adapters |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates, tier/source/reason lineage, per-factor missing weight, snapshot fingerprints, additive migrations, and atomic prior-model preservation | Add statement PDF fixtures and validate an external normalization universe and direct fund coverage |
| Analytics | B | Up-to-five-year Tiingo adjusted-return histories with a three-year exact-calendar core, typed material near-history exceptions, Ledoit-Wolf covariance, explicit exclusions and proxy fallback, constrained historical efficient frontier, deterministic feasible cloud, ex-post maximum-Sharpe and equal-risk-contribution risk-parity scenarios, request-scoped Black-Litterman absolute views with Idzorek confidence and posterior covariance, complete matrix projections, deterministic shocks, paired benchmarks, direct price characteristics, FF loading fallbacks, partial-score gates, weighted exposures, and constrained complete-model transitions | Add rolling out-of-sample return and shrinkage validation, relative-view support, direct fundamentals, factor covariance, specific risk, and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Six-view responsive surface whose default route leads with the governed active-versus-passive decision; dedicated Risk, Factors, and Rebalance views preserve full-matrix, selectable historical portfolio-map, Maximum-Sharpe return-view editing with historical/posterior overlays, CSV portability, an explicit review-before-apply Codex handoff, linked point-to-allocation, compilation, and guardrail workflows; the detailed tear sheet combines searchable user-ordered benchmark metrics with full-period and held-out passive-replica comparisons while preserving narrow and print reading order | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first; raw uploads and factor-provider responses are discarded, outbound factor requests are data-minimized, normalized records persist, and temporary Codex return-view handoffs are loopback-only, owner-readable, token-scoped, and expiring | Provider processing terms, auth, tenant controls, and licensing review before hosting |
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

The paired benchmark report passed the repository harness, API and component regressions,
synthetic desktop/mobile browser checks, document-overflow inspection, console inspection,
and print-media chart inspection on 2026-07-14.

The factor capability has synthetic analytics, source-adapter, API, persistence, and frontend
regressions for direct/returns/unavailable evidence, exact per-factor weight, covered-only
scores, policy/solver gates, source lineage, Tiingo formula minimums, FF identical-interval
regressions, additive migrations, lifecycle polling, snapshot binding, and prior-model
preservation. Live local probes also validated the current French archives, Tiingo universe,
and configured Tiingo price path. These checks do not establish point-in-time SEC fundamentals,
fund look-through, an external normalization universe, completion sleeves, redistribution
approval, factor covariance, or specific-risk evidence.

The integrated six-view application passed `make check` on 2026-07-16 with 198 Python tests,
93 frontend tests, lint, type, documentation, architecture, and production-build validation.
The integration preserves the consumer shell and metric interaction model while retaining the
new Risk, Factors, guardrail, historical-security, and passive-replica contracts from `main`.
The Rebalance frontier was additionally exercised against a synthetic 319-return model with 40
stable frontier points. Live checks covered scenario selection, linked metrics and allocations,
Arrow-key inspection, 390/1280/1440 px responsive states, mobile overflow, and a clean console.
The interactive portfolio-map revision was then exercised against a copied main database with
provider access disabled: 74 modeled symbols retained 822 exact shared returns from March 30,
2023 through July 14, 2026 at 73.1% portfolio coverage, with three younger holdings explicitly
excluded. The response contained 41 selectable frontier targets, 160 deterministic feasible
mixes, and current, minimum-variance, maximum-Sharpe, and risk-parity presets. Live checks
selected cloud and curve points, drove linked allocation changes, used the keyboard range control,
and selected risk parity. The chart measured 994 by 470 px at 1440 px and 339 by 380 px at 390 px;
both had zero document overflow, the mobile preset rail remained horizontally operable, and the
console contained no warnings or errors.
The material near-history policy was then validated against the same copied main database.
SEZL passed as a 25.9%-weight exception with 728 raw prices and 726 exact shared dates, retaining
88.2% of the 823-date standard core. The resulting model covered 99.1% of portfolio value across
75 symbols and 725 returns from August 18, 2023 through July 14, 2026. JSCIF and FLOC remained
excluded because their 0.6% and 0.3% weights, 466 and 373 raw prices, and 464 and 371 shared dates
failed the materiality, near-history, and core-retention gates.
The Maximum-Sharpe return-view integration was browser-validated against the local `joint`
portfolio with 75 modeled assets and 725 shared returns. One explicit annual view produced a
complete 15-point posterior frontier, 100 deterministic feasible mixes, all four named portfolio
presets, 75 posterior allocation rows, and a 200 local API response. The chart retained the
41-point historical frontier behind a default-off comparison checkbox so its wider scale does
not flatten the active posterior curve; active views survived a switch to risk parity, and the
Maximum-Sharpe inspector provided a direct route back for editing. A direct
three-view local API probe completed in about 1.9 seconds before the interactive point-count
reduction; the reduced live curve keeps the same governed solves with less latency. At 390 px the
document scroll width stayed below the viewport width, the editor remained internally bounded,
and the browser console reported no warnings or errors. A later live comparison-toggle check
showed the default posterior axis focused at roughly 3.3%-10.3%; enabling historical comparison
expanded it to roughly -17%-189.4%, and disabling comparison restored the focused scale.
The CSV and Codex follow-on was then exercised against the same 75-asset local model. A two-row
CSV imported one SEZL view at 24% expected annual return and custom 75% confidence, triggered the
existing posterior update, and preserved blank rows as no-view assets. Work in Codex created an
owner-only two-hour temporary worksheet and editable deep-link prompt, retained a visible fallback
link, accepted one token-scoped completion, surfaced `Codex draft ready`, and did not apply it until
the explicit investor action. At 390 px the utility rail stacked without document overflow
(`375 px` scroll width inside a `390 px` viewport), and the browser console had zero warnings or
errors.
