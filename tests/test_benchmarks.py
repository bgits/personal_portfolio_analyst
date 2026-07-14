from datetime import date, timedelta
from decimal import Decimal
from math import prod

import httpx
import pytest
from app import main as api_main
from app.market_data.benchmarks import (
    BenchmarkConfig,
    load_cached_benchmark,
    sync_benchmark_cache,
)
from app.market_data.tiingo import BenchmarkProviderError, TiingoBenchmarkProvider
from app.repo import PortfolioRepository
from fastapi.testclient import TestClient
from portfolio_analyst.analysis.benchmark import align_benchmark_prices
from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    DailyAccountValue,
    DailyReturnSeries,
    Holding,
)


class SyntheticTiingoProvider:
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
        points: list[BenchmarkPricePoint] = []
        current = start_date
        index = 0
        price = 100.0
        while current <= end_date:
            price *= 1.0 + 0.0002 + 0.0001 * (index % 5)
            points.append(BenchmarkPricePoint(price_date=current, adjusted_close=price))
            current += timedelta(days=1)
            index += 1
        return points


def _series_from_returns(start_date: date, returns: list[float]) -> DailyReturnSeries:
    values = [DailyAccountValue(valuation_date=start_date, account_value=Decimal("100"))]
    current_date = start_date
    current_value = Decimal("100")
    for return_value in returns:
        current_date += timedelta(days=1)
        current_value *= Decimal(1) + Decimal(str(return_value))
        values.append(
            DailyAccountValue(
                valuation_date=current_date,
                account_value=current_value,
            )
        )
    series = calculate_daily_return_series(values, [], flow_review_complete=True)
    assert series.available
    return series


def _persist_series(repository: PortfolioRepository, series: DailyReturnSeries) -> str:
    record = repository.create_portfolio(
        "Synthetic benchmark fixture",
        "Synthetic test",
        series.end_date or date(2026, 1, 1),
        [
            Holding(
                symbol="SYN",
                name="Synthetic holding",
                quantity=1,
                market_value=100,
            )
        ],
        [],
        [],
        daily_returns=series,
    )
    return record.id


def test_tiingo_provider_uses_auth_header_and_parses_adjusted_closes() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Token private-test-key"
        assert "private-test-key" not in str(request.url)
        assert request.url.params["startDate"] == "2026-01-02"
        return httpx.Response(
            200,
            json=[
                {"date": "2026-01-02T00:00:00.000Z", "adjClose": 100.0},
                {"date": "2026-01-05T00:00:00.000Z", "adjClose": 102.5},
            ],
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        provider = TiingoBenchmarkProvider("private-test-key", client=client)
        points = provider.fetch_adjusted_closes(
            "SPY",
            date(2026, 1, 2),
            date(2026, 1, 5),
        )

    assert [point.price_date for point in points] == [date(2026, 1, 2), date(2026, 1, 5)]
    assert points[-1].adjusted_close == 102.5


def test_tiingo_provider_errors_are_stable_and_do_not_include_response_body() -> None:
    body = "sensitive upstream diagnostic"

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text=body)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        provider = TiingoBenchmarkProvider("bad-key", client=client)
        with pytest.raises(BenchmarkProviderError) as captured:
            provider.fetch_adjusted_closes("SPY", date(2026, 1, 2), date(2026, 1, 5))

    assert captured.value.code == "provider_auth_failed"
    assert body not in captured.value.detail
    assert "bad-key" not in captured.value.detail


def test_alignment_is_backward_only_and_blocks_stale_prices() -> None:
    series = _series_from_returns(date(2026, 1, 2), [0.0, 0.01, 0.02])
    prices = [
        BenchmarkPricePoint(price_date=date(2026, 1, 2), adjusted_close=100),
        BenchmarkPricePoint(price_date=date(2026, 1, 5), adjusted_close=110),
    ]

    benchmark = align_benchmark_prices(
        series,
        prices,
        symbol="SPY",
        name="S&P 500 ETF proxy",
        provider="tiingo",
    )

    assert benchmark.available is True
    assert benchmark.points[1].price_as_of == date(2026, 1, 2)
    assert benchmark.points[1].daily_return == 0
    assert benchmark.points[2].price_as_of == date(2026, 1, 2)
    assert benchmark.points[2].daily_return == 0
    assert benchmark.points[3].price_as_of == date(2026, 1, 5)
    assert benchmark.points[3].daily_return == pytest.approx(0.1)

    stale_series = _series_from_returns(date(2026, 1, 2), [0.0] * 5)
    stale = align_benchmark_prices(
        stale_series,
        prices[:1],
        symbol="SPY",
        name="S&P 500 ETF proxy",
        provider="tiingo",
    )
    assert stale.available is False
    assert "greater than 4 calendar days" in stale.detail


