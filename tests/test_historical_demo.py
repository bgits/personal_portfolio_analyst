from datetime import date, timedelta
from math import cos, sin
from unittest.mock import Mock

import pytest
from app import main as api_main
from app.historical_demo import (
    HIGH_RETURN_LOW_SHARPE_DEMO_SCENARIO,
    HISTORICAL_DEMO_ASSETS,
    HISTORICAL_DEMO_BENCHMARK_SYMBOL,
    HISTORICAL_DEMO_END,
    HISTORICAL_DEMO_PROVIDER,
    HISTORICAL_DEMO_SCENARIOS,
    HISTORICAL_DEMO_START,
    PRIMARY_HISTORICAL_DEMO_SCENARIO,
    load_historical_demo,
    sync_historical_demo_cache,
)
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient
from portfolio_analyst.analysis.hypothetical_portfolio import (
    build_quarterly_rebalanced_hypothetical_portfolio,
)
from portfolio_analyst.types import BenchmarkPricePoint, Holding, SecurityPriceSeries


def _weekdays(start_date: date, end_date: date) -> list[date]:
    dates: list[date] = []
    current = start_date
    while current <= end_date:
        if current.weekday() < 5:
            dates.append(current)
        current += timedelta(days=1)
    return dates


def _synthetic_observed_price_fixture(symbol: str, symbol_index: int) -> list[BenchmarkPricePoint]:
    dates = _weekdays(HISTORICAL_DEMO_START, HISTORICAL_DEMO_END)
    wealth = 100.0
    points = [BenchmarkPricePoint(price_date=dates[0], adjusted_close=wealth)]
    for index, price_date in enumerate(dates[1:], start=1):
        market_return = 0.00038 + 0.0032 * sin(index * 0.071) + 0.0016 * cos(index * 0.023)
        if 175 <= index < 190 or 510 <= index < 525:
            market_return -= 0.004
        if symbol == HISTORICAL_DEMO_BENCHMARK_SYMBOL:
            daily_return = market_return
        else:
            beta = 0.82 + symbol_index * 0.07
            idiosyncratic = 0.0015 * sin(index * (0.11 + symbol_index * 0.007) + symbol_index)
            daily_return = 0.00005 + beta * market_return + idiosyncratic
        wealth *= 1.0 + daily_return
        points.append(BenchmarkPricePoint(price_date=price_date, adjusted_close=wealth))
    return points


def _populate_complete_demo_cache(repository: PortfolioRepository) -> None:
    repository.ensure_schema()
    for index, asset in enumerate(HISTORICAL_DEMO_ASSETS):
        repository.upsert_market_prices(
            asset.symbol,
            HISTORICAL_DEMO_PROVIDER,
            _synthetic_observed_price_fixture(asset.symbol, index),
        )
    repository.upsert_market_prices(
        HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        HISTORICAL_DEMO_PROVIDER,
        _synthetic_observed_price_fixture(HISTORICAL_DEMO_BENCHMARK_SYMBOL, 0),
    )


def test_quarterly_hypothetical_builder_rebalances_after_first_quarter_close() -> None:
    dates = [date(2026, 3, 31), date(2026, 4, 1), date(2026, 4, 2)]
    prices = [
        SecurityPriceSeries(
            symbol="AAA",
            provider_symbol="AAA",
            provider="synthetic_test",
            points=[
                BenchmarkPricePoint(price_date=price_date, adjusted_close=close)
                for price_date, close in zip(dates, [100.0, 110.0, 121.0], strict=True)
            ],
        ),
        SecurityPriceSeries(
            symbol="BBB",
            provider_symbol="BBB",
            provider="synthetic_test",
            points=[
                BenchmarkPricePoint(price_date=price_date, adjusted_close=close)
                for price_date, close in zip(dates, [100.0, 90.0, 81.0], strict=True)
            ],
        ),
    ]

    result = build_quarterly_rebalanced_hypothetical_portfolio(
        prices,
        {"AAA": 0.5, "BBB": 0.5},
        initial_value=1_000,
    )

    assert result.daily_returns.evidence_status == "hypothetical_historical"
    assert result.daily_returns.points[-1].account_value == pytest.approx(1_000)
    assert result.ending_values == pytest.approx({"AAA": 550.0, "BBB": 450.0})
    assert all(
        point.evidence_status == "hypothetical_historical" for point in result.daily_returns.points
    )


