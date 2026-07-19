from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from portfolio_analyst.types import BenchmarkPricePoint

from app.market_data.tiingo import BenchmarkPriceProvider
from app.repo import MarketPriceCacheMetadata, PortfolioRepository


@dataclass(frozen=True)
class AdjustedCloseCachePolicy:
    provider: str = "tiingo"
    ttl_hours: int = 12
    correction_window_days: int = 10
    end_tolerance_days: int = 0

    def __post_init__(self) -> None:
        if not 1 <= self.ttl_hours <= 168:
            raise ValueError("Adjusted-close cache TTL must be between 1 and 168 hours")
        if not 0 <= self.correction_window_days <= 31:
            raise ValueError("Adjusted-close correction window must be between 0 and 31 days")
        if not 0 <= self.end_tolerance_days <= 10:
            raise ValueError("Adjusted-close end tolerance must be between 0 and 10 days")


@dataclass(frozen=True)
class AdjustedCloseCacheResult:
    status: Literal["cached", "refreshed"]
    symbol: str
    observations: int
    start_date: date
    end_date: date
    fetched_start_date: date | None = None
    fetched_end_date: date | None = None


@dataclass(frozen=True)
class AdjustedCloseCacheState:
    covers: bool
    fresh: bool
    metadata: MarketPriceCacheMetadata | None


def adjusted_close_cache_state(
    repository: PortfolioRepository,
    symbol: str,
    *,
    start_date: date,
    end_date: date,
    policy: AdjustedCloseCachePolicy,
    now: datetime | None = None,
) -> AdjustedCloseCacheState:
    metadata = repository.get_market_price_cache_metadata(symbol, policy.provider)
    covers = bool(
        metadata
        and metadata["start_date"] <= start_date
        and metadata["end_date"] >= end_date - timedelta(days=policy.end_tolerance_days)
    )
    fresh = bool(
        metadata
        and (now or datetime.now(UTC)) - metadata["fetched_at"] <= timedelta(hours=policy.ttl_hours)
    )
    return AdjustedCloseCacheState(covers=covers, fresh=fresh, metadata=metadata)


def sync_adjusted_close_cache(
    repository: PortfolioRepository,
    provider: BenchmarkPriceProvider,
    symbol: str,
    start_date: date,
    end_date: date,
    *,
    provider_symbol: str | None = None,
    policy: AdjustedCloseCachePolicy | None = None,
    force: bool = False,
) -> AdjustedCloseCacheResult:
    if end_date < start_date:
        raise ValueError("Adjusted-close cache end date must not precede the start date")
    policy = policy or AdjustedCloseCachePolicy(provider=provider.provider_name)
    state = adjusted_close_cache_state(
        repository,
        symbol,
        start_date=start_date,
        end_date=end_date,
        policy=policy,
    )
    metadata = state.metadata
    if not force and state.covers and state.fresh and metadata:
        return AdjustedCloseCacheResult(
            status="cached",
            symbol=symbol,
            observations=metadata["observations"],
            start_date=metadata["start_date"],
            end_date=metadata["end_date"],
        )

    fetch_start = start_date
    if state.covers and not force and policy.correction_window_days:
        fetch_start = max(start_date, end_date - timedelta(days=policy.correction_window_days))
    points = provider.fetch_adjusted_closes(provider_symbol or symbol, fetch_start, end_date)
    repository.upsert_market_prices(symbol, policy.provider, points)
    refreshed = repository.get_market_price_cache_metadata(symbol, policy.provider)
    if refreshed is None:
        raise RuntimeError("Adjusted-close prices were fetched but not cached")
    return AdjustedCloseCacheResult(
        status="refreshed",
        symbol=symbol,
        observations=refreshed["observations"],
        start_date=refreshed["start_date"],
        end_date=refreshed["end_date"],
        fetched_start_date=fetch_start,
        fetched_end_date=end_date,
    )


def load_adjusted_close_cache(
    repository: PortfolioRepository,
    symbol: str,
    provider: str,
    start_date: date,
    end_date: date,
) -> list[BenchmarkPricePoint]:
    return repository.get_market_prices(symbol, provider, start_date, end_date)
