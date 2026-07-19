#!/usr/bin/env python3
import json

from app.historical_demo import sync_historical_demo_cache
from app.repo import PortfolioRepository


def main() -> None:
    repository = PortfolioRepository()
    repository.ensure_schema()
    result = sync_historical_demo_cache(repository)
    print(json.dumps(result.model_dump(mode="json"), sort_keys=True))
    if result.status == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
