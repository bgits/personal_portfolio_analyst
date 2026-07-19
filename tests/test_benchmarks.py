from datetime import date, timedelta
from decimal import Decimal
from math import prod, sqrt
from statistics import fmean, stdev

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
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient
from portfolio_analyst.analysis.benchmark import align_benchmark_prices
from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    BenchmarkSeries,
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


def _benchmark_from_returns(
    series: DailyReturnSeries,
    start_date: date,
    returns: list[float],
) -> BenchmarkSeries:
    price = 100.0
    prices = [BenchmarkPricePoint(price_date=start_date, adjusted_close=price)]
    for index, return_value in enumerate(returns, start=1):
        price *= 1.0 + return_value
        prices.append(
            BenchmarkPricePoint(
                price_date=start_date + timedelta(days=index),
                adjusted_close=price,
            )
        )
    return align_benchmark_prices(
        series,
        prices,
        symbol="SPY",
        name="S&P 500 ETF proxy",
        provider="tiingo",
    )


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


def test_comparison_projection_is_side_by_side_and_formula_consistent() -> None:
    benchmark_returns = [0.0004 + 0.0012 * ((index % 9) - 4) / 4 for index in range(400)]
    daily_risk_free = (1.04 ** (1 / 252)) - 1
    portfolio_returns = [
        daily_risk_free + 1.5 * (value - daily_risk_free) for value in benchmark_returns
    ]
    start_date = date(2025, 1, 1)
    series = _series_from_returns(start_date, portfolio_returns)
    benchmark = _benchmark_from_returns(series, start_date, benchmark_returns)

    report = calculate_strategy_tear_sheet(series, benchmark)
    benchmark_metrics = {metric.key: metric for metric in report.benchmark_metrics}
    final_point = report.daily_points[-1]
    strategy_window = portfolio_returns[-126:]
    benchmark_window = benchmark_returns[-126:]
    strategy_excess = [value - daily_risk_free for value in strategy_window]
    benchmark_excess = [value - daily_risk_free for value in benchmark_window]
    volatility_scale = stdev(benchmark_returns) / stdev(portfolio_returns)

    assert report.comparison_available is True
    assert "SPY" in report.comparison_detail
    assert benchmark_metrics["cumulative_return"].value == pytest.approx(
        prod(1 + value for value in benchmark_returns) - 1
    )
    assert benchmark_metrics["annualized_volatility"].value == pytest.approx(
        stdev(benchmark_returns) * sqrt(252)
    )
    assert benchmark_metrics["sortino"].status == "missing_target"
    assert benchmark_metrics["time_in_market"].status == "not_derivable"
    assert [row.key for row in report.benchmark_trailing_returns] == [
        row.key for row in report.trailing_returns
    ]

    assert final_point.active_daily_return == pytest.approx(
        portfolio_returns[-1] - benchmark_returns[-1]
    )
    assert final_point.cumulative_active_return == pytest.approx(
        sum(
            portfolio - benchmark_return
            for portfolio, benchmark_return in zip(
                portfolio_returns, benchmark_returns, strict=True
            )
        )
    )
    assert final_point.volatility_matched_cumulative_return == pytest.approx(
        prod(1 + value * volatility_scale for value in portfolio_returns) - 1
    )
    assert final_point.rolling_beta_126 == pytest.approx(1.5)
    assert final_point.rolling_beta_252 == pytest.approx(1.5)
    assert final_point.rolling_volatility_126 == pytest.approx(stdev(strategy_window) * sqrt(252))
    assert final_point.benchmark_rolling_volatility_126 == pytest.approx(
        stdev(benchmark_window) * sqrt(252)
    )
    assert final_point.rolling_sharpe_126 == pytest.approx(
        fmean(strategy_excess) / stdev(strategy_excess) * sqrt(252)
    )
    assert final_point.benchmark_rolling_sharpe_126 == pytest.approx(
        fmean(benchmark_excess) / stdev(benchmark_excess) * sqrt(252)
    )

    assert report.monthly_comparisons
    monthly = report.monthly_comparisons[2]
    assert monthly.arithmetic_active_return == pytest.approx(
        monthly.strategy_return - monthly.benchmark_return
    )
    assert monthly.geometric_active_return == pytest.approx(
        (1 + monthly.strategy_return) / (1 + monthly.benchmark_return) - 1
    )
    assert monthly.multiplier == pytest.approx(monthly.strategy_return / monthly.benchmark_return)
    assert monthly.outcome == (
        "won" if monthly.strategy_return > monthly.benchmark_return else "lost"
    )
    complete_months = sum(not row.is_partial for row in report.monthly_returns)
    assert sum(row.strategy_count for row in report.comparison_monthly_histogram) == (
        complete_months
    )
    assert sum(row.benchmark_count for row in report.comparison_monthly_histogram) == (
        complete_months
    )


