from datetime import date, timedelta

import numpy as np
import pytest
from portfolio_analyst.analysis.risk import (
    build_historical_risk_model,
    build_proxy_risk_model,
    project_risk_matrix,
)
from portfolio_analyst.types import BenchmarkPricePoint, Holding, SecurityPriceSeries


def test_proxy_risk_model_exposes_interpretation_inputs() -> None:
    model = build_proxy_risk_model(
        [
            Holding(
                symbol="ONE",
                name="One",
                quantity=1,
                market_value=70,
                security_type="Stock",
            ),
            Holding(
                symbol="TWO",
                name="Two",
                quantity=1,
                market_value=30,
                security_type="ETF",
            ),
        ]
    )

    expected_variance = float(model.weights @ model.covariance @ model.weights)
    weighted_input_volatility = float(model.weights @ model.volatility)

    assert model.weights == pytest.approx([0.7, 0.3])
    np.testing.assert_allclose(model.correlation, [[1.0, 0.25], [0.25, 1.0]])
    assert model.weighted_average_correlation == pytest.approx([0.25, 0.25])
    assert model.risk_contribution.sum() == pytest.approx(1.0)
    assert (model.risk_contribution - model.weights).sum() == pytest.approx(0.0)
    assert model.portfolio_volatility == pytest.approx(np.sqrt(expected_variance))
    assert 1.0 - model.portfolio_volatility / weighted_input_volatility == pytest.approx(
        0.12338, abs=1e-5
    )


def test_same_security_type_correlation_is_case_and_whitespace_insensitive() -> None:
    model = build_proxy_risk_model(
        [
            Holding(
                symbol="ONE",
                name="One",
                quantity=1,
                market_value=50,
                security_type=" Stock ",
            ),
            Holding(
                symbol="TWO",
                name="Two",
                quantity=1,
                market_value=50,
                security_type="stock",
            ),
        ]
    )

    assert model.correlation[0, 1] == pytest.approx(0.35)
    assert model.correlation[1, 0] == pytest.approx(0.35)


def test_risk_matrix_projects_largest_modeled_assets_without_changing_model() -> None:
    holdings = [
        Holding(
            symbol=f"ASSET-{index:02d}",
            name=f"Asset {index}",
            quantity=1,
            market_value=float(index),
            security_type="Stock" if index % 2 else "ETF",
        )
        for index in range(1, 23)
    ]
    model = build_proxy_risk_model(holdings)

    projection = project_risk_matrix(model)

    assert projection.total_modeled_assets == 22
    assert len(projection.symbols) == 20
    assert projection.symbols[:3] == ["ASSET-22", "ASSET-21", "ASSET-20"]
    assert projection.symbols[-1] == "ASSET-03"
    assert projection.default_display_asset_count == 20
    assert projection.default_displayed_modeled_value_share == pytest.approx(
        sum(range(3, 23)) / sum(range(1, 23))
    )
    correlation = np.asarray(projection.correlation)
    covariance = np.asarray(projection.covariance)
    assert correlation.shape == (20, 20)
    assert covariance.shape == (20, 20)
    np.testing.assert_allclose(correlation, correlation.T)
    np.testing.assert_allclose(covariance, covariance.T)
    np.testing.assert_allclose(np.diag(correlation), np.ones(20))
    np.testing.assert_allclose(np.diag(covariance), np.square(model.volatility[::-1][:20]))
    assert len(model.symbols) == 22

    full_projection = project_risk_matrix(model, include_all=True)
    assert len(full_projection.symbols) == 22
    assert full_projection.symbols[-1] == "ASSET-01"
    assert np.asarray(full_projection.correlation).shape == (22, 22)
    assert np.asarray(full_projection.covariance).shape == (22, 22)
    assert full_projection.default_display_asset_count == 20
    assert full_projection.default_displayed_modeled_value_share == pytest.approx(
        projection.default_displayed_modeled_value_share
    )


def test_risk_matrix_rejects_non_positive_asset_limit() -> None:
    model = build_proxy_risk_model(
        [
            Holding(symbol="ONE", name="One", quantity=1, market_value=60),
            Holding(symbol="TWO", name="Two", quantity=1, market_value=40),
        ]
    )

    with pytest.raises(ValueError, match="must be positive"):
        project_risk_matrix(model, asset_limit=0)


def test_historical_risk_uses_exact_shared_adjusted_returns_and_shrinkage() -> None:
    start = date(2025, 1, 1)
    dates = [start + timedelta(days=index) for index in range(800)]

    def series(symbol: str, drift: float, wave: float) -> SecurityPriceSeries:
        price = 100.0
        points = []
        for index, price_date in enumerate(dates):
            price *= 1.0 + drift + wave * np.sin(index / 11)
            points.append(BenchmarkPricePoint(price_date=price_date, adjusted_close=price))
        return SecurityPriceSeries(
            symbol=symbol,
            provider_symbol=symbol,
            provider="tiingo",
            points=points,
        )

    result = build_historical_risk_model(
        [
            Holding(symbol="AAA", name="A", quantity=1, market_value=60),
            Holding(symbol="BBB", name="B", quantity=1, market_value=30),
            Holding(
                symbol="CASH",
                name="Cash",
                quantity=1,
                market_value=10,
                security_type="Cash",
            ),
        ],
        [series("AAA", 0.0005, 0.002), series("BBB", 0.0003, -0.0015)],
        dates[-1],
    )

    assert result.model is not None
    assert result.return_observations is not None
    assert result.return_observations.shape == (799, 2)
    assert result.observations == 799
    assert result.start_date == dates[1]
    assert result.end_date == dates[-1]
    assert result.shrinkage is not None and 0 <= result.shrinkage <= 1
    assert result.model.symbols == ["AAA", "BBB"]
    assert result.model.weights == pytest.approx([2 / 3, 1 / 3])
    np.testing.assert_allclose(result.model.covariance, result.model.covariance.T)
    assert np.linalg.eigvalsh(result.model.covariance).min() >= -1e-12
    np.testing.assert_allclose(np.diag(result.model.correlation), [1, 1])
    assert result.model.risk_contribution.sum() == pytest.approx(1)
    assert [item.symbol for item in result.exclusions] == ["CASH"]


def test_historical_risk_falls_back_when_two_assets_lack_common_history() -> None:
    as_of = date(2026, 7, 10)
    first_dates = [as_of - timedelta(days=799 - index) for index in range(800)]
    second_dates = [
        first_dates[0] - timedelta(days=57 - index) for index in range(57)
    ] + first_dates[-700:]

    def series(symbol: str, dates: list[date]) -> SecurityPriceSeries:
        return SecurityPriceSeries(
            symbol=symbol,
            provider_symbol=symbol,
            provider="tiingo",
            points=[
                BenchmarkPricePoint(price_date=price_date, adjusted_close=100 + index)
                for index, price_date in enumerate(dates)
            ],
        )

    result = build_historical_risk_model(
        [
            Holding(symbol="AAA", name="A", quantity=1, market_value=60),
            Holding(symbol="BBB", name="B", quantity=1, market_value=40),
        ],
        [series("AAA", first_dates), series("BBB", second_dates)],
        as_of,
        max_asof_gap_days=1_000,
    )

    assert result.model is None
    assert result.return_observations is None
    assert result.failure_reason is not None
    assert any(
        item.symbol == "BBB" and "shared price dates" in item.reason for item in result.exclusions
    )