def test_historical_demo_requires_one_complete_exact_cache_matrix(tmp_path) -> None:
    complete = PortfolioRepository(tmp_path / "complete.sqlite3")
    _populate_complete_demo_cache(complete)

    evidence = load_historical_demo(complete)

    assert evidence is not None
    assert evidence.daily_returns.evidence_status == "hypothetical_historical"
    assert evidence.daily_returns.start_date == HISTORICAL_DEMO_START
    assert evidence.daily_returns.end_date == HISTORICAL_DEMO_END
    assert evidence.benchmark.available is True
    assert evidence.benchmark.symbol == "SPY"
    assert {holding.symbol for holding in evidence.holdings} == {
        asset.symbol for asset in HISTORICAL_DEMO_ASSETS
    }
    assert sum(holding.market_value for holding in evidence.holdings) == pytest.approx(
        float(evidence.daily_returns.points[-1].account_value),
        abs=0.02,
    )

    incomplete = PortfolioRepository(tmp_path / "incomplete.sqlite3")
    _populate_complete_demo_cache(incomplete)
    with incomplete._connect() as connection:
        connection.execute(
            "DELETE FROM benchmark_prices WHERE symbol = ? AND price_date = ?",
            (HISTORICAL_DEMO_BENCHMARK_SYMBOL, HISTORICAL_DEMO_END.isoformat()),
        )

    assert load_historical_demo(incomplete) is None


def test_each_historical_demo_scenario_uses_its_own_fixed_manifest(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "scenarios.sqlite3")
    _populate_complete_demo_cache(repository)

    primary = load_historical_demo(repository, PRIMARY_HISTORICAL_DEMO_SCENARIO)
    high_return_low_sharpe = load_historical_demo(
        repository,
        HIGH_RETURN_LOW_SHARPE_DEMO_SCENARIO,
    )

    assert primary is not None
    assert high_return_low_sharpe is not None
    assert len({scenario.key for scenario in HISTORICAL_DEMO_SCENARIOS}) == len(
        HISTORICAL_DEMO_SCENARIOS
    )
    assert all(
        sum(asset.initial_weight for asset in scenario.assets) == pytest.approx(1.0)
        for scenario in HISTORICAL_DEMO_SCENARIOS
    )
    assert {holding.symbol for holding in primary.holdings} == {
        asset.symbol for asset in PRIMARY_HISTORICAL_DEMO_SCENARIO.assets
    }
    assert {holding.symbol for holding in high_return_low_sharpe.holdings} == {
        "AVGO",
        "MSFT",
        "QQQ",
    }
    assert high_return_low_sharpe.scenario.key == "high_return_low_sharpe_v1"
    assert high_return_low_sharpe.benchmark.symbol == "SPY"
    assert high_return_low_sharpe.daily_returns.points != primary.daily_returns.points


def test_historical_demo_sync_uses_fixed_manifest_and_provider_alias(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "sync.sqlite3")
    repository.ensure_schema()
    provider = Mock(provider_name=HISTORICAL_DEMO_PROVIDER)
    provider.fetch_adjusted_closes.side_effect = lambda symbol, _start, _end: (
        _synthetic_observed_price_fixture(
            "BRK.B" if symbol == "BRK-B" else symbol,
            0,
        )
    )

    result = sync_historical_demo_cache(repository, provider)

    assert result.status == "refreshed"
    assert result.refreshed_assets == len(HISTORICAL_DEMO_ASSETS) + 1
    assert [call.args[0] for call in provider.fetch_adjusted_closes.call_args_list] == [
        *(asset.provider_symbol for asset in HISTORICAL_DEMO_ASSETS),
        HISTORICAL_DEMO_BENCHMARK_SYMBOL,
    ]
    assert load_historical_demo(repository) is not None


def test_startup_fills_observed_demo_cache_before_dashboard_reads(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "startup.sqlite3")
    provider = Mock(provider_name=HISTORICAL_DEMO_PROVIDER)
    provider.fetch_adjusted_closes.side_effect = lambda symbol, _start, _end: (
        _synthetic_observed_price_fixture(
            "BRK.B" if symbol == "BRK-B" else symbol,
            0,
        )
    )
    app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            benchmark_provider=provider,
            seed_demo=True,
            run_startup_sync=True,
            run_background_jobs=False,
        )
    )

    with TestClient(app) as client:
        calls_after_startup = provider.fetch_adjusted_closes.call_count
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")

    assert calls_after_startup == len(HISTORICAL_DEMO_ASSETS) + 1
    assert provider.fetch_adjusted_closes.call_count == calls_after_startup
    assert [call.args[0] for call in provider.fetch_adjusted_closes.call_args_list] == [
        *(asset.provider_symbol for asset in HISTORICAL_DEMO_ASSETS),
        HISTORICAL_DEMO_BENCHMARK_SYMBOL,
    ]
    assert dashboard.json()["daily_returns"]["evidence_status"] == "hypothetical_historical"
    assert dashboard.json()["benchmark"]["symbol"] == "SPY"


