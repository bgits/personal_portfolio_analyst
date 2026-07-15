import numpy as np
import pytest
from portfolio_analyst.analysis.risk import build_proxy_risk_model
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
