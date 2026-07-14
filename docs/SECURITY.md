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
- A completed import may store normalized account values, daily return points, and
  methodology, but not pasted Fidelity responses, activity descriptions, or account
  identifiers.
- Full account numbers are neither required nor stored.
- Logs must not include pasted responses, uploaded rows, or statement contents.
- Logs must not include factor-profile rows, per-security factor exposures, classifications,
  target weights, or modeled dollar transitions.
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
- The current factor boundary is a local normalized CSV, not a licensed provider integration.
  User-controlled model lineage cannot label this proxy licensed, official, historical, MSCI,
  or Barra output.
  Any future provider credential must remain backend-only, and raw provider responses must be
  discarded after validation unless a separately reviewed retention and license contract says
  otherwise.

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
