# Security and privacy

V1 is local-first and intended for private beta use.

## Data handling

- Brokerage credentials and MFA codes are never collected.
- Uploads are parsed in memory and are not persisted as raw files.
- Only normalized portfolio records are stored in SQLite.
- A completed import may store normalized account values, daily return points, and
  methodology, but not pasted Fidelity responses, activity descriptions, or account
  identifiers.
- Full account numbers are neither required nor stored.
- Logs must not include pasted responses, uploaded rows, or statement contents.
- The local cash-flow preview may return a candidate date, signed amount, generic rule, and
  suggested direction to the same browser for explicit review. It never returns source
  descriptions or account identifiers, and neither the preview nor its resolution map is
  logged or persisted.
- Codex and API diagnostics are limited to status, counts, date ranges, methodology, and
  issue codes; they do not include holdings, balances, returns, cash-flow amounts,
  transaction descriptions, filenames, or private paths.
- Synthetic fixtures are the only financial files committed to Git.
- `TIINGO_API_KEY` is a backend-only secret in the ignored repository-root `.env` file,
  which must remain mode `0600`. It is sent in an authorization header and must never use a
  `VITE_` prefix, enter browser code, appear in URLs, or be logged or returned.
- Raw Tiingo responses are discarded after validation. SQLite may store normalized public
  benchmark/security symbols, price dates, adjusted closes, request status, and timestamps,
  but never the API key or upstream response bodies.
- Risk explanation and deterministic shocks operate only on the normalized in-process
  holdings projection. They add no raw-input storage, scenario persistence, provider call,
  browser secret, or financial-data logging surface.
- The dashboard Risk matrix is a capped projection of the normalized historical or proxy
  model. Its on-demand full-universe endpoint returns only normalized model symbols and
  numeric matrix values; it adds no provider call, raw response, credential, or persistence.
  Per-security Tiingo requests remain backend-only, sequential, quota-bounded, and
  cache-backed; responses and secrets never enter the API projection or logs.

## Deployment boundary

The local V1 has no user-authentication or tenant-isolation claim. Before any
public multi-user deployment, add authenticated identities, per-tenant access
checks, encrypted managed storage, retention controls, audit logs, rate limits,
backup restoration tests, privacy terms, and an external security review.

## Product boundary

The application is analytical decision support. It does not execute trades and
does not claim personalized investment advice. Public launch requires legal and
market-data licensing review.
