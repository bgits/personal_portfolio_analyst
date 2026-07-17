from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from portfolio_analyst.analysis.engine import build_dashboard
from portfolio_analyst.analysis.optimization import (
    equal_risk_contribution,
    hierarchical_risk_parity,
    minimum_variance,
    transition_path,
)
from portfolio_analyst.analysis.performance import calculate_performance
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    HistoryPeriod,
    Holding,
    PortfolioRecord,
    SecurityPriceSeries,
)


def holdings() -> list[Holding]:
    return [
        Holding(symbol="ONE", name="One", quantity=1, market_value=70, security_type="Stock"),
        Holding(symbol="TWO", name="Two", quantity=1, market_value=30, security_type="ETF"),
    ]


def record() -> PortfolioRecord:
    return PortfolioRecord(
        id="test",
        name="Test account",
        source_label="Unit test",
        snapshot_date=date(2026, 7, 13),
        created_at=datetime.now(UTC),
    )


@pytest.mark.parametrize(
    "optimizer", [minimum_variance, equal_risk_contribution, hierarchical_risk_parity]
)
def test_optimizers_return_long_only_normalized_weights(optimizer) -> None:
    covariance = np.array([[0.16, 0.015], [0.015, 0.04]])

    weights, success, message = optimizer(covariance)

    assert success, message
    assert weights.sum() == pytest.approx(1.0)
    assert np.all(weights >= 0)


def test_transition_path_respects_one_way_turnover_cap() -> None:
    current = np.array([0.9, 0.1])
    destination = np.array([0.1, 0.9])

    target = transition_path(current, destination, turnover_cap=0.27)

    assert 0.5 * np.abs(target - current).sum() == pytest.approx(0.27)


def test_dashboard_without_history_exposes_snapshot_but_not_performance() -> None:
    dashboard = build_dashboard(record(), holdings(), [], [])

    assert dashboard.concentration.total_value == 100
    assert dashboard.risk.available is True
    assert dashboard.performance.available is False
    assert dashboard.tear_sheet.available is False
    assert (
        next(
            capability for capability in dashboard.capabilities if capability.key == "tear_sheet"
        ).available
        is False
    )
    assert all(result.turnover <= 0.270001 for result in dashboard.optimizations)
    assert all(result.solver_success for result in dashboard.optimizations)
    assert dashboard.efficient_frontier.available is False
    assert dashboard.efficient_frontier.gate == "missing_historical_returns"
    assert dashboard.efficient_frontier.points == []
    assert dashboard.efficient_frontier.portfolios == []


def test_dashboard_rejects_case_insensitive_duplicate_holding_identity() -> None:
    duplicated = [
        Holding(symbol="AAA", name="Alpha", quantity=1, market_value=60),
        Holding(symbol="aaa", name="Duplicate alpha", quantity=1, market_value=40),
    ]

    with pytest.raises(ValueError, match="duplicate holding symbols"):
        build_dashboard(record(), duplicated, [], [])


