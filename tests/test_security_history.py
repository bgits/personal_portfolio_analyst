from datetime import date, timedelta

from app.market_data.security_history import (
    SecurityHistoryConfig,
    load_cached_security_history,
    provider_symbol,
    sync_security_history_cache,
)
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

    result = sync_security_history_cache(
        repository,
        SecurityHistoryConfig(max_requests_per_sync=2),
        holdings,
        date(2026, 7, 10),
        provider=provider,
    )

    assert result.status == "partial"
    assert result.refreshed_assets == 2
    assert result.deferred_assets == 1
    assert [call[0] for call in provider.calls] == ["AAA", "BBB"]
