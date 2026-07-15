# Documentation index

The repository is the source of truth. Start with the narrowest document that
owns the decision you need.

- `../ARCHITECTURE.md`: system boundaries and dependency direction
- `product-specs/v1-dashboard.md`: supported users, inputs, outputs, and gates
- `DESIGN.md`: visual thesis, content plan, and interaction thesis
- `SECURITY.md`: private financial-data rules
- `RELIABILITY.md`: analytical and runtime guardrails
- `QUALITY_SCORE.md`: current quality grade and gaps
- `PLANS.md`: how execution plans are written and maintained
- `exec-plans/active/v1-mvp.md`: current implementation plan
- `exec-plans/active/factor-exposure-rebalance.md`: normalized style-factor evidence,
  weighted exposures, and factor-guardrail transition plan
- `exec-plans/active/factor-automation.md`: generation-first factor compilation, governed
  provider and privacy boundary, snapshot binding, atomic attachment, and release gates
- `exec-plans/active/tiered-factor-evidence.md`: direct, returns-based, provided, and
  unavailable factor evidence; public-source compilation; partial-analysis and rebalance gates
- `exec-plans/active/scoped-factor-guardrails.md`: user-selected fully covered factors,
  approved current destinations, optional classification caps, and scoped solver behavior
- `exec-plans/active/passive-factor-replica.md`: cache-first historical factor-loading
  replication, governed index proxies, chronological holdout validation, and comparison UX
- `exec-plans/active/daily-return-etl.md`: daily account-return ETL implementation plan
- `exec-plans/active/codex-fidelity-import.md`: Codex-led Fidelity collection and local
  dashboard handoff plan
- `exec-plans/active/strategy-tear-sheet.md`: reviewed daily-return strategy tear sheet
  implementation plan
- `exec-plans/active/tiingo-benchmarks.md`: configured Tiingo benchmark cache, alignment,
  and relative-analytics implementation plan
- `exec-plans/active/quantstats-comparison-parity.md`: paired benchmark tear-sheet layout,
  comparative chart, and metric-parity implementation plan
- `design-docs/core-beliefs.md`: stable engineering principles
- `references/harness-engineering.md`: how the repository applies the source article
- `references/joint-wros-methodology.md`: provenance of the initial research
- `references/fidelity-daily-return-etl.md`: feasibility evidence and proposed ETL for
  reconstructed daily Fidelity returns
