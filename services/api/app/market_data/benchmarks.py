import os
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from portfolio_analyst.analysis.benchmark import (
    align_benchmark_prices,
    unavailable_benchmark,
)
from portfolio_analyst.types import BenchmarkSeries, DailyReturnSeries
from pydantic import BaseModel

from app.market_data.tiingo import (
    BenchmarkPriceProvider,
    BenchmarkProviderError,
    TiingoBenchmarkProvider,
)
from app.repo import PortfolioRepository

PRICE_LOOKBACK_DAYS = 10


@dataclass(frozen=True)
class BenchmarkConfig:
    symbol: str
    name: str
    provider: str = "tiingo"
    cache_ttl_hours: int = 12
    max_asof_gap_days: int = 4

    @classmethod
    def from_env(cls) -> "BenchmarkConfig":
        symbol = os.environ.get("PORTFOLIO_BENCHMARK_SYMBOL", "SPY").strip().upper()
        if not re.fullmatch(r"[A-Z0-9.^_-]{1,24}", symbol):
            raise ValueError("PORTFOLIO_BENCHMARK_SYMBOL is invalid")
        name = os.environ.get(
            "PORTFOLIO_BENCHMARK_NAME",
            "S&P 500 ETF proxy" if symbol == "SPY" else f"{symbol} benchmark",
        ).strip()
        if not name or len(name) > 100:
            raise ValueError("PORTFOLIO_BENCHMARK_NAME is invalid")
        cache_ttl_hours = _integer_env("PORTFOLIO_BENCHMARK_CACHE_TTL_HOURS", 12, 1, 168)
        max_asof_gap_days = _integer_env("PORTFOLIO_BENCHMARK_MAX_ASOF_DAYS", 4, 0, 10)
        return cls(
            symbol=symbol,
            name=name,
            cache_ttl_hours=cache_ttl_hours,
            max_asof_gap_days=max_asof_gap_days,
        )


class BenchmarkSyncResult(BaseModel):
    status: Literal["refreshed", "cached", "disabled", "no_portfolios", "failed"]
    symbol: str
    provider: str
    observations: int = 0
    start_date: date | None = None
    end_date: date | None = None
    detail: str
    issue_code: str | None = None


def _integer_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def tiingo_provider_from_env() -> TiingoBenchmarkProvider | None:
    api_key = os.environ.get("TIINGO_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get("TIINGO_BASE_URL", "https://api.tiingo.com").strip()
    return TiingoBenchmarkProvider(api_key, base_url=base_url)


def sync_benchmark_cache(
    repository: PortfolioRepository,
    config: BenchmarkConfig,
    *,
    provider: BenchmarkPriceProvider | None = None,
    force: bool = False,
) -> BenchmarkSyncResult:
    required_range = repository.get_daily_return_date_range()
    if required_range is None:
        return BenchmarkSyncResult(
            status="no_portfolios",
            symbol=config.symbol,
            provider=config.provider,
            detail="No reviewed daily portfolio series requires benchmark coverage.",
        )
    start_date, end_date = required_range
    metadata = repository.get_benchmark_cache_metadata(config.symbol, config.provider)
    cache_covers = bool(
        metadata
        and metadata["start_date"] <= start_date
        and metadata["end_date"] >= end_date - timedelta(days=config.max_asof_gap_days)
    )
    cache_fresh = bool(
        metadata
        and datetime.now(UTC) - metadata["fetched_at"] <= timedelta(hours=config.cache_ttl_hours)
    )
    if not force and cache_covers and cache_fresh:
        return BenchmarkSyncResult(
            status="cached",
            symbol=config.symbol,
            provider=config.provider,
            observations=metadata["observations"],
            start_date=metadata["start_date"],
            end_date=metadata["end_date"],
            detail="The normalized benchmark cache is complete and fresh.",
        )

    active_provider = provider or tiingo_provider_from_env()
    if active_provider is None:
        return BenchmarkSyncResult(
            status="disabled",
            symbol=config.symbol,
            provider=config.provider,
            observations=metadata["observations"] if metadata else 0,
            start_date=metadata["start_date"] if metadata else None,
            end_date=metadata["end_date"] if metadata else None,
            detail="TIINGO_API_KEY is not available to the backend process.",
            issue_code="provider_not_configured",
        )

    fetch_start = start_date - timedelta(days=PRICE_LOOKBACK_DAYS)
    try:
        points = active_provider.fetch_adjusted_closes(
            config.symbol,
            fetch_start,
            end_date,
        )
        repository.upsert_benchmark_prices(config.symbol, config.provider, points)
    except BenchmarkProviderError as exc:
        return BenchmarkSyncResult(
            status="failed",
            symbol=config.symbol,
            provider=config.provider,
            observations=metadata["observations"] if metadata else 0,
            start_date=metadata["start_date"] if metadata else None,
            end_date=metadata["end_date"] if metadata else None,
            detail=exc.detail,
            issue_code=exc.code,
        )

    refreshed = repository.get_benchmark_cache_metadata(config.symbol, config.provider)
    if refreshed is None:
        return BenchmarkSyncResult(
            status="failed",
            symbol=config.symbol,
            provider=config.provider,
            detail="Benchmark prices were fetched but not cached.",
            issue_code="benchmark_cache_failed",
        )
    return BenchmarkSyncResult(
        status="refreshed",
        symbol=config.symbol,
        provider=config.provider,
        observations=refreshed["observations"],
        start_date=refreshed["start_date"],
        end_date=refreshed["end_date"],
        detail="Normalized adjusted-close benchmark prices were refreshed.",
    )


def load_cached_benchmark(
    repository: PortfolioRepository,
    config: BenchmarkConfig,
    portfolio: DailyReturnSeries,
) -> BenchmarkSeries:
    if not portfolio.start_date or not portfolio.end_date:
        return unavailable_benchmark(
            config.symbol,
            config.name,
            config.provider,
            "A complete portfolio date range is required for benchmark alignment.",
        )
    prices = repository.get_benchmark_prices(
        config.symbol,
        config.provider,
        portfolio.start_date - timedelta(days=PRICE_LOOKBACK_DAYS),
        portfolio.end_date,
    )
    if not prices:
        return unavailable_benchmark(
            config.symbol,
            config.name,
            config.provider,
            "No cached Tiingo benchmark prices cover this portfolio return series.",
        )
    return align_benchmark_prices(
        portfolio,
        prices,
        symbol=config.symbol,
        name=config.name,
        provider=config.provider,
        max_asof_gap_days=config.max_asof_gap_days,
    )
