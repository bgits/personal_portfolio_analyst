# Quality score

Updated: 2026-07-15

| Domain | Grade | Evidence | Next gap |
|---|---|---|---|
| Repository harness | A | Green one-command checks, CI, architecture and docs linters | Add release packaging |
| Ingestion | B | Flexible Fidelity parsers, tested BalanceHistory JSON ingestion, strict reviewed factor CSVs, bounded Tiingo/French adapters, and a privacy-minimized normalized-provider boundary | Validate additional real exports and add governed point-in-time SEC and fund look-through adapters |
| Data quality | B | Typed issues, duplicate and continuity checks, capability gates, tier/source/reason lineage, per-factor missing weight, snapshot fingerprints, additive migrations, and atomic prior-model preservation | Add statement PDF fixtures and validate an external normalization universe and direct fund coverage |
| Analytics | B | Five-year Tiingo adjusted-return histories with exact-calendar gates, Ledoit-Wolf covariance, typed exclusions and proxy fallback, complete matrix projections, deterministic shocks, paired benchmarks, direct price characteristics, FF loading fallbacks, partial-score gates, weighted exposures, and constrained complete-model transitions | Add rolling out-of-sample shrinkage validation, direct fundamentals, factor covariance, specific risk, and a sourced risk-free series |
| Performance | B | Daily reviewed NAV/flow returns, an aligned SPY proxy, atomic paired metrics/calendar/chart projections, and a disclosed 4% risk-free assumption | Replace the assumption with aligned risk-free data and add target-return inputs |
| Dashboard | B | Six-view responsive surface with modeled-capital-versus-modeled-risk interpretation, accessible compact and full-universe risk matrices, explicit shocks, generation-first Factors, durable compilation status, Factor guardrails, and a browser-validated paired Performance report | Complete cross-browser and assistive-technology audit |
| Security | C | Local-first; raw uploads and factor-provider responses are discarded, outbound factor requests are data-minimized, and normalized records persist | Provider processing terms, auth, tenant controls, and licensing review before hosting |
| Reports | C | Print-ready dashboard | Server-side PDF artifact generation |

Grades describe the current repository, not planned work. Update this table when
evidence changes.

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
