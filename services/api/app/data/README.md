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

The export harness requires an explicit redistribution acknowledgement:

```bash
make demo-data-export \
  DEMO_SOURCE_DB=/path/to/reviewed-cache.sqlite3 \
  ACKNOWLEDGE_TIINGO_REDISTRIBUTION=1 \
  OVERWRITE=1
```
