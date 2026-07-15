#!/usr/bin/env python3
import argparse
import json

from app.market_data.security_history import (
    SecurityHistoryConfig,
    sync_security_history_cache,
)
from app.repo import PortfolioRepository


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Refresh cached Tiingo adjusted-close history for one local portfolio."
    )
    parser.add_argument("portfolio_id")
    args = parser.parse_args()

    repository = PortfolioRepository()
    repository.ensure_schema()
    portfolio = repository.get_portfolio(args.portfolio_id)
    if portfolio is None:
        raise SystemExit("Portfolio not found")
    try:
        config = SecurityHistoryConfig.from_env()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    result = sync_security_history_cache(
        repository,
        config,
        repository.get_holdings(portfolio.id),
        portfolio.snapshot_date,
        force=True,
    )
    print(json.dumps(result.model_dump(mode="json"), sort_keys=True))
    if result.status in {"disabled", "failed"}:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
