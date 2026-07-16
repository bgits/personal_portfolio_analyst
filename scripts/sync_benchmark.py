#!/usr/bin/env python3
import json

from app.market_data.benchmarks import (
    BenchmarkConfig,
    sync_benchmark_cache,
    tiingo_provider_from_env,
)
from app.market_data.quota import TiingoQuotaCoordinator
from app.repo import PortfolioRepository


def main() -> None:
    repository = PortfolioRepository()
    repository.ensure_schema()
    try:
        config = BenchmarkConfig.from_env()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    result = sync_benchmark_cache(
        repository,
        config,
        provider=tiingo_provider_from_env(TiingoQuotaCoordinator(repository)),
        force=True,
    )
    print(json.dumps(result.model_dump(mode="json"), sort_keys=True))
    if result.status in {"disabled", "failed"}:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