def test_historical_demo_sync_repairs_an_interior_cache_gap(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "repair.sqlite3")
    _populate_complete_demo_cache(repository)
    missing_date = _weekdays(HISTORICAL_DEMO_START, HISTORICAL_DEMO_END)[100]
    with repository._connect() as connection:
        connection.execute(
            "DELETE FROM benchmark_prices WHERE symbol = ? AND price_date = ?",
            (HISTORICAL_DEMO_ASSETS[0].symbol, missing_date.isoformat()),
        )
    provider = Mock(provider_name=HISTORICAL_DEMO_PROVIDER)
    provider.fetch_adjusted_closes.side_effect = lambda symbol, _start, _end: (
        _synthetic_observed_price_fixture(
            "BRK.B" if symbol == "BRK-B" else symbol,
            0,
        )
    )

    result = sync_historical_demo_cache(repository, provider)

    assert result.status == "refreshed"
    assert provider.fetch_adjusted_closes.call_count == len(HISTORICAL_DEMO_ASSETS) + 1
    assert load_historical_demo(repository) is not None


def test_seeded_demo_atomically_upgrades_to_historical_simulation_from_cache(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "api.sqlite3")
    _populate_complete_demo_cache(repository)
    unexpected_provider = Mock()
    unexpected_provider.fetch_adjusted_closes.side_effect = AssertionError(
        "Dashboard reads must remain cache-only"
    )
    app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            security_history_provider=unexpected_provider,
            seed_demo=True,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )

    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        stress = client.post(
            f"/api/portfolios/{portfolio_id}/benchmark-stress",
            json={"shock": -0.30},
        )

    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert payload["portfolio"]["source_label"] == "Hypothetical historical demo"
    assert payload["daily_returns"]["evidence_status"] == "hypothetical_historical"
    assert payload["tear_sheet"]["evidence_status"] == "hypothetical_historical"
    assert payload["benchmark"]["symbol"] == "SPY"
    assert payload["benchmark"]["provider"] == HISTORICAL_DEMO_PROVIDER
    ending_value = float(payload["daily_returns"]["points"][-1]["account_value"])
    assert sum(holding["market_value"] for holding in payload["holdings"]) == pytest.approx(
        ending_value,
        abs=0.02,
    )
    evidence = load_historical_demo(repository)
    assert evidence is not None
    ending_price_by_symbol = {
        series.symbol: series.points[-1].adjusted_close for series in evidence.security_prices
    }
    for holding in payload["holdings"]:
        assert holding["price"] == pytest.approx(ending_price_by_symbol[holding["symbol"]])
        assert holding["market_value"] == pytest.approx(
            holding["quantity"] * holding["price"],
            abs=0.02,
        )
    assert payload["risk"]["evidence"]["provider"] == HISTORICAL_DEMO_PROVIDER
    assert payload["risk"]["model"] == "historical_shrinkage_v1"
    assert payload["efficient_frontier"]["available"] is True
    assert "synthetic" not in payload["efficient_frontier"]["return_methodology"].lower()
    beta = next(metric for metric in payload["tear_sheet"]["metrics"] if metric["key"] == "beta")
    assert beta["status"] == "available"
    assert 0.5 < beta["value"] < 1.5
    assert stress.status_code == 200
    assert stress.json()["benchmark_provider"] == HISTORICAL_DEMO_PROVIDER
    unexpected_provider.fetch_adjusted_closes.assert_not_called()


def test_startup_seeds_both_historical_demo_accounts_idempotently(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "two-demos.sqlite3")
    _populate_complete_demo_cache(repository)
    repository.create_portfolio(
        "Existing user account",
        "Synthetic test fixture",
        HISTORICAL_DEMO_END,
        [Holding(symbol="AAA", name="Synthetic holding", quantity=1, market_value=100)],
        [],
        [],
    )
    dependencies = api_main.ApplicationDependencies(
        repository=repository,
        return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
        seed_demo=True,
        run_startup_sync=False,
        run_background_jobs=False,
    )
    app = api_main.create_app(dependencies)

    for _ in range(2):
        with TestClient(app) as client:
            portfolios = client.get("/api/portfolios").json()
            demos = [portfolio for portfolio in portfolios if portfolio["is_demo"]]
            assert [portfolio["name"] for portfolio in demos] == [
                scenario.portfolio_name for scenario in HISTORICAL_DEMO_SCENARIOS
            ]
            for portfolio, scenario in zip(
                demos,
                HISTORICAL_DEMO_SCENARIOS,
                strict=True,
            ):
                dashboard = client.get(f"/api/portfolios/{portfolio['id']}/dashboard").json()
                assert dashboard["portfolio"]["source_label"] == ("Hypothetical historical demo")
                assert dashboard["benchmark"]["symbol"] == "SPY"
                assert {holding["symbol"] for holding in dashboard["holdings"]} == {
                    asset.symbol for asset in scenario.assets
                }
                factor_holdings = {
                    profile.symbol
                    for profile in repository.get_factor_model(portfolio["id"]).profiles
                    if profile.profile_kind == "holding"
                }
                assert factor_holdings == {asset.symbol for asset in scenario.assets}

    assert len([portfolio for portfolio in repository.list_portfolios() if portfolio.is_demo]) == 2