def test_tiny_nonzero_benchmark_period_keeps_finite_multiplier() -> None:
    start_date = date(2026, 1, 1)
    series = _series_from_returns(start_date, [0.01])
    benchmark = _benchmark_from_returns(series, start_date, [5e-13])

    report = calculate_strategy_tear_sheet(series, benchmark)

    assert report.comparison_available is True
    assert len(report.annual_comparisons) == 1
    assert report.annual_comparisons[0].benchmark_return != 0.0
    assert report.annual_comparisons[0].multiplier is not None
    assert report.annual_comparisons[0].multiplier == pytest.approx(
        report.annual_comparisons[0].strategy_return / report.annual_comparisons[0].benchmark_return
    )


def test_invalid_benchmark_removes_the_entire_comparison_projection() -> None:
    start_date = date(2026, 1, 1)
    returns = [0.001 + 0.0001 * (index % 5) for index in range(30)]
    series = _series_from_returns(start_date, returns)
    benchmark = _benchmark_from_returns(series, start_date, returns)
    invalid = benchmark.model_copy(
        update={
            "points": benchmark.points[:-1],
            "observations": benchmark.observations - 1,
            "return_observations": benchmark.return_observations - 1,
        }
    )

    report = calculate_strategy_tear_sheet(series, invalid)
    metrics = {metric.key: metric for metric in report.metrics}

    assert report.comparison_available is False
    assert report.benchmark_metrics == []
    assert report.benchmark_trailing_returns == []
    assert report.monthly_comparisons == []
    assert report.annual_comparisons == []
    assert report.comparison_monthly_histogram == []
    assert metrics["beta"].status == "missing_benchmark"
    assert all(point.benchmark_cumulative_return is None for point in report.daily_points)
    assert all(point.active_daily_return is None for point in report.daily_points)


def test_identical_returns_and_zero_benchmark_periods_have_safe_edge_results() -> None:
    start_date = date(2025, 1, 1)
    varying = [0.001 + 0.0002 * ((index % 7) - 3) for index in range(400)]
    series = _series_from_returns(start_date, varying)
    benchmark = _benchmark_from_returns(series, start_date, varying)
    report = calculate_strategy_tear_sheet(series, benchmark)
    metrics = {metric.key: metric for metric in report.metrics}

    assert metrics["beta"].value == pytest.approx(1.0)
    assert metrics["alpha"].value == pytest.approx(0.0, abs=1e-12)
    assert metrics["correlation"].value == pytest.approx(1.0)
    assert metrics["r_squared"].value == pytest.approx(1.0)
    assert metrics["information_ratio"].status == "not_derivable"
    assert report.daily_points[-1].cumulative_active_return == pytest.approx(0.0)

    flat_benchmark = [0.0] * 400
    flat_series = _series_from_returns(start_date, [0.001] * 400)
    flat = _benchmark_from_returns(flat_series, start_date, flat_benchmark)
    flat_report = calculate_strategy_tear_sheet(flat_series, flat)

    assert flat_report.comparison_available is True
    assert all(row.multiplier is None for row in flat_report.annual_comparisons)
    assert flat_report.daily_points[-1].volatility_matched_cumulative_return is None
    assert flat_report.daily_points[-1].rolling_beta_126 is None


