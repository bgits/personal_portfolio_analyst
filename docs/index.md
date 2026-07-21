# Documentation index

The repository is the source of truth. Start with the narrowest document that
owns the decision you need.

- `../ARCHITECTURE.md`: system boundaries and dependency direction
- `provider-configuration.md`: backend-only provider credentials, benchmark selection, quota
  settings, normalized factor-provider rules, and data-sharing boundaries
- `factor-methodology.md`: style-factor evidence tiers, regressions, freshness and coverage
  gates, score interpretation, and model-labeling boundaries
- `operations.md`: local startup, cache refresh, guarded import, and validation commands
- `fidelity-import.md`: manual Fidelity file requirements, local review, privacy, and compliance
  boundary
- `performance-report.md`: investor-facing Performance chart tour, decision-metric explanations,
  passive-replica interpretation, and evidence limitations
- `crap-analysis.md`: cross-language complexity-and-coverage hotspot analysis
- `product-specs/v1-dashboard.md`: supported users, inputs, outputs, and gates
- `DESIGN.md`: visual thesis, content plan, and interaction thesis
- `SECURITY.md`: private financial-data rules
- `exec-plans/inactive/pre-publication-security-cleanup.md`: deferred tracked-data sanitization,
  private-output containment, clean public Git history, and local-service hardening plan
- `exec-plans/completed/open-source-code-licensing.md`: AGPL code licensing, repository scope,
  package metadata, application source link, and regression harness
- `exec-plans/inactive/third-party-data-redistribution.md`: deferred provider-permission or
  replacement-data gate for the two bundled return snapshots
- `RELIABILITY.md`: analytical and runtime guardrails
- `QUALITY_SCORE.md`: current quality grade and gaps
- `PLANS.md`: how execution plans are written and maintained
- `CODEX_PROJECT_HISTORY.md`: evidence-based account of the human–Codex workflow, GPT-5.6 model-
  family use, eight-day build chronology, session and repository census, and evidence limits
- `exec-plans/completed/fidelity-import-schema-resilience.md`: capitalization, column-order,
  presentation-drift, ambiguity, and schema-change resilience for Fidelity imports
- `exec-plans/completed/leveraged-passive-comparison.md`: request-scoped ETF-proxy or replica-index
  leverage, volatility matching, financing drag, and historical path comparison
- `exec-plans/completed/passive-leverage-drag-preview.md`: chart-only exposure-drag preview with
  authoritative server reconciliation
- `exec-plans/inactive/v1-mvp.md`: implemented V1 with deferred real-export validation
- `exec-plans/completed/code-quality-remediation.md`: correctness, SOLID/DDD boundaries,
  upgradeability, frontend modularity, and harness enforcement remediation
- `exec-plans/completed/longitudinal-portfolio-updates.md`: stable portfolio updates, preflight
  diffs, immutable analysis revisions, exact cash-flow decision reuse, and change summaries
- `exec-plans/completed/factor-exposure-rebalance.md`: normalized style-factor evidence,
  weighted exposures, and factor-guardrail transition plan
- `exec-plans/completed/black-litterman-rebalance.md`: user-authored absolute return views,
  confidence-aware Black-Litterman posterior estimates, and constrained target allocation
- `exec-plans/completed/black-litterman-frontier-integration.md`: Maximum-Sharpe return-view
  editing, debounced posterior-frontier updates, and historical-versus-adjusted overlays
- `exec-plans/completed/codex-return-view-handoff.md`: CSV export/import and a temporary,
  review-before-apply Codex workflow for large Maximum-Sharpe return-view worksheets
- `exec-plans/inactive/factor-automation.md`: generation-first factor compilation, governed
  provider and privacy boundary, snapshot binding, atomic attachment, and release gates
- `exec-plans/inactive/tiered-factor-evidence.md`: direct, returns-based, provided, and
  unavailable factor evidence; public-source compilation; partial-analysis and rebalance gates
- `exec-plans/completed/scoped-factor-guardrails.md`: user-selected fully covered factors,
  approved current destinations, optional classification caps, and scoped solver behavior
- `exec-plans/completed/passive-factor-replica.md`: cache-first historical factor-loading
  replication, governed index proxies, chronological holdout validation, and comparison UX
- `exec-plans/completed/daily-return-etl.md`: daily account-return ETL implementation plan
- `exec-plans/completed/codex-fidelity-import.md`: historical Codex-led Fidelity collection and
  local dashboard handoff plan, retired for compliance
- `exec-plans/completed/guided-import-onboarding.md`: historical guided-import hierarchy and
  account-setup copy, retired for compliance
- `exec-plans/completed/fidelity-access-compliance-retirement.md`: manual-only Fidelity setup,
  retired authenticated-session workflows, and repository regression enforcement
- `exec-plans/completed/strategy-tear-sheet.md`: reviewed daily-return strategy tear sheet
  implementation plan
- `exec-plans/completed/tiingo-benchmarks.md`: configured Tiingo benchmark cache, alignment,
  and relative-analytics implementation plan
- `exec-plans/completed/historical-demo-market-data.md`: observed-price hypothetical demo,
  fixed scenario manifest, cache-only loading, and unavailable-without-history behavior
- `exec-plans/completed/demo-passive-replica.md`: automatically prepared historical factor-loading
  replica for eligible illustrative portfolios
- `exec-plans/completed/quantstats-comparison-parity.md`: paired benchmark tear-sheet layout,
  comparative chart, and metric-parity implementation plan
- `exec-plans/completed/consumer-investor-reskin.md`: active-versus-passive decision hierarchy,
  readable consumer-investor shell, and Performance reskin plan
- `exec-plans/completed/designer-reference-redesign.md`: reference-led white-shell and
  decision-first Performance refinement
- `exec-plans/completed/dashboard-decision-first-metrics-workspace.md`: Dashboard-first
  active-versus-passive summary and complete Strategy Tear Sheet chart-and-metric workspace
- `exec-plans/completed/performance-metric-view-filters.md`: fuzzy metric discovery, reorderable
  chip and table-row custom views, and clear-all behavior for the complete Strategy Tear Sheet
  catalog
- `exec-plans/completed/performance-report-documentation.md`: reproducible synthetic Performance
  screenshots, versioned media publication, and an investor-facing chart and metric guide
- `exec-plans/completed/route-navigation-and-persistence.md`: canonical portfolio routes, browser
  history, deep-link query state, browser-local presentation preferences, and factor-policy
  drafts
- `exec-plans/completed/investor-first-readme.md`: investor-first repository landing page,
  screenshot placeholders, and provider/methodology/operations documentation split
- `exec-plans/completed/readme-publication-refresh.md`: versioned external README media, README
  hierarchy, Fidelity import-guide split, plain-language pass, and GitHub description refresh
- `exec-plans/completed/codex-project-history-publication.md`: layered README and long-form
  account of the human–Codex workflow, GPT-5.6 model-family use, and evidence boundaries
- `design-docs/core-beliefs.md`: stable engineering principles
- `references/harness-engineering.md`: how the repository applies the source article
- `references/fidelity-account-methodology.md`: provenance of the initial research
- `references/fidelity-daily-return-etl.md`: feasibility evidence and proposed ETL for
  reconstructed daily Fidelity returns