def test_dashboard_uses_historical_covariance_for_risk_and_optimizers() -> None:
    dates = [record().snapshot_date - timedelta(days=799 - index) for index in range(800)]

    def prices(symbol: str, phase: float) -> SecurityPriceSeries:
        value = 100.0
        points = []
        for index, price_date in enumerate(dates):
            value *= 1 + 0.0004 + 0.002 * np.sin(index / 9 + phase)
            points.append(BenchmarkPricePoint(price_date=price_date, adjusted_close=value))
        return SecurityPriceSeries(
            symbol=symbol,
            provider_symbol=symbol,
            provider="tiingo",
            points=points,
        )

    dashboard = build_dashboard(
        record(),
        [
            *holdings(),
            Holding(
                symbol="CASH",
                name="Cash",
                quantity=1,
                market_value=10,
                security_type="Cash",
            ),
        ],
        [],
        [],
        security_prices=[prices("ONE", 0), prices("TWO", 1.7)],
    )

    assert dashboard.risk.model == "historical_shrinkage_v1"
    assert dashboard.risk.evidence.status == "historical_adjusted_returns"
    assert dashboard.risk.evidence.provider == "tiingo"
    assert dashboard.risk.evidence.estimator == "Ledoit-Wolf shrinkage"
    assert dashboard.risk.evidence.security_return_observations == 799
    assert dashboard.risk.evidence.shrinkage is not None
    assert dashboard.risk.evidence.history_exceptions == []
    assert dashboard.risk.coverage == pytest.approx(100 / 110)
    assert dashboard.risk.matrix is not None
    assert dashboard.risk.matrix.symbols == ["ONE", "TWO"]
    assert all(len(result.target_weights) == 2 for result in dashboard.optimizations)
    frontier = dashboard.efficient_frontier
    assert frontier.available is True
    assert frontier.gate == "ready"
    assert frontier.model == "historical_shrinkage_v1"
    assert frontier.observations == 799
    assert frontier.risk_free_rate == pytest.approx(0.04)
    assert frontier.weight_cap == pytest.approx(0.55)
    assert len(frontier.points) == 41
    assert [portfolio.method for portfolio in frontier.portfolios] == [
        "current",
        "minimum_variance",
        "maximum_sharpe",
        "risk_parity",
    ]
    assert len(frontier.feasible_portfolios) == 160
    assert all(point.kind == "frontier" for point in frontier.points)
    assert all(point.kind == "feasible" for point in frontier.feasible_portfolios)
    assert frontier.symbols == ["ONE", "TWO"]
    assert frontier.current_weights == pytest.approx([0.7, 0.3])
    assert frontier.modeled_value == pytest.approx(100)
    assert all(len(point.weights) == 2 for point in frontier.points)
    assert all(len(point.weights) == 2 for point in frontier.feasible_portfolios)
    assert all(portfolio.solver_success for portfolio in frontier.portfolios)
    current, minimum, maximum_sharpe, risk_parity = frontier.portfolios
    assert current.turnover == 0
    assert minimum.modeled_volatility == pytest.approx(frontier.points[0].volatility)
    assert maximum_sharpe.sharpe_ratio is not None
    assert maximum_sharpe.sharpe_ratio + 1e-7 >= max(
        point.sharpe_ratio for point in frontier.points if point.sharpe_ratio is not None
    )
    assert risk_parity.turnover > 0
    assert all(
        target.target_weight <= (frontier.weight_cap or 0) + 1e-7
        for portfolio in frontier.portfolios[1:]
        for target in portfolio.target_weights
    )
    cash = next(item for item in dashboard.holdings if item.symbol == "CASH")
    assert cash.risk_contribution is None
    assert any(item.symbol == "CASH" for item in dashboard.risk.evidence.exclusions)


def test_dashboard_discloses_a_material_near_history_exception() -> None:
    dates = [record().snapshot_date - timedelta(days=799 - index) for index in range(800)]

    def prices(symbol: str, price_dates: list[date], phase: float) -> SecurityPriceSeries:
        value = 100.0
        points = []
        for index, price_date in enumerate(price_dates):
            value *= 1 + 0.0004 + 0.002 * np.sin(index / 9 + phase)
            points.append(BenchmarkPricePoint(price_date=price_date, adjusted_close=value))
        return SecurityPriceSeries(
            symbol=symbol,
            provider_symbol=symbol,
            provider="tiingo",
            points=points,
        )

    dashboard = build_dashboard(
        record(),
        [
            Holding(symbol="CORE-A", name="Core A", quantity=1, market_value=45),
            Holding(symbol="NEAR", name="Near", quantity=1, market_value=30),
            Holding(symbol="CORE-B", name="Core B", quantity=1, market_value=25),
        ],
        [],
        [],
        security_prices=[
            prices("CORE-A", dates, 0),
            prices("CORE-B", dates, 1.7),
            prices("NEAR", dates[-728:], 3.1),
        ],
    )

    assert dashboard.risk.model == "historical_shrinkage_v1"
    assert dashboard.risk.coverage == pytest.approx(1)
    assert dashboard.risk.evidence.security_return_observations == 727
    assert [item.symbol for item in dashboard.risk.evidence.history_exceptions] == ["NEAR"]
    assert "Material near-history exception: NEAR" in dashboard.risk.detail
    assert dashboard.efficient_frontier.available is True
    assert dashboard.efficient_frontier.symbols == ["CORE-A", "NEAR", "CORE-B"]


