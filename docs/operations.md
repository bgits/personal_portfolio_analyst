# Local operations

This document collects operator commands that are intentionally kept off the product-focused
README. Run commands from the repository root and keep private financial inputs outside the
repository or under the ignored `.private/` directory.

## Start the application

```bash
make setup
make dev
```

The local web application opens at `http://127.0.0.1:5173`; the API listens on loopback. The
application does not support binding the local service to a public interface without a
separately reviewed authentication and deployment boundary.

## Refresh provider caches

Refresh the configured benchmark cache without restarting the app:

```bash
make benchmark-sync
```

Fill or refresh the fixed public-symbol cache used by the optional historical demo:

```bash
make historical-demo-sync
```

This command does not select symbols from an imported portfolio. The complete cache upgrades the
demo to a visibly hypothetical historical simulation. With an incomplete or absent cache, the
demo keeps performance and price-derived analysis unavailable rather than generating a substitute
return path.

After the historical demo is available, startup also ensures its passive factor-loading replica.
Complete cached proxy ranges are reused; missing proxy rows use the configured market-data source.
The completed result is stored locally and appears on Passive comparison and Performance without a
dashboard-time provider request.

Refresh eligible historical security-price evidence for one portfolio:

```bash
make security-history-sync PORTFOLIO_ID=replace-with-local-portfolio-id
```

The security-history command is sequential, cache-first, and resumes missing or failed
entries. Re-fetch already successful entries only when deliberately diagnosing stale evidence:

```bash
make security-history-sync PORTFOLIO_ID=replace-with-local-portfolio-id FORCE=1
```

These workflows share the persisted provider request ledger. An exhausted local allowance or
upstream rate limit can pause new requests until the next permitted window. Dashboard reads
continue to use normalized cache state and do not contact the provider.

See [Provider configuration](provider-configuration.md) for credentials, benchmark selection,
and quota settings.

## Import Fidelity evidence

Use the dashboard's **Set up account** action to paste a BalanceHistory response JSON already in
your possession and select positions plus activity or reviewed cash-flow CSVs already on the
device. This manual import is the only supported Fidelity setup path. The local API parses the
inputs in memory, requires explicit cash-flow review, and discards the raw JSON and original
uploads. Do not place private financial files in Git-tracked paths.

The repository does not support tooling that accesses an authenticated Fidelity session. Any
future automated Fidelity integration requires Fidelity's written authorization or an approved
Fidelity Access integration.

## Validate a change

```bash
make check
```

The complete harness runs Python and frontend tests, linting, formatting checks, type checks,
documentation checks, architecture checks, publication-safety checks, and the production web
build. Narrower commands are available when iterating:

```bash
make test
make lint
make build
make publication-check
make fidelity-access-check
```

## Find change hotspots

Generate a fresh function-level complexity and coverage report for backend Python and frontend
TypeScript/JavaScript:

```bash
make crap
```

The command reports hotspots without failing on score thresholds. See
[CRAP hotspot analysis](crap-analysis.md) for filters, scoring semantics, and limitations.

## Local state

The default normalized application database is `data/app.sqlite3`. Raw uploads and provider
responses are not stored there. Do not commit local database files or private derived outputs.
See [Architecture](../ARCHITECTURE.md#storage) and [Security and privacy](SECURITY.md) for the
full persistence boundary.