def test_api_startup_and_refresh_use_tiingo_cache_without_dashboard_fetches(
    tmp_path,
) -> None:
    repository = PortfolioRepository(tmp_path / "api.sqlite3")
    repository.ensure_schema()
    daily_returns = _series_from_returns(
        date(2025, 1, 1),
        [0.001 + 0.0002 * ((index % 7) - 3) for index in range(400)],
    )
    record = repository.create_portfolio(
        "Reviewed benchmark test",
        "Synthetic fixture",
        daily_returns.end_date,
        [Holding(symbol="AAA", name="AAA", quantity=1, market_value=100)],
        [],
        [],
        daily_returns=daily_returns,
    )
    provider = SyntheticTiingoProvider()
    app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            benchmark_provider=provider,
            seed_demo=False,
            run_startup_sync=True,
            run_background_jobs=False,
        )
    )

    with TestClient(app) as client:
        calls_after_startup = len(provider.calls)
        dashboard = client.get(f"/api/portfolios/{record.id}/dashboard")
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
    tear_sheet = payload["tear_sheet"]
    assert tear_sheet["comparison_available"] is True
    benchmark_metrics = {metric["key"]: metric for metric in tear_sheet["benchmark_metrics"]}
    assert benchmark_metrics["cumulative_return"]["status"] == "available"
    assert tear_sheet["annual_comparisons"]
    assert tear_sheet["comparison_monthly_histogram"]
    assert sum(row["strategy_count"] for row in tear_sheet["comparison_monthly_histogram"]) == sum(
        row["benchmark_count"] for row in tear_sheet["comparison_monthly_histogram"]
    )
    final_point = tear_sheet["daily_points"][-1]
    assert final_point["benchmark_cumulative_return"] == pytest.approx(
        benchmark_metrics["cumulative_return"]["value"]
    )
    assert final_point["active_daily_return"] is not None
    assert final_point["cumulative_active_return"] is not None
    assert final_point["volatility_matched_cumulative_return"] is not None
    assert final_point["rolling_beta_126"] is not None
    assert final_point["rolling_beta_252"] is not None
    assert final_point["rolling_volatility_126"] is not None
    assert final_point["benchmark_rolling_volatility_126"] is not None
    assert final_point["rolling_sharpe_126"] is not None
    assert final_point["benchmark_rolling_sharpe_126"] is not None


def test_api_invalid_aligned_benchmark_serializes_no_partial_comparison(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "invalid-api.sqlite3")
    repository.ensure_schema()
    daily_returns = _series_from_returns(
        date(2025, 1, 1),
        [0.001 + 0.0002 * ((index % 7) - 3) for index in range(400)],
    )
    record = repository.create_portfolio(
        "Invalid alignment test",
        "Synthetic fixture",
        daily_returns.end_date,
        [Holding(symbol="AAA", name="AAA", quantity=1, market_value=100)],
        [],
        [],
        daily_returns=daily_returns,
    )
    app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            seed_demo=False,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )

    with TestClient(app) as client:
        invalid = BenchmarkSeries(
            available=True,
            symbol="SPY",
            name="S&P 500 ETF proxy",
            provider="tiingo",
            methodology="Synthetic invalid alignment",
            detail="Synthetic invalid alignment for API boundary testing.",
            observations=daily_returns.observations,
            return_observations=daily_returns.return_observations,
            start_date=daily_returns.start_date,
            end_date=daily_returns.end_date,
            points=[],
        )
        monkeypatch.setattr(api_main, "_load_benchmark", lambda _: invalid)
        dashboard = client.get(f"/api/portfolios/{record.id}/dashboard")

    assert dashboard.status_code == 200
    tear_sheet = dashboard.json()["tear_sheet"]
    assert tear_sheet["comparison_available"] is False
    assert tear_sheet["benchmark_metrics"] == []
    assert tear_sheet["benchmark_trailing_returns"] == []
    assert tear_sheet["monthly_comparisons"] == []
    assert tear_sheet["annual_comparisons"] == []
    assert tear_sheet["comparison_monthly_histogram"] == []
    assert all(
        point["benchmark_cumulative_return"] is None and point["active_daily_return"] is None
        for point in tear_sheet["daily_points"]
    )
