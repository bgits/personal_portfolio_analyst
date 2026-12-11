from datetime import date
from unittest.mock import Mock

import pytest
from app import main as api_main
from app.bundled_demo_history import BUNDLED_DEMO_DATES, BUNDLED_DEMO_PRICE_SYMBOLS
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
from portfolio_analyst.analysis.tear_sheet import calculate_return_path_metrics
from portfolio_analyst.types import BenchmarkPricePoint, Holding, SecurityPriceSeries


def _populate_complete_demo_cache(repository: PortfolioRepository) -> None:
    repository.ensure_schema()
    result = sync_historical_demo_cache(repository)
    assert result.status in {"refreshed", "cached"}


def _return_metrics(evidence) -> dict[str, float]:
    metrics = calculate_return_path_metrics(
        [
            (point.valuation_date, point.daily_return)
            for point in evidence.daily_returns.points
            if point.daily_return is not None
        ],
        evidence.daily_returns.start_date,
        evidence.daily_returns.end_date,
    )
    return {
        metric.key: metric.value
        for metric in metrics
        if metric.status == "available" and metric.value is not None
    }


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

    benchmark_metrics = calculate_return_path_metrics(
        [
            (point.valuation_date, point.daily_return)
            for point in primary.benchmark.points
            if point.daily_return is not None
        ],
        primary.benchmark.start_date,
        primary.benchmark.end_date,
    )
    benchmark = {
        metric.key: metric.value
        for metric in benchmark_metrics
        if metric.status == "available" and metric.value is not None
    }
    primary_metrics = _return_metrics(primary)
    concentrated_metrics = _return_metrics(high_return_low_sharpe)
    assert benchmark["cumulative_return"] == pytest.approx(0.76580405, abs=1e-8)
    assert benchmark["cagr"] == pytest.approx(0.20717836, abs=1e-8)
    assert primary_metrics["cagr"] > benchmark["cagr"]
    assert primary_metrics["sharpe"] > benchmark["sharpe"]
    assert concentrated_metrics["cagr"] >= benchmark["cagr"] + 0.03
    assert concentrated_metrics["sharpe"] <= benchmark["sharpe"] - 0.15


def test_historical_demo_sync_loads_the_bundled_fixed_manifest_idempotently(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "sync.sqlite3")
    repository.ensure_schema()

    result = sync_historical_demo_cache(repository)
    repeated = sync_historical_demo_cache(repository)

    assert result.status == "refreshed"
    assert result.refreshed_assets == len(HISTORICAL_DEMO_ASSETS) + 1
    assert repeated.status == "cached"
    assert repeated.cached_assets == len(HISTORICAL_DEMO_ASSETS) + 1
    assert all(
        len(
            repository.get_market_prices(
                symbol,
                HISTORICAL_DEMO_PROVIDER,
                HISTORICAL_DEMO_START,
                HISTORICAL_DEMO_END,
            )
        )
        == len(BUNDLED_DEMO_DATES)
        for symbol in {asset.symbol for asset in HISTORICAL_DEMO_ASSETS}
        | {HISTORICAL_DEMO_BENCHMARK_SYMBOL}
    )
    assert load_historical_demo(repository) is not None


