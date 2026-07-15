from datetime import date, timedelta

from app.market_data.security_history import (
    SecurityHistoryConfig,
    load_cached_security_history,
    provider_symbol,
    sync_security_history_cache,
)
from app.market_data.tiingo import MarketDataProviderError
from app.repo import PortfolioRepository
from portfolio_analyst.types import BenchmarkPricePoint, Holding


class SyntheticProvider:
    provider_name = "tiingo"

    def __init__(self) -> None:
        self.calls: list[tuple[str, date, date]] = []

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        self.calls.append((symbol, start_date, end_date))
        return [
            BenchmarkPricePoint(
                price_date=start_date + timedelta(days=index),
                adjusted_close=100 + index * 0.1,
            )
            for index in range((end_date - start_date).days + 1)
        ]


class FailsOnceProvider(SyntheticProvider):
    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        if not self.calls:
            self.calls.append((symbol, start_date, end_date))
            raise MarketDataProviderError("provider_rate_limited", "Synthetic rate limit")
        return super().fetch_adjusted_closes(symbol, start_date, end_date)


def test_security_history_sync_is_cache_first_snapshot_bounded_and_aliases_symbols(
    tmp_path,
) -> None:
    repository = PortfolioRepository(tmp_path / "prices.sqlite3")
    repository.ensure_schema()
    provider = SyntheticProvider()
    snapshot = date(2026, 7, 10)
    holdings = [
        Holding(symbol="BRK.B", name="Berkshire", quantity=1, market_value=60),
        Holding(symbol="VTI", name="Vanguard", quantity=1, market_value=30),
        Holding(
            symbol="CASH",
            name="Cash",
            quantity=1,
            market_value=10,
            security_type="Cash",
        ),
    ]
    config = SecurityHistoryConfig(max_requests_per_sync=45)

    refreshed = sync_security_history_cache(
        repository,
        config,
        holdings,
        snapshot,
        provider=provider,
    )
    cached = sync_security_history_cache(
        repository,
        config,
        holdings,
        snapshot,
        provider=provider,
    )
    series = load_cached_security_history(repository, config, holdings, snapshot)

    assert refreshed.status == "refreshed"
    assert refreshed.requested_assets == 2
    assert refreshed.refreshed_assets == 2
    assert [call[0] for call in provider.calls] == ["BRK-B", "VTI"]
    assert all(call[2] == snapshot for call in provider.calls)
    assert cached.status == "cached"
    assert cached.cached_assets == 2
    assert len(provider.calls) == 2
    assert {item.symbol for item in series} == {"BRK.B", "VTI"}
    assert max(point.price_date for item in series for point in item.points) == snapshot
    assert provider_symbol("BRK.B") == "BRK-B"


def test_security_history_sync_discloses_request_budget_deferrals(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "prices.sqlite3")
    repository.ensure_schema()
    provider = SyntheticProvider()
    holdings = [
        Holding(symbol=symbol, name=symbol, quantity=1, market_value=value)
        for symbol, value in [("AAA", 30), ("BBB", 20), ("CCC", 10)]
    ]

    first = sync_security_history_cache(
        repository,
        SecurityHistoryConfig(max_requests_per_sync=2),
        holdings,
        date(2026, 7, 10),
        provider=provider,
    )

    resumed = sync_security_history_cache(
        repository,
        SecurityHistoryConfig(max_requests_per_sync=2),
        holdings,
        date(2026, 7, 10),
        provider=provider,
        retry_failures=True,
    )

    assert first.status == "partial"
    assert first.refreshed_assets == 2
    assert first.deferred_assets == 1
    assert resumed.status == "refreshed"
    assert resumed.cached_assets == 2
    assert resumed.refreshed_assets == 1
    assert resumed.deferred_assets == 0
    assert [call[0] for call in provider.calls] == ["AAA", "BBB", "CCC"]


def test_explicit_resume_retries_fresh_failures_without_forcing_completed_assets(
    tmp_path,
) -> None:
    repository = PortfolioRepository(tmp_path / "prices.sqlite3")
    repository.ensure_schema()
    provider = FailsOnceProvider()
    holdings = [Holding(symbol="AAA", name="AAA", quantity=1, market_value=100)]
    config = SecurityHistoryConfig(max_requests_per_sync=2)
    snapshot = date(2026, 7, 10)

    failed = sync_security_history_cache(
        repository,
        config,
        holdings,
        snapshot,
        provider=provider,
    )
    skipped = sync_security_history_cache(
        repository,
        config,
        holdings,
        snapshot,
        provider=provider,
    )
    resumed = sync_security_history_cache(
        repository,
        config,
        holdings,
        snapshot,
        provider=provider,
        retry_failures=True,
    )

    assert failed.status == "failed"
    assert skipped.status == "failed"
    assert resumed.status == "refreshed"
    assert resumed.refreshed_assets == 1
    assert len(provider.calls) == 2
