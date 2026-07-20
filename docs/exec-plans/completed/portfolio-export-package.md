# Portfolio export package

Status: Completed
Started: 2026-07-20
Completed: 2026-07-20

## Outcome

Give an investor portable copies of the normalized and derived evidence that already powers a
portfolio revision. Data & assumptions will provide:

- the existing account-balance history CSV for accepted imported daily account values;
- an expanded holdings CSV containing the complete normalized snapshot and holding-level risk
  projection;
- a unified daily-performance CSV joining account returns, benchmark evidence, tear-sheet paths,
  rolling diagnostics, and the passive-replica path on exact dates; and
- a revision-aware ZIP package containing a manifest plus separate, rectangular CSVs for every
  durable dashboard domain that can be exported without obtaining new evidence.

The package is an audit and analysis handoff, not a raw-data dump, tax report, statement,
recommendation, or trade file. Missing and unavailable evidence stays explicit through status,
gate, detail, and limitation columns or header-only files.

## Non-goals

- Exporting raw Fidelity JSON, positions uploads, activity descriptions, account identifiers,
  filenames, credentials, cookies, headers, or session material
- Exporting provider response bodies, raw market-price caches, API keys, factor archives, or
  licensed datasets
- Reconstructing daily values from monthly history, holdings, prices, or cost basis
- Persisting or exporting ephemeral Black-Litterman views/results, unsaved factor-transition
  drafts, or arbitrary request-scoped scenarios
- Treating scenario weights as recommendations, orders, or suitability determinations
- Adding XLSX/PDF output, cloud sync, sharing, email, or hosted multi-tenant download controls

## Evidence and constraints

- `DashboardData` is the typed, normalized projection for current and archived revisions. It
  already contains holdings, concentration, risk, performance, benchmark, factor, passive-
  replica, tear-sheet, capability, validation, and optimization outputs.
- Current dashboard reads are transactionally snapshot-bound. Archived revisions are stored as
  versioned dashboard envelopes and may not contain private normalized inputs that were
  deliberately excluded from the archive.
- Different export domains have different row grains. A ZIP of focused CSVs preserves usable
  rectangular schemas; one sparse mega-CSV would blur dates, holdings, metrics, and scenarios.
- The daily-performance join must use exact normalized dates and leave optional cells blank. It
  must never look forward, interpolate, or manufacture benchmark or replica observations.
- Text cells must neutralize spreadsheet formula prefixes. Numeric and date cells use stable,
  locale-independent representations.
- Demo exports are allowed only when every package and row retains the existing
  `hypothetical_historical` and illustrative lineage. Account-balance export remains restricted
  to non-demo imported evidence.
- Current-revision factor-profile estimates are available from normalized local model evidence;
  archived revisions retain only the factor analysis already present in `DashboardData`.
- Hosted redistribution of benchmark, factor, passive-replica, or provider-derived values still
  requires the existing market-data, index-name, and derived-data review.

## Milestones

- [x] Inventory durable exportable domains and record the privacy, evidence, revision, and
  licensing boundaries.
- [x] Add small typed CSV/package serializers with deterministic schemas and spreadsheet guards.
- [x] Expand holdings export and add daily-performance and revision-aware package endpoints.
- [x] Add Data & assumptions actions for the current balance, performance, holdings, and package
  exports plus revision-package actions for archived analyses.
- [x] Add boundary, content, revision, unavailable-evidence, demo-lineage, and UI regressions.
- [x] Update product, fidelity, security, reliability, architecture, and user-facing methodology
  documentation.
- [x] Run `make check`, complete this plan, move it to `completed/`, and update references.

## Acceptance criteria

- Holdings CSV exports every normalized holding field plus weight and available holding-level
  risk fields in deterministic order.
- Daily-performance CSV starts with one row per portfolio valuation date and joins only exact-date
  benchmark, tear-sheet, and passive-replica values. Missing optional evidence is blank and the
  portfolio evidence status remains present.
