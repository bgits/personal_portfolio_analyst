# Security and privacy

V1 is local-first and intended for private beta use.

Fidelity account setup is manual and file-only. The user selects files already on the device;
the application does not access, observe, or automate an authenticated Fidelity session. Any
future automated Fidelity integration requires Fidelity's written authorization or an approved
Fidelity Access integration.

## Data handling

- Brokerage credentials and MFA codes are never collected.
- Uploads are parsed in memory and are not persisted as raw files.
- Only normalized portfolio, market, and model records are stored in SQLite.
- A factor-profile CSV is parsed in memory and discarded. After portfolio-level quality gates
  pass, SQLite may atomically replace its normalized model lineage, security classifications,
  style-exposure vectors, and governed completion-sleeve profiles because they are required
  for later dashboard reads and scenarios. Rejected evidence never replaces a valid model.
- A remote normalized factor provider receives only symbol, display name, brokerage security
  type, requested as-of date, and non-financial protocol metadata. The in-process public-source
  compiler sends Tiingo one normalized symbol and date interval per request; the French factor-
  return archive and Tiingo universe requests contain no portfolio data. No upstream receives
  quantity, weight, value, cost basis, account identity, returns, transactions, filenames,
  private paths, or sleeve allocations. Tiingo and a remote provider can still learn the held
  symbol set, so processing and retention terms require review before hosted release.
- A completed import may store normalized account values, daily return points, and
  methodology, but not uploaded account-value files, activity descriptions, or account
  identifiers. Client filenames are never portfolio lineage; imports retain only a generic
  source label.
- Account-balance, daily-performance, holdings, and analysis-package downloads serialize only
  typed normalized or derived application contracts. They do not contain raw Fidelity inputs,
  account identifiers, activity descriptions, client filenames, private paths, provider bodies,
  credentials, headers, cookies, or session material. ZIP members use a fixed application-owned
  name set, and every text cell neutralizes spreadsheet formula prefixes.
- Analysis packages include normalized benchmark, factor, passive-replica, and modeled scenario
  results already visible in the local dashboard. They are private financial data and remain
  subject to the local-only boundary. Hosted sharing or redistribution requires tenant isolation,
  access control, retention policy, and the existing provider and derived-data licensing review.
- Revision history stores only normalized dashboard output that is already permitted in local
  SQLite. It never stores raw positions files, uploaded account-value CSVs, activity rows,
  filenames, private paths, request headers, or browser secrets.
- Full account numbers are neither required nor stored.
- Logs must not include uploaded rows or statement contents.
- Logs must not include factor-profile rows, per-security factor exposures, classifications,
  target weights, or modeled dollar transitions.
- Factor-compilation logs are limited to compilation IDs, lifecycle states, stage names,
  counts, sanitized issue codes, provider/formula identifiers, and timestamps. The local
  status response may add one normalized symbol to an actionable per-holding issue, but it and
  the logs do not include outbound holding payloads, names, raw response bodies, provider error
  bodies, authorization headers, credentials, values, weights, or cost basis.
- The local cash-flow preview may return a candidate date, signed amount, generic rule, and
  suggested direction to the same browser for explicit review. It never returns source
  descriptions or account identifiers. The preview and raw resolution map are not logged or
  persisted; only a one-way fingerprint of exact normalized candidate fields and the reviewed
  resolution may remain locally for fail-closed reuse.
- Codex and API diagnostics are limited to status, counts, date ranges, methodology, and
  issue codes; they do not include holdings, balances, returns, cash-flow amounts,
  transaction descriptions, filenames, or private paths.
- Customer-like fixtures remain synthetic. The only committed observed financial-data exception is
  the narrow, attributed demo market/factor return snapshot under `services/api/app/data/`.
- Plans, progress logs, notebooks, generated reports, screenshots, and diagnostics must not retain
  live account-derived counts, dates, holdings cases, weights, hashes, filenames, or private paths.
  Apart from the reviewed public demo-return snapshot, financial examples remain synthetic.
- Private brokerage inputs and derived outputs stay outside the repository or under the ignored
  `.private/` directory. Repository CLIs reject other in-repository private-data paths before
  reading or writing them.
- Supplied customer factor workbooks, narratives, and derived customer profiles remain outside
  Git. Customer-like factor fixtures and demo profiles are synthetic and visibly illustrative.