def test_risk_interpretation_uses_modeled_capital_share_with_partial_coverage() -> None:
    dashboard = build_dashboard(
        record(),
        [
            Holding(
                symbol="ONE",
                name="One",
                quantity=1,
                market_value=60,
                security_type="Stock",
            ),
            Holding(
                symbol="TWO",
                name="Two",
                quantity=1,
                market_value=30,
                security_type="ETF",
            ),
            Holding(
                symbol="OTHER",
                name="Unsupported",
                quantity=1,
                market_value=10,
                security_type="Other",
                supported=False,
                exclusion_reason="Unsupported fixture",
            ),
        ],
        [],
        [],
    )
    metrics = {holding.symbol: holding for holding in dashboard.holdings}

    assert dashboard.risk.coverage == pytest.approx(0.9)
    assert dashboard.risk.evidence.status == "assumption_based_proxy"
    assert dashboard.risk.evidence.confidence == "low"
    assert dashboard.risk.evidence.security_return_observations == 0
    assert dashboard.risk.matrix is not None
    assert dashboard.risk.matrix.symbols == ["ONE", "TWO"]
    np.testing.assert_allclose(dashboard.risk.matrix.correlation, [[1.0, 0.25], [0.25, 1.0]])
    np.testing.assert_allclose(dashboard.risk.matrix.covariance, [[0.16, 0.022], [0.022, 0.0484]])
    assert dashboard.risk.matrix.total_modeled_assets == 2
    assert dashboard.risk.matrix.default_display_asset_count == 2
    assert dashboard.risk.matrix.default_displayed_modeled_value_share == pytest.approx(1.0)
    assert metrics["ONE"].weight == pytest.approx(0.6)
    assert metrics["ONE"].modeled_capital_share == pytest.approx(2 / 3)
    assert metrics["TWO"].weight == pytest.approx(0.3)
    assert metrics["TWO"].modeled_capital_share == pytest.approx(1 / 3)
    assert sum(metric.risk_share_delta or 0.0 for metric in metrics.values()) == pytest.approx(0.0)
    assert metrics["OTHER"].volatility is None
    assert metrics["OTHER"].risk_contribution is None
    assert metrics["OTHER"].modeled_capital_share is None
    assert metrics["OTHER"].risk_share_delta is None
    assert metrics["OTHER"].weighted_average_correlation is None
    assert dashboard.risk.largest_contributor_symbol == "ONE"
    assert dashboard.risk.largest_contributor_share == pytest.approx(
        metrics["ONE"].risk_contribution
    )
    assert dashboard.risk.largest_contributor_delta == pytest.approx(
        metrics["ONE"].risk_share_delta
    )

    scenarios = {scenario.key: scenario for scenario in dashboard.risk.stress_scenarios}
    largest = scenarios["largest_position_down_30"]
    assert largest.affected_symbols == ["ONE"]
    assert largest.affected_weight == pytest.approx(0.6)
    assert largest.portfolio_impact == pytest.approx(-0.18)
    assert largest.value_impact == pytest.approx(-18)
    assert largest.ending_value == pytest.approx(82)
    assert scenarios["top_three_down_20"].label == "Top 2 modeled non-cash positions down 20%"
    broad = scenarios["modeled_non_cash_down_15"]
    assert broad.affected_weight == pytest.approx(0.9)
    assert broad.portfolio_impact == pytest.approx(-0.135)
    assert broad.value_impact == pytest.approx(-13.5)
    assert broad.ending_value == pytest.approx(86.5)
    assert all(scenario.kind == "instantaneous_shock" for scenario in scenarios.values())
    assert all(
        "not a forecast, probability, or trade instruction" in scenario.detail
        for scenario in scenarios.values()
    )


