# Provider configuration

Provider integrations are optional backend capabilities for imported-account benchmark,
security-price, style-factor, and passive-comparison evidence. Both bundled hypothetical demos
remain complete from their fixed observed-return snapshots when no provider is configured;
provider-backed capabilities for imported accounts stay visibly unavailable.

This document owns local provider setup and secret handling. Analytical eligibility and
freshness rules live in [Reliability and analytical guardrails](RELIABILITY.md); factor evidence
interpretation lives in [Style-factor methodology](factor-methodology.md).

## Secret setup

Create an ignored repository-root environment file from the checked-in template and restrict
it to the local owner:

```bash
cp .env.example .env
chmod 0600 .env
```

Never commit `.env`, paste its contents into diagnostics, place secrets in URLs, or use a
`VITE_` prefix for provider credentials. `make dev` loads the root file into backend processes;
the browser must never receive provider keys or tokens.

## Tiingo market data

Set `TIINGO_API_KEY` to enable the configured daily benchmark, eligible historical security
risk, direct price-based factor characteristics, and governed passive-replica price inputs for
imported accounts. Demo accounts never use this credential at runtime; their narrow attributed
Tiingo-derived return snapshot is versioned with the repository.

The available settings are:

| Variable | Purpose | Template default |
| --- | --- | --- |
| `TIINGO_API_KEY` | Backend-only Tiingo credential | Unset |
| `PORTFOLIO_BENCHMARK_SYMBOL` | Reviewed ETF proxy symbol used for comparison | `SPY` |
| `PORTFOLIO_BENCHMARK_NAME` | Investor-facing proxy label | `S&P 500 ETF proxy` |
| `PORTFOLIO_BENCHMARK_CACHE_TTL_HOURS` | Age at which cached benchmark evidence may be refreshed | `12` |
| `PORTFOLIO_BENCHMARK_MAX_ASOF_DAYS` | Maximum permitted as-of gap during portfolio-date alignment | `4` |
| `PORTFOLIO_TIINGO_HOURLY_REQUEST_LIMIT` | Conservative local hourly request allowance | `50` |
| `PORTFOLIO_TIINGO_DAILY_REQUEST_LIMIT` | Conservative local daily request allowance | `1000` |
| `PORTFOLIO_TIINGO_RESET_GRACE_SECONDS` | Delay after a local quota window resets | `5` |

The local request ledger coordinates benchmark, security-history, factor-price, and passive-
replica work across restarts. Set its hourly and daily limits no higher than the allowance for
the configured provider account. An upstream rate-limit response remains authoritative and
pauses new governed work until its retry window, even when the local counters have capacity.

The default benchmark is an adjusted-price ETF proxy, not the exact return of an index and not
a claim that it is uniquely appropriate for every portfolio. Choose another symbol and label
only after reviewing the intended comparison.

Cache and refresh commands are documented in [Local operations](operations.md).

## Optional normalized factor provider

A configured normalized factor provider takes precedence over the in-process public-source
compiler:

```bash
PORTFOLIO_FACTOR_PROVIDER_URL=https://provider.example/v1/compile
PORTFOLIO_FACTOR_PROVIDER_TOKEN=replace-with-a-backend-token
```

The URL must use HTTPS except for an explicit loopback development service. It cannot contain
credentials, a query string, or a fragment. A token is required outside loopback and is sent in
an authorization header. Redirects are disabled, request duration and response size are
bounded, and raw responses are discarded after typed validation.

### Data shared with a normalized provider

The outbound request may contain only:

- Normalized symbol
- Display name
- Current brokerage security type
- Requested snapshot date
- Non-financial protocol metadata

It never contains portfolio values, weights, quantities, cost basis, account identity,
returns, transactions, filenames, private paths, or completion-sleeve allocations. A provider
can still learn the set of submitted symbols, so its processing and retention terms must be
reviewed before hosted use.

## Deployment and licensing boundary

Local configuration does not establish market-data redistribution rights, point-in-time
fundamentals entitlement, fund look-through coverage, or permission to describe a model as
licensed or official. The repository owner's packaging decision does not grant upstream rights,
including for the narrow attributed demo-return snapshots. Public or downstream distribution
requires documented Tiingo and French-library permission or replacement data; broader fund-name,
index-name, normalized-provider, and derived-data use requires separate review for the intended
deployment. See `exec-plans/inactive/third-party-data-redistribution.md`.

The application has no public multi-user authentication or tenant-isolation claim. See
[Security and privacy](SECURITY.md#deployment-boundary) before changing the loopback-only local
boundary.

## Configuration checklist

- Keep `.env` ignored and owner-readable only.
- Keep all credentials backend-only and out of logs, URLs, browser code, and API responses.
- Match local quota limits to the configured provider account.
- Review the benchmark proxy for the portfolio being analyzed.
- Confirm the factor provider's privacy, retention, licensing, and response contract.
- Run `make check` after changing configuration or provider adapters.
