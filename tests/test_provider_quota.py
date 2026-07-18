from datetime import UTC, date, datetime, timedelta

import pytest
from app.factor_data.public_sources import CachedFactorPriceSource
from app.market_data.quota import (
    ProviderQuotaDeferred,
    TiingoQuotaCoordinator,
    TiingoQuotaPolicy,
    estimate_provider_ready_at,
)
from app.repo import PortfolioRepository
from portfolio_analyst.analysis.factor_public_sources import MarketObservation


class _Clock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def __call__(self) -> datetime:
        return self.value


def test_quota_windows_survive_restart_and_reset_on_eastern_boundaries(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "quota.sqlite3")
    repository.ensure_schema()
    clock = _Clock(datetime(2026, 7, 15, 23, 30, tzinfo=UTC))
    policy = TiingoQuotaPolicy(hourly_requests=2, daily_requests=3, reset_grace_seconds=0)

    first = TiingoQuotaCoordinator(repository, policy=policy, clock=clock)
    first.acquire("benchmark")
    first.acquire("security_history")

    restarted = TiingoQuotaCoordinator(repository, policy=policy, clock=clock)
    with pytest.raises(ProviderQuotaDeferred) as hourly:
        restarted.acquire("passive_replica")
    assert hourly.value.retry_at == datetime(2026, 7, 16, 0, 0, tzinfo=UTC)

    clock.value = datetime(2026, 7, 16, 0, 1, tzinfo=UTC)
    restarted.acquire("passive_replica")
    with pytest.raises(ProviderQuotaDeferred) as daily:
        restarted.acquire("factor_price")
    assert daily.value.retry_at == datetime(2026, 7, 16, 4, 0, tzinfo=UTC)


def test_provider_retry_after_cooldown_is_shared_by_new_coordinators(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "cooldown.sqlite3")
    repository.ensure_schema()
    clock = _Clock(datetime(2026, 7, 15, 23, 30, tzinfo=UTC))
    policy = TiingoQuotaPolicy(hourly_requests=50, daily_requests=1_000, reset_grace_seconds=0)
    coordinator = TiingoQuotaCoordinator(repository, policy=policy, clock=clock)

    retry_at = coordinator.defer({"Retry-After": "120"})

    assert retry_at == clock.value + timedelta(seconds=120)
    restarted = TiingoQuotaCoordinator(repository, policy=policy, clock=clock)
    with pytest.raises(ProviderQuotaDeferred) as deferred:
        restarted.acquire("passive_replica")
    assert deferred.value.retry_at == retry_at


def test_capacity_snapshot_estimates_across_hourly_windows_without_reserving(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "estimate.sqlite3")
    repository.ensure_schema()
    clock = _Clock(datetime(2026, 7, 15, 23, 30, tzinfo=UTC))
    policy = TiingoQuotaPolicy(hourly_requests=2, daily_requests=20, reset_grace_seconds=0)
    coordinator = TiingoQuotaCoordinator(repository, policy=policy, clock=clock)
    coordinator.acquire("benchmark")
    coordinator.acquire("passive_replica")

    snapshot = coordinator.capacity_snapshot()
    estimate = estimate_provider_ready_at(3, snapshot)

    assert snapshot.hourly_remaining == 0
    assert snapshot.daily_remaining == 18
    assert estimate == datetime(2026, 7, 16, 1, 1, 30, tzinfo=UTC)
    persisted = repository.get_provider_quota_window("tiingo")
    assert persisted is not None
    assert persisted["hourly_requests"] == 2


class _FactorPriceSource:
    def __init__(self) -> None:
        self.calls = 0

    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketObservation]:
        self.calls += 1
        return [
            MarketObservation(
                observation_date=observation_date,
                close=100 + index,
                adjusted_close=100 + index,
                volume=1_000 + index,
            )
            for index, observation_date in enumerate((start_date, end_date))
        ]


def test_factor_price_cache_reuses_validated_rows_and_seeds_adjusted_closes(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "factor-cache.sqlite3")
    repository.ensure_schema()
    upstream = _FactorPriceSource()
    source = CachedFactorPriceSource(
        repository,
        upstream,
        end_tolerance_days=0,
    )
    start = date(2026, 1, 2)
    end = date(2026, 1, 5)

    first = source.fetch_daily_prices("SPY", start, end)
    second = source.fetch_daily_prices("SPY", start, end)

    assert first == second
    assert upstream.calls == 1
    assert repository.get_factor_market_price_cache_metadata("SPY", "tiingo") is not None
    adjusted = repository.get_market_prices("SPY", "tiingo", start, end)
    assert [point.adjusted_close for point in adjusted] == [100, 101]


def test_factor_run_checkpoint_pins_a_covering_range_after_normal_ttl(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "factor-checkpoint.sqlite3")
    repository.ensure_schema()
    upstream = _FactorPriceSource()
    clock = _Clock(datetime(2026, 7, 17, 14, 0, tzinfo=UTC))
    events: list[tuple[str, bool]] = []
    source = CachedFactorPriceSource(
        repository,
        upstream,
        end_tolerance_days=0,
        clock=clock,
        pinned_symbols=frozenset({"AAA"}),
        on_price_ready=lambda symbol, cached: events.append((symbol, cached)),
    )
    start = date(2026, 1, 2)
    end = date(2026, 1, 5)

    source.fetch_daily_prices("AAA", start, end)
    clock.value += timedelta(hours=13)
    source.fetch_daily_prices("AAA", start, end)

    assert upstream.calls == 1
    assert events == [("AAA", False), ("AAA", True)]