def test_clean_startup_prepares_both_complete_demos_without_external_requests(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "startup.sqlite3")
    provider = Mock(provider_name="tiingo")
    provider.fetch_adjusted_closes.side_effect = AssertionError(
        "Bundled demos must not contact an external provider"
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
        portfolios = client.get("/api/portfolios").json()
        dashboards = [
            client.get(f"/api/portfolios/{portfolio['id']}/dashboard").json()
            for portfolio in portfolios
            if portfolio["is_demo"]
        ]
        leverage_results = [
            client.post(
                f"/api/portfolios/{portfolio['id']}/passive-leverage",
                json={
                    "source": source,
                    "exposure": 1.5,
                    "annual_margin_rate": 0.06,
                },
            )
            for portfolio in portfolios
            if portfolio["is_demo"]
            for source in ("benchmark", "replica")
        ]

    provider.fetch_adjusted_closes.assert_not_called()
    assert len(dashboards) == 2
    assert all(result.status_code == 200 for result in leverage_results)
    assert {result.json()["source"] for result in leverage_results} == {
        "benchmark",
        "replica",
    }
    assert all(result.json()["borrowed_share"] == pytest.approx(0.5) for result in leverage_results)
    assert all(result.json()["financing_drag"] > 0 for result in leverage_results)
    for dashboard in dashboards:
        assert dashboard["daily_returns"]["available"] is True
        assert dashboard["tear_sheet"]["available"] is True
        assert dashboard["benchmark"]["available"] is True
        assert dashboard["benchmark"]["provider"] == HISTORICAL_DEMO_PROVIDER
        assert dashboard["risk"]["evidence"]["provider"] == HISTORICAL_DEMO_PROVIDER
        assert dashboard["efficient_frontier"]["available"] is True
        assert dashboard["passive_replica"]["available"] is True
        assert dashboard["passive_replica_compilation"]["status"] == "ready"
        assert dashboard["passive_replica_compilation"]["provider"] == HISTORICAL_DEMO_PROVIDER
        assert dashboard["passive_replica"]["source_label"].startswith("Data sourced by Tiingo")
    with repository._connect() as connection:
        bundled_symbols = {
            row["symbol"]
            for row in connection.execute(
                "SELECT DISTINCT symbol FROM benchmark_prices WHERE provider = ?",
                (HISTORICAL_DEMO_PROVIDER,),
            ).fetchall()
        }
    assert bundled_symbols == set(BUNDLED_DEMO_PRICE_SYMBOLS)


def test_historical_demo_sync_repairs_an_interior_cache_gap(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "repair.sqlite3")
    _populate_complete_demo_cache(repository)
    missing_date = BUNDLED_DEMO_DATES[100]
    with repository._connect() as connection:
        connection.execute(
            "DELETE FROM benchmark_prices WHERE symbol = ? AND price_date = ?",
            (HISTORICAL_DEMO_ASSETS[0].symbol, missing_date.isoformat()),
        )
    result = sync_historical_demo_cache(repository)

    assert result.status == "refreshed"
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
    assert "observed" in payload["efficient_frontier"]["detail"].lower()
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
                assert dashboard["portfolio"]["source_label"] == "Hypothetical historical demo"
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


def test_custom_demo_scenario_is_opt_in_and_parses_env(monkeypatch) -> None:
    from app.historical_demo import (
        CUSTOM_DEMO_SCENARIO_KEY,
        HISTORICAL_DEMO_INITIAL_VALUE,
        custom_demo_scenario_from_env,
    )

    monkeypatch.delenv("PORTFOLIO_CUSTOM_DEMO_ALLOCATION", raising=False)
    assert custom_demo_scenario_from_env() is None

    monkeypatch.setenv("PORTFOLIO_CUSTOM_DEMO_ALLOCATION", "bdmix:0.4, AQMIX:0.3 ,BPLSX:0.3")
    monkeypatch.setenv("PORTFOLIO_CUSTOM_DEMO_INITIAL_VALUE", "$100,000")
    scenario = custom_demo_scenario_from_env()
    assert scenario is not None
    assert scenario.key == CUSTOM_DEMO_SCENARIO_KEY
    assert scenario.initial_value == 100_000.0
    assert [asset.symbol for asset in scenario.assets] == ["BDMIX", "AQMIX", "BPLSX"]
    assert sum(asset.initial_weight for asset in scenario.assets) == pytest.approx(1.0)
    assert not scenario.uses_bundled_prices_only
    assert "Tiingo" in scenario.source_label
    assert "cached locally" in scenario.source_label

    monkeypatch.setenv("PORTFOLIO_CUSTOM_DEMO_ALLOCATION", "VTI:0.5,SPY:0.5")
    monkeypatch.delenv("PORTFOLIO_CUSTOM_DEMO_INITIAL_VALUE")
    bundled_only = custom_demo_scenario_from_env()
    assert bundled_only is not None
    assert bundled_only.uses_bundled_prices_only
    assert bundled_only.initial_value == HISTORICAL_DEMO_INITIAL_VALUE

    monkeypatch.setenv("PORTFOLIO_CUSTOM_DEMO_ALLOCATION", "VTI:0.5,SPY:0.4")
    with pytest.raises(ValueError, match="sum to one"):
        custom_demo_scenario_from_env()
    monkeypatch.setenv("PORTFOLIO_CUSTOM_DEMO_ALLOCATION", "VTI 0.5")
    with pytest.raises(ValueError, match="SYMBOL:WEIGHT"):
        custom_demo_scenario_from_env()


def test_custom_demo_sync_fails_visibly_without_a_market_data_key(tmp_path, monkeypatch) -> None:
    from app import historical_demo as module

    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    custom = module.HistoricalDemoScenario(
        key="custom_allocation_v1",
        portfolio_name="Demo custom allocation",
        assets=(module.HistoricalDemoAsset("ZZZZX", "ZZZZX", "ZZZZX", "Mutual Fund", 1.0),),
        initial_value=100_000.0,
    )
    monkeypatch.setattr(module, "HISTORICAL_DEMO_SCENARIOS", (*HISTORICAL_DEMO_SCENARIOS, custom))
    repository = PortfolioRepository(tmp_path / "custom.sqlite3")
    repository.ensure_schema()

    result = sync_historical_demo_cache(repository)

    assert result.status == "failed"
    assert result.issue_code == "custom_demo_history_unavailable"
    assert result.failed_assets == 1
    assert "ZZZZX" in result.detail
    assert load_historical_demo(repository, PRIMARY_HISTORICAL_DEMO_SCENARIO) is not None
    assert load_historical_demo(repository, custom) is None
