import os
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from portfolio_analyst.analysis.benchmark import (
    align_benchmark_prices,
    unavailable_benchmark,
)
from portfolio_analyst.types import BenchmarkSeries, DailyReturnSeries
from pydantic import BaseModel

from app.market_data.cache import AdjustedCloseCachePolicy, sync_adjusted_close_cache
from app.market_data.quota import ProviderRequestGate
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


def tiingo_provider_from_env(
    request_gate: ProviderRequestGate | None = None,
) -> TiingoBenchmarkProvider | None:
    api_key = os.environ.get("TIINGO_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get("TIINGO_BASE_URL", "https://api.tiingo.com").strip()
    return TiingoBenchmarkProvider(api_key, base_url=base_url, request_gate=request_gate)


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
    metadata = repository.get_market_price_cache_metadata(config.symbol, config.provider)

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

    try:
        result = sync_adjusted_close_cache(
            repository,
            active_provider,
            config.symbol,
            start_date - timedelta(days=PRICE_LOOKBACK_DAYS),
            end_date,
            policy=AdjustedCloseCachePolicy(
                provider=config.provider,
                ttl_hours=config.cache_ttl_hours,
                correction_window_days=PRICE_LOOKBACK_DAYS,
                end_tolerance_days=config.max_asof_gap_days,
            ),
            force=force,
        )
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

    return BenchmarkSyncResult(
        status=result.status,
        symbol=config.symbol,
        provider=config.provider,
        observations=result.observations,
        start_date=result.start_date,
        end_date=result.end_date,
        detail=(
            "The normalized benchmark cache is complete and fresh."
            if result.status == "cached"
            else "Normalized adjusted-close benchmark prices were refreshed."
        ),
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
    prices = repository.get_market_prices(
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