def test_benchmark_cache_refreshes_once_then_serves_aligned_data(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "benchmark.sqlite3")
    repository.ensure_schema()
    series = _series_from_returns(date(2026, 1, 2), [0.001] * 30)
    _persist_series(repository, series)
    provider = SyntheticTiingoProvider()
    config = BenchmarkConfig(symbol="SPY", name="S&P 500 ETF proxy")

    refreshed = sync_benchmark_cache(repository, config, provider=provider)
    cached = sync_benchmark_cache(repository, config, provider=provider)
    benchmark = load_cached_benchmark(repository, config, series)

    assert refreshed.status == "refreshed"
    assert cached.status == "cached"
    assert len(provider.calls) == 1
    assert benchmark.available is True
    assert benchmark.observations == series.observations
    assert benchmark.return_observations == series.return_observations


def test_relative_metrics_use_identical_aligned_intervals() -> None:
    benchmark_returns = [0.001 + 0.0001 * (index % 5) for index in range(30)]
    daily_risk_free = (1.04 ** (1 / 252)) - 1
    portfolio_returns = [
        daily_risk_free + 2 * (value - daily_risk_free) for value in benchmark_returns
    ]
    start_date = date(2026, 1, 1)
    series = _series_from_returns(start_date, portfolio_returns)

    price = 100.0
    prices = [BenchmarkPricePoint(price_date=start_date, adjusted_close=price)]
    for index, return_value in enumerate(benchmark_returns, start=1):
        price *= 1.0 + return_value
        prices.append(
            BenchmarkPricePoint(
                price_date=start_date + timedelta(days=index),
                adjusted_close=price,
            )
        )
    benchmark = align_benchmark_prices(
        series,
        prices,
        symbol="SPY",
        name="S&P 500 ETF proxy",
        provider="tiingo",
    )
    report = calculate_strategy_tear_sheet(series, benchmark)
    metrics = {metric.key: metric for metric in report.metrics}
    gates = {gate.key: gate for gate in report.gates}

    assert gates["benchmark"].available is True
    assert metrics["beta"].value == pytest.approx(2.0)
    assert metrics["alpha"].value == pytest.approx(0.0, abs=1e-10)
    assert metrics["correlation"].value == pytest.approx(1.0)
    assert metrics["r_squared"].value == pytest.approx(1.0)
    assert metrics["benchmark_return"].value == pytest.approx(
        prod(1 + value for value in benchmark_returns) - 1
    )
    assert metrics["rolling_beta"].status == "insufficient_history"
    assert report.daily_points[-1].benchmark_cumulative_return == pytest.approx(
        metrics["benchmark_return"].value
    )


def test_api_startup_and_refresh_use_tiingo_cache_without_dashboard_fetches(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "api.sqlite3")
    provider = SyntheticTiingoProvider()
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "benchmark_provider", provider)

    with TestClient(api_main.app) as client:
        portfolios = client.get("/api/portfolios").json()
        calls_after_startup = len(provider.calls)
        dashboard = client.get(f"/api/portfolios/{portfolios[0]['id']}/dashboard")
        refresh = client.post("/api/benchmarks/refresh")

    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert payload["benchmark"]["available"] is True
    assert payload["benchmark"]["symbol"] == "SPY"
    assert len(provider.calls) == calls_after_startup + 1
    assert calls_after_startup == 1
    assert refresh.json()["status"] == "refreshed"
    gates = {gate["key"]: gate for gate in payload["tear_sheet"]["gates"]}
    metrics = {metric["key"]: metric for metric in payload["tear_sheet"]["metrics"]}
    assert gates["benchmark"]["available"] is True
    assert metrics["beta"]["status"] == "available"
    assert metrics["rolling_beta"]["status"] == "available"