def test_risk_is_explicitly_unavailable_with_only_one_modeled_holding() -> None:
    dashboard = build_dashboard(
        record(),
        [
            Holding(symbol="ONE", name="One", quantity=1, market_value=70),
            Holding(
                symbol="OTHER",
                name="Unsupported",
                quantity=1,
                market_value=30,
                supported=False,
                exclusion_reason="Unsupported fixture",
            ),
        ],
        [],
        [],
    )

    assert dashboard.risk.available is False
    assert dashboard.risk.coverage == pytest.approx(0.7)
    assert dashboard.risk.evidence.status == "unavailable"
    assert dashboard.risk.evidence.confidence is None
    assert dashboard.risk.modeled_volatility is None
    assert dashboard.risk.effective_risk_contributors is None
    assert dashboard.risk.largest_contributor_symbol is None
    assert dashboard.risk.largest_contributor_share is None
    assert dashboard.risk.largest_contributor_delta is None
    assert dashboard.risk.diversification_benefit is None
    assert dashboard.risk.matrix is None
    assert dashboard.risk.stress_scenarios == []
    assert dashboard.optimizations == []
    assert all(holding.volatility is None for holding in dashboard.holdings)
    assert all(holding.risk_contribution is None for holding in dashboard.holdings)
    assert all(holding.modeled_capital_share is None for holding in dashboard.holdings)
    assert all(holding.risk_share_delta is None for holding in dashboard.holdings)
    assert all(holding.weighted_average_correlation is None for holding in dashboard.holdings)


def test_matrix_display_cap_does_not_truncate_risk_or_optimizer_calculations() -> None:
    modeled_holdings = [
        Holding(
            symbol=f"ASSET-{index:02d}",
            name=f"Asset {index}",
            quantity=1,
            market_value=float(index),
            security_type="Stock" if index % 2 else "ETF",
        )
        for index in range(1, 23)
    ]

    dashboard = build_dashboard(record(), modeled_holdings, [], [])

    assert dashboard.risk.matrix is not None
    assert len(dashboard.risk.matrix.symbols) == 20
    assert dashboard.risk.matrix.total_modeled_assets == 22
    assert dashboard.risk.matrix.default_display_asset_count == 20
    modeled_metrics = [
        holding for holding in dashboard.holdings if holding.risk_contribution is not None
    ]
    assert len(modeled_metrics) == 22
    assert sum(holding.risk_contribution or 0.0 for holding in modeled_metrics) == pytest.approx(
        1.0
    )
    assert all(len(result.target_weights) == 22 for result in dashboard.optimizations)
    broad_scenario = next(
        scenario
        for scenario in dashboard.risk.stress_scenarios
        if scenario.key == "modeled_non_cash_down_15"
    )
    assert len(broad_scenario.affected_symbols) == 22


def test_cash_only_proxy_exposes_risk_without_non_cash_stress_scenarios() -> None:
    dashboard = build_dashboard(
        record(),
        [
            Holding(
                symbol="CASH-A",
                name="Cash A",
                quantity=1,
                market_value=60,
                security_type="Cash",
            ),
            Holding(
                symbol="CASH-B",
                name="Cash B",
                quantity=1,
                market_value=40,
                security_type="cash",
            ),
        ],
        [],
        [],
    )

    assert dashboard.risk.available is True
    assert dashboard.risk.coverage == pytest.approx(1.0)
    assert dashboard.risk.stress_scenarios == []


def test_modified_dietz_is_explicitly_an_estimate() -> None:
    periods = [
        HistoryPeriod(
            period_end=date(2026, 1, 31),
            beginning_value=100,
            ending_value=115,
            contributions=10,
        ),
        HistoryPeriod(
            period_end=date(2026, 2, 28),
            beginning_value=115,
            ending_value=120,
        ),
    ]

    result = calculate_performance(periods, has_blocking_issue=False)

    assert result.available is True
    assert result.methodology == "Modified Dietz estimate"
    assert "not an exact time-weighted return" in result.detail
    assert result.periods == 2


def test_blocking_history_issue_suppresses_performance() -> None:
    period = HistoryPeriod(period_end=date(2026, 1, 31), beginning_value=100, ending_value=110)

    result = calculate_performance([period], has_blocking_issue=True)

    assert result.available is False
    assert result.cumulative_return is None
