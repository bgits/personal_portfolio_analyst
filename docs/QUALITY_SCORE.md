# Quality score

Updated: 2026-07-17

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters, plus cross-language function-level CRAP hotspot reporting | Add release packaging |
| Ingestion | B | Flexible Fidelity parsers, tested BalanceHistory JSON ingestion, strict reviewed factor CSVs, bounded Tiingo/French adapters, and a privacy-minimized normalized-provider boundary | Validate additional real exports and add governed point-in-time SEC and fund look-through adapters |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates, tier/source/reason lineage, per-factor missing weight, snapshot fingerprints, additive migrations, and atomic prior-model preservation | Add statement PDF fixtures and validate an external normalization universe and direct fund coverage |
| Analytics | B | Up-to-five-year Tiingo adjusted-return histories with a three-year exact-calendar core, typed material near-history exceptions, Ledoit-Wolf covariance, explicit exclusions and proxy fallback, constrained historical efficient frontier, deterministic feasible cloud, ex-post maximum-Sharpe and equal-risk-contribution risk-parity scenarios, request-scoped Black-Litterman absolute views with Idzorek confidence and posterior covariance, complete matrix projections, deterministic shocks, paired benchmarks, direct price characteristics, FF loading fallbacks, partial-score gates, weighted exposures, and constrained complete-model transitions | Add rolling out-of-sample return and shrinkage validation, relative-view support, direct fundamentals, factor covariance, specific risk, and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Six-view responsive surface whose default route leads with the governed active-versus-passive decision; dedicated Risk, Factors, and Rebalance views preserve full-matrix, selectable historical portfolio-map, Maximum-Sharpe return-view editing with historical/posterior overlays, CSV portability, an explicit review-before-apply Codex handoff, linked point-to-allocation, compilation, and guardrail workflows; the detailed tear sheet combines searchable user-ordered benchmark metrics with full-period and held-out passive-replica comparisons while preserving narrow and print reading order | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first; raw uploads and factor-provider responses are discarded, outbound factor requests are data-minimized, normalized records persist, and temporary Codex return-view handoffs are loopback-only, owner-readable, token-scoped, and expiring | Provider processing terms, auth, tenant controls, and licensing review before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.

The Dashboard-first decision summary and benchmark workspace have repository, API, component,
responsive, reduced-motion, print, and keyboard regressions. Synthetic browser checks cover
metric discovery, user ordering, drag completion and cancellation, responsive state
continuity, document overflow, and console diagnostics. Private validation identified and
closed an out-of-table drag-release defect and a report-wide rerender bottleneck without
retaining portfolio identity, metric values, or profiling measurements in this public summary.

The factor capability has synthetic analytics, source-adapter, API, persistence, and frontend
regressions for direct, returns-based, and unavailable evidence; per-factor coverage;
policy/solver gates; lineage; formula minimums; additive migrations; lifecycle polling;
snapshot binding; and prior-model preservation. Privacy-safe source probes validated the
configured public-data adapters. These checks do not establish point-in-time fundamentals,
fund look-through, an external normalization universe, completion sleeves, redistribution
approval, factor covariance, or specific-risk evidence.

The integrated application passes the repository harness, including lint, type,
documentation, architecture, Python, frontend, and production-build validation. Synthetic and
copied-private-database browser checks cover the complete Risk, Factors, Rebalance,
Black-Litterman, passive-replica, CSV, and Codex-handoff workflows at desktop and narrow
widths. Public documentation records only the exercised behavior and gates; exact private
symbols, counts, weights, dates, returns, portfolio names, and performance measurements remain
outside Git.