- The ZIP contains `manifest.csv` and focused CSVs for holdings, allocation, daily performance,
  legacy monthly performance, metrics, trailing returns, calendar returns, drawdowns,
  distributions, extremes, risk summary/matrix/exclusions/stress, factors and their lineage,
  passive replica, optimizations/frontier, capabilities, and validation issues.
- Every file has a stable header even when its dataset is unavailable. The manifest records the
  export schema, portfolio/revision lineage, generated time, evidence gates, and included files.
- Current and archived revision package URLs return the exact requested typed dashboard revision.
  Unknown portfolio or revision identifiers return 404 without falling back to current data.
- Individual daily-performance export returns 409 when no reviewed or explicitly hypothetical
  daily series is available. Account-balance export retains its narrower imported-account gate.
- Spreadsheet-sensitive text is guarded in every CSV, dates use ISO format, decimals do not use
  scientific notation, and ZIP member names are fixed application constants.
- No export contains raw uploads, account identifiers, transaction descriptions, credentials,
  private paths, provider bodies, or cached raw market-price tables.
- Data & assumptions remains usable at narrow widths and distinguishes account balances, daily
  performance, holdings, and the complete package in plain investor language.
- `make check` passes.

## Decision log

- 2026-07-20: Use a ZIP of focused CSVs for the complete analysis because the supported data has
  multiple incompatible row grains.
- 2026-07-20: Serialize from typed normalized dashboard/model contracts, never directly from
  SQLite tables or raw inputs.
- 2026-07-20: Support archived revision packages from their stored `DashboardData`; omit current-
  only normalized factor profiles when that source evidence was intentionally not archived.
- 2026-07-20: Keep request-scoped user assumptions outside the durable package. Existing return-
  view worksheet portability remains the dedicated Black-Litterman boundary.
- 2026-07-20: Include provider-derived normalized comparisons only under their existing local
  analytical-use boundary; do not add raw price or source-archive exports.

## Progress log

- 2026-07-20: Reviewed the existing holdings and balance-history exports, daily-return private
  writer, dashboard/revision contracts, normalized factor evidence, passive replica, security and
  reliability rules, and the repository execution-plan lifecycle.
- 2026-07-20: Selected three user-facing current-revision downloads plus a revision-aware package,
  with exact-date joins and header-only unavailable datasets.
- 2026-07-20: Added shared locale-independent CSV serialization, expanded holdings and daily-
  performance exports, and a deterministic in-memory ZIP containing focused portfolio,
  performance, risk, factor, passive-replica, optimization, readiness, and validation tables.
- 2026-07-20: Added current and immutable-revision package endpoints, Data & assumptions download
  actions, exact-revision history actions, and regressions for formula neutralization, unavailable
  daily evidence, hypothetical demo lineage, passive metric columns, and archived snapshots.
- 2026-07-20: Updated the product, import, reliability, security, architecture, and interaction
  contracts and refreshed the checked API transport fingerprint.
- 2026-07-20: `make check` passed with 279 Python tests, 163 frontend tests, production build,
  documentation, architecture, API-contract, Fidelity-access, publication-safety, and real-browser
  smoke validation. The plan is complete and filed under `completed/`.
- 2026-07-20: Final review added an explicit export-generation timestamp and used the existing
  complete modeled-universe risk projection for current packages. Archived packages continue to
  identify and export only their immutable stored matrix projection.
- 2026-07-20: The completeness audit added focused daily-series issue, factor-compilation, and
  passive-replica compilation files so every durable dashboard status domain has a portable table.

## Validation commands

```bash
make check
```

## Remaining external inputs

- Hosted-release legal review for redistribution of benchmark, passive-replica, factor, fund,
  index-name, and provider-derived data
- User feedback on whether ephemeral scenario-result CSVs deserve separate, explicitly
  non-persisted export controls after the durable package is used
