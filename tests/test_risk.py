import numpy as np
import pytest
from portfolio_analyst.analysis.risk import build_proxy_risk_model, project_risk_matrix
from portfolio_analyst.types import Holding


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
    assert "ASSET-01" not in projection.symbols
    assert "ASSET-02" not in projection.symbols
    assert projection.displayed_modeled_value_share == pytest.approx(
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


def test_risk_matrix_rejects_non_positive_asset_limit() -> None:
    model = build_proxy_risk_model(
        [
            Holding(symbol="ONE", name="One", quantity=1, market_value=60),
            Holding(symbol="TWO", name="Two", quantity=1, market_value=40),
        ]
    )

    with pytest.raises(ValueError, match="must be positive"):
        project_risk_matrix(model, asset_limit=0)
