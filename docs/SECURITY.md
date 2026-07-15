# Security and privacy

V1 is local-first and intended for private beta use.

## Data handling

- Brokerage credentials and MFA codes are never collected.
- Uploads are parsed in memory and are not persisted as raw files.
- Only normalized portfolio, market, and model records are stored in SQLite.
- A factor-profile CSV is parsed in memory and discarded. After portfolio-level quality gates
  pass, SQLite may atomically replace its normalized model lineage, security classifications,
  style-exposure vectors, and governed completion-sleeve profiles because they are required
  for later dashboard reads and scenarios. Rejected evidence never replaces a valid model.
- A factor compilation sends only normalized symbol, display name, current brokerage security
  type, and requested as-of date to the configured provider, plus non-financial protocol
  metadata. It never sends quantity, weight, value, cost basis, account identity, returns,
  transactions, filenames, private paths, or completion-sleeve allocation amounts. The
  minimized request still discloses the set of held securities and therefore requires a
  reviewed provider data-processing and retention boundary before release.
- A completed import may store normalized account values, daily return points, and
  methodology, but not pasted Fidelity responses, activity descriptions, or account
  identifiers.
- Full account numbers are neither required nor stored.
- Logs must not include pasted responses, uploaded rows, or statement contents.
- Logs must not include factor-profile rows, per-security factor exposures, classifications,
  target weights, or modeled dollar transitions.
- Factor-compilation logs are limited to compilation IDs, lifecycle states, stage names,
  counts, sanitized issue codes, provider/formula identifiers, and timestamps. The local
  status response may add one normalized symbol to an actionable per-holding issue, but it and
  the logs do not include outbound holding payloads, names, raw response bodies, provider error
  bodies, authorization headers, credentials, values, weights, or cost basis.
- The local cash-flow preview may return a candidate date, signed amount, generic rule, and
  suggested direction to the same browser for explicit review. It never returns source
  descriptions or account identifiers, and neither the preview nor its resolution map is
  logged or persisted.
- Codex and API diagnostics are limited to status, counts, date ranges, methodology, and
  issue codes; they do not include holdings, balances, returns, cash-flow amounts,
  transaction descriptions, filenames, or private paths.
- Synthetic fixtures are the only financial files committed to Git.
- Supplied customer factor workbooks, narratives, and derived customer profiles remain outside
  Git. Factor fixtures and demo profiles are synthetic and visibly illustrative.
- `TIINGO_API_KEY` is a backend-only secret in the ignored repository-root `.env` file,
  which must remain mode `0600`. It is sent in an authorization header and must never use a
  `VITE_` prefix, enter browser code, appear in URLs, or be logged or returned.
- Raw Tiingo responses are discarded after validation. SQLite may store normalized public
  benchmark dates and adjusted closes, but never the API key or upstream response bodies.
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
  compilation metadata and a completely validated normalized model may persist. A separately
  reviewed retention and license contract is required before any raw-provider retention.
- Tiingo EOD configuration does not establish fundamentals entitlement or derived-data
  redistribution rights. Provider and market-data terms must be reviewed for the intended
  deployment before public release.

## Deployment boundary

The local V1 has no user-authentication or tenant-isolation claim. Before any
public multi-user deployment, add authenticated identities, per-tenant access
checks, encrypted managed storage, retention controls, audit logs, rate limits,
backup restoration tests, privacy terms, and an external security review.

## Product boundary

The application is analytical decision support. It does not execute trades and
does not claim personalized investment advice. Public launch requires legal and
market-data and factor-model licensing review. Factor targets and completion sleeves are
illustrative scenario inputs, not product recommendations or executable orders.
