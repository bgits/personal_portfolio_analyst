# Bundled demo return snapshots

These two narrow snapshots make the repository's illustrative accounts fully usable without a
runtime market-data request.

- `demo_market_returns.csv` contains normalized daily adjusted returns for the seven fixed demo
  securities and eight governed ETF comparison proxies from July 3, 2023 through July 10, 2026.
  The repository stores returns normalized from the local adjusted-close cache, not raw provider
  responses, volumes, fundamentals, account data, or a general-purpose securities dataset. See
  the repository's [`NOTICE.md`](../../../../NOTICE.md) for source attribution.
- `demo_factor_returns.csv` contains the Kenneth R. French Data Library daily five-factor series
  plus momentum used by the offline passive-replica workflow. Its bundled window starts July 3,
  2023 and ends at the source's May 29, 2026 publication cutoff.

Both files are frozen, versioned demonstration inputs. The portfolios constructed from them are
hypothetical historical simulations, not observed investor accounts, forecasts, or representative
results. Refreshing either file is an explicit reviewed repository change; application startup and
dashboard reads never contact a provider.

Neither file is licensed under the repository's AGPL. Repository-owner approval to package a
snapshot is not provider permission to redistribute it. A public or downstream distribution must
first document rights from both sources or omit and replace the files. See the repository's
[`LICENSE-SCOPE.md`](../../../../LICENSE-SCOPE.md) and
[inactive data-redistribution plan](../../../../docs/exec-plans/inactive/third-party-data-redistribution.md).

The export harness requires explicit confirmation that redistribution rights have been documented
for both sources:

```bash
make demo-data-export \
  DEMO_SOURCE_DB=/path/to/reviewed-cache.sqlite3 \
  CONFIRM_THIRD_PARTY_REDISTRIBUTION_RIGHTS=1 \
  OVERWRITE=1
```
