from datetime import UTC, date, datetime, timedelta

from app.market_data.security_history import (
    SecurityHistoryConfig,
    load_cached_security_history,
    provider_symbol,
    sync_security_history_cache,
)
from app.market_data.security_history_jobs import (
    initial_security_history_progress,
    run_security_history_job,
    security_history_input_fingerprint,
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


class PausesOnceProvider(SyntheticProvider):
    def __init__(self, retry_at: datetime) -> None:
        super().__init__()
        self.retry_at = retry_at
        self.paused = False

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        if not self.paused:
            self.paused = True
            self.calls.append((symbol, start_date, end_date))
            raise MarketDataProviderError(
                "provider_rate_limited",
                "Synthetic rate limit",
                retry_at=self.retry_at,
            )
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


def test_durable_security_history_job_pauses_and_resumes_same_checkpoint(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "prices.sqlite3")
    repository.ensure_schema()
    holdings = [Holding(symbol="AAA", name="AAA", quantity=1, market_value=100)]
    portfolio = repository.create_portfolio(
        "Synthetic account",
        "Synthetic fixture",
        date(2026, 7, 10),
        holdings,
        [],
        [],
    )
    config = SecurityHistoryConfig(lookback_years=1, max_requests_per_sync=2)
    retry_at = datetime.now(UTC) + timedelta(hours=1)
    provider = PausesOnceProvider(retry_at)
    job, created = repository.create_or_get_security_history_job(
        portfolio.id,
        provider=provider.provider_name,
        input_fingerprint=security_history_input_fingerprint(portfolio, holdings, config),
        requested_start=date(2025, 7, 10),
        requested_end=portfolio.snapshot_date,
        progress=initial_security_history_progress(holdings),
    )

    paused = run_security_history_job(
        repository,
        job.id,
        provider,
        config=config,
    )
    restarted_repository = PortfolioRepository(repository.path)
    restarted_repository.ensure_schema()
    resumed = run_security_history_job(
        restarted_repository,
        job.id,
        provider,
        config=config,
        claim_at=retry_at + timedelta(seconds=1),
    )

    assert created is True
    assert paused is not None
    assert paused.status == "paused"
    assert paused.issue_code == "provider_rate_limited"
    assert paused.next_retry_at == retry_at
    assert paused.progress.processed_symbol_ids == []
    assert resumed is not None
    assert resumed.id == paused.id
    assert resumed.status == "ready"
    assert resumed.progress.fetched_symbols == 1
    assert resumed.progress.processed_symbol_ids == ["AAA"]
    assert len(provider.calls) == 2


def test_durable_job_reuses_complete_shared_factor_price_range(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "prices.sqlite3")
    repository.ensure_schema()
    holdings = [Holding(symbol="AAA", name="AAA", quantity=1, market_value=100)]
    portfolio = repository.create_portfolio(
        "Synthetic account",
        "Synthetic fixture",
        date(2026, 7, 10),
        holdings,
        [],
        [],
    )
    config = SecurityHistoryConfig(lookback_years=1, max_requests_per_sync=2)
    start = date(2025, 7, 10)
    shared_points = [
        BenchmarkPricePoint(
            price_date=start + timedelta(days=index),
            adjusted_close=100 + index * 0.1,
        )
        for index in range((portfolio.snapshot_date - start).days + 1)
    ]
    repository.upsert_market_prices("AAA", "tiingo", shared_points)
    provider = SyntheticProvider()
    job, _ = repository.create_or_get_security_history_job(
        portfolio.id,
        provider=provider.provider_name,
        input_fingerprint=security_history_input_fingerprint(portfolio, holdings, config),
        requested_start=start,
        requested_end=portfolio.snapshot_date,
        progress=initial_security_history_progress(holdings),
    )

    completed = run_security_history_job(
        repository,
        job.id,
        provider,
        config=config,
    )
    series = load_cached_security_history(
        repository,
        config,
        holdings,
        portfolio.snapshot_date,
    )

    assert completed is not None
    assert completed.status == "ready"
    assert completed.progress.cached_symbols == 1
    assert completed.progress.fetched_symbols == 0
    assert provider.calls == []
    assert len(series) == 1
    assert series[0].symbol == "AAA"