- Each demo uses one fixed public symbol manifest and two narrow versioned return snapshots. The
  market file contains only daily returns normalized from the reviewed Tiingo adjusted-close cache;
  it excludes raw responses, volumes, fundamentals, credentials, private holdings, portfolio
  values, and account identity. The factor file contains the public Kenneth R. French FF5 plus
  momentum returns needed by the passive workflow. Data sourced by
  [Tiingo](https://www.tiingo.com). The repository owner explicitly approved this demo-only derived
  snapshot on 2026-07-19 as a product decision; that decision does not establish upstream
  redistribution rights for the snapshot or a broader dataset. Both bundled files are excluded
  from the code license pending documented permission or replacement. Startup and
  `make historical-demo-sync` reconstruct normalized price indices
  under the isolated `tiingo_demo_snapshot` namespace and make no network request. Dashboard reads
  are cache-only. Missing one required observation makes the selected scenario's price-derived
  analysis unavailable as one unit. The securities and benchmark use observed returns, but the
  constructed portfolio is hypothetical—not an investor account, forecast, or recommendation.
- `TIINGO_API_KEY` is a backend-only secret in the ignored repository-root `.env` file,
  which must remain mode `0600`. It is sent in an authorization header and must never use a
  `VITE_` prefix, enter browser code, appear in URLs, or be logged or returned.
- Provider-readiness APIs and the setup warning expose only sanitized configuration booleans
  and affected capability labels. Automatic onboarding work reads the key only inside backend
  provider adapters; preparation status, quota estimates, dashboard payloads, and browser state
  never contain the key or raw provider errors.
- Raw Tiingo price and universe responses and French ZIP/CSV archives are discarded after
  bounded validation. SQLite may store normalized public
  benchmark/security symbols, price dates, adjusted closes, request status, and timestamps,
  validated factor-price fields, per-provider request-window counts and cooldown timestamps,
  plus validated per-factor estimates and lineage, but never the API key or upstream bodies.
- Durable security-history jobs store only portfolio ID, revision-bound fingerprint, requested
  date range, normalized symbol checkpoints, aggregate cache/fetch/failure counts, sanitized
  issue and retry timestamps, and short worker-lease tokens. They contain no provider bodies,
  portfolio values, account evidence, or credential material.
- Risk explanation and fixed deterministic shocks operate only on the normalized in-process
  holdings projection. Benchmark stress additionally reads normalized cache-resident security and
  benchmark adjusted closes through the typed analytics boundary. The request accepts only one
  bounded numeric decline and performs no provider call, raw-input storage, scenario persistence,
  browser secret handling, credential exposure, or financial-data logging. Responses contain
  normalized symbols, beta evidence metadata, current-weighted impacts, exclusions, and
  limitations; none are logged or persisted.
- The dashboard Risk matrix is a capped projection of the normalized historical or proxy
  model. Its on-demand full-universe endpoint returns only normalized model symbols and
  numeric matrix values; it adds no provider call, raw response, credential, or persistence.
  Per-security Tiingo requests remain backend-only, sequential, quota-bounded, and
  cache-backed; responses and secrets never enter the API projection or logs.
- The Rebalance portfolio map is calculated in process from normalized cached adjusted closes
  and the normalized current holdings projection. Its 41 frontier targets, 160 deterministic
  feasible mixes, and risk-parity preset add no provider request, secret, raw-response storage,
  scenario persistence, or browser-side financial calculation. The local dashboard response
  may contain normalized symbols, compact scenario weight vectors, modeled dollar changes,
  sampled risk/return/Sharpe values, and sanitized evidence metadata; none of those values are
  logged.
- Rebalance's Maximum-Sharpe view editor accepts normalized symbols, annual return assumptions,
  and confidence percentages only in a local request body. The service combines them in process
  with normalized cached covariance inputs and returns posterior estimates, a compact posterior
  frontier, portfolio presets, and target weights to the same browser. Views and results are not
  persisted, logged, sent to a provider, or included in dashboard reads.
- The browser-local workspace profile may retain the last portfolio and route, a chart
  presentation range, selected table columns and metric keys,
  and named portfolio-scoped factor-policy drafts. Drafts contain only user-authored bounds,
  enabled factor keys, normalized approved symbols, and snapshot/model metadata. The profile
  is versioned, schema-validated, catalog-filtered, and capped. It never contains solver
  results, target weights, modeled dollar changes, return views, account values, return
  series, raw evidence, provider responses, credentials, or handoff tokens. It is same-origin
  browser state, is not synchronized, and can be removed by clearing site data.
- Canonical URLs expose only the portfolio identifier, the analysis view, and bounded
  presentation selectors such as a normalized holding symbol, performance range, or Data
  section. Financial values, policies, results, imported evidence, and secrets never enter a
  route or query string.
- Return-view CSV uploads are capped at 1 MB, parsed in memory, validated atomically against the
  active modeled universe, and discarded. Spreadsheet-sensitive exported text is guarded.
  `Work in Codex` is an explicit local exception to the raw-file rule: it writes one worksheet and
  sanitized metadata under an owner-only temporary directory for at most two hours. The handoff
  is assembled under a private staging directory and atomically published only after both files
  are durably written. Startup and periodic cleanup remove expired staging/final directories;
  malformed UUIDs, missing metadata, symlinks, or unreadable metadata fail closed.
  It accepts only `http://127.0.0.1` or `http://localhost` browser origins, stores only a one-way
  completion-token digest, requires the scoped token in a header, fails closed on expiry,
  portfolio mismatch, replay, or invalid symbols, and never writes rows, tokens, or drafts to
  SQLite. The prefilled prompt tells Codex not to invent returns and cannot apply the completed
  draft.
- Passive-replica acquisition sends Tiingo only one governed catalog symbol and requested date
  interval at a time. The French source receives no portfolio input. Portfolio values, daily
  returns, holdings, quantities, weights, cost basis, identity, filenames, and paths remain
  local. SQLite may retain normalized adjusted closes, a one-way daily-series fingerprint,
  selected proxy weights, factor loadings, full-history and holdout diagnostics, comparison
  paths, the daily-rebalanced return convention, and sanitized lifecycle metadata; raw upstream
  responses remain discarded.
- Quota checkpoints contain no holding symbols, portfolio identifiers, account values, returns,
  credentials, authorization headers, or provider response bodies. Replica progress may contain
  only the public governed ETF symbols already disclosed by the versioned catalog.
- The advanced factor boundary is a local normalized CSV, not licensed provider evidence.
  User-controlled model lineage cannot label this proxy licensed, official, historical, MSCI,
  or Barra output. Automated compilation adds a configurable remote provider boundary but does
  not itself establish a production source or license.
- `PORTFOLIO_FACTOR_PROVIDER_URL` and `PORTFOLIO_FACTOR_PROVIDER_TOKEN` are backend-only
  environment values. The provider URL must be HTTPS except for explicit loopback development
  and cannot contain credentials, a fragment, or a query string. Redirects are disabled,
  request time and response size are bounded, authorization uses a header rather than a query
  string, and neither value may use a `VITE_` prefix, enter browser code, or be logged or
  returned.
- Raw factor-provider responses are discarded after typed validation. Only sanitized
  compilation metadata and a validated complete or explicitly partial normalized model may
  persist. A separately reviewed retention and license contract is required before raw-source
  retention.
- Tiingo EOD configuration supports local direct price characteristics but does not establish
  fundamentals entitlement, fund look-through, or general derived-data redistribution rights. The
  narrow demo snapshots are the only committed observed-data exception, but that exception is a
  repository content decision rather than a provider rights grant. Tiingo, French-library, SEC,
  and other provider terms must be resolved for public redistribution or broader deployment.

## Deployment boundary

The local V1 has no user-authentication or tenant-isolation claim. Before any
public multi-user deployment, add authenticated identities, per-tenant access
checks, encrypted managed storage, retention controls, audit logs, rate limits,
backup restoration tests, privacy terms, and an external security review.

The supported local API listener is loopback-only. It rejects requests with untrusted Host
values and rejects browser-originated state-changing requests from untrusted origins before
routing or mutation. Documented loopback browser origins and originless local CLI requests
remain supported. Binding the service to a non-loopback interface is unsupported without a
separately reviewed authenticated deployment boundary.

The single-page application fallback resolves candidate assets under `apps/web/dist` and
returns the application index rather than serving a path that escapes that directory. Every CSV
serializer neutralizes formula-shaped text before it reaches spreadsheet software.

## Product boundary

The application is analytical decision support. It does not execute trades and
does not claim personalized investment advice. Public launch requires legal and
market-data and factor-model licensing review. Factor targets and completion sleeves are
illustrative scenario inputs, not product recommendations or executable orders.
The passive-replica catalog and fitted weights are research comparisons, not suitability
determinations, recommendations, custom-index publication, or executable orders. Hosted or
redistributed use requires separate provider, fund-name, index-name, and derived-data review.
Leveraged passive scenarios accept only a bounded source enum, exposure, and annual margin-rate
assumption. They reuse normalized stored comparison paths in memory, contact no provider, and
persist neither inputs nor outputs in SQLite or browser storage. They are historical what-ifs, not
margin, suitability, alpha, or trade determinations; margin calls, liquidation, and broker rules
remain outside the model. The exposure-drag preview uses only the latest response already held in
browser memory, is gated to its declared formula version, and is discarded rather than stored or
shared when the authoritative request settles.
Illustrative demo replicas are computed locally from bundled observed adjusted returns and public
factor returns, then stored in the ordinary local replica tables. The versioned inputs are
committed; fitted weights remain local derived state. Startup performs this mutation without a
credential or network request, and dashboard reads remain cache-only. Any distribution beyond the
approved narrow demo snapshot still requires provider and derived-data review.
Historical frontier and maximum-Sharpe outputs are ex-post constrained scenarios, not expected-
return forecasts, suitability determinations, personalized recommendations, or executable orders.
Black-Litterman outputs are user-assumption scenarios, not application forecasts, provider
research, suitability determinations, personalized recommendations, or executable orders. Blank
assets have no direct view, and the application never generates or auto-fills expected returns.
