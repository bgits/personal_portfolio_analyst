import numpy as np
import pytest
from portfolio_analyst.analysis.optimization import (
    efficient_frontier,
    equal_risk_contribution,
    maximum_sharpe,
    minimum_variance,
    portfolio_sharpe,
    portfolio_volatility,
    position_weight_cap,
    sample_feasible_portfolios,
)


def test_efficient_frontier_is_constrained_and_reconciles_to_inputs() -> None:
    expected_returns = np.asarray([0.08, 0.12, 0.18])
    covariance = np.asarray(
        [
            [0.0225, 0.0040, 0.0060],
            [0.0040, 0.0400, 0.0090],
            [0.0060, 0.0090, 0.0900],
        ]
    )

    frontier, success, message = efficient_frontier(
        expected_returns,
        covariance,
        points=31,
    )

    assert success, message
    assert len(frontier) == 31
    cap = position_weight_cap(3)
    returns = [point.annual_return for point in frontier]
    volatilities = [point.volatility for point in frontier]
    assert returns == sorted(returns)
    assert all(
        later + 1e-8 >= earlier
        for earlier, later in zip(volatilities, volatilities[1:], strict=False)
    )
    for point in frontier:
        assert point.weights.sum() == pytest.approx(1.0)
        assert np.all(point.weights >= -1e-9)
        assert np.all(point.weights <= cap + 1e-7)
        assert point.annual_return == pytest.approx(float(point.weights @ expected_returns))
        assert point.volatility == pytest.approx(portfolio_volatility(point.weights, covariance))
        assert point.sharpe_ratio == pytest.approx(
            portfolio_sharpe(point.weights, expected_returns, covariance)
        )

    minimum_weights, minimum_success, minimum_message = minimum_variance(covariance)
    assert minimum_success, minimum_message
    assert frontier[0].volatility == pytest.approx(
        portfolio_volatility(minimum_weights, covariance),
        abs=1e-6,
    )


def test_maximum_sharpe_is_at_least_as_high_as_sampled_frontier() -> None:
    expected_returns = np.asarray([0.08, 0.12, 0.18])
    covariance = np.asarray(
        [
            [0.0225, 0.0040, 0.0060],
            [0.0040, 0.0400, 0.0090],
            [0.0060, 0.0090, 0.0900],
        ]
    )

    frontier, frontier_success, frontier_message = efficient_frontier(
        expected_returns,
        covariance,
        points=51,
    )
    target, success, message = maximum_sharpe(expected_returns, covariance)

    assert frontier_success, frontier_message
    assert success, message
    target_sharpe = portfolio_sharpe(target, expected_returns, covariance)
    assert target_sharpe is not None
    assert target_sharpe + 1e-7 >= max(
        point.sharpe_ratio for point in frontier if point.sharpe_ratio is not None
    )


def test_maximum_sharpe_is_stable_at_a_capped_corner() -> None:
    expected_returns = np.asarray([0.0809693506296955, 0.6386332366161726, 0.25011312694549953])
    covariance = np.asarray(
        [
            [0.061061404498958936, 0.044492323413606844, 0.029081431837480427],
            [0.044492323413606844, 0.2406146172486744, 0.06918559576503537],
            [0.029081431837480427, 0.06918559576503537, 0.043106256236414446],
        ]
    )

    target, success, message = maximum_sharpe(expected_returns, covariance)

    assert success, message
    assert target.sum() == pytest.approx(1.0)
    assert np.all(target >= 0)
    assert np.all(target <= position_weight_cap(3) + 1e-8)
    assert target == pytest.approx([0.2333333333, 0.3833333333, 0.3833333333], abs=1e-7)


def test_efficient_frontier_rejects_an_undifferentiated_return_axis() -> None:
    frontier, success, message = efficient_frontier(
        np.asarray([0.10, 0.10]),
        np.asarray([[0.04, 0.01], [0.01, 0.09]]),
    )

    assert frontier == []
    assert success is False
    assert "do not span" in message


def test_feasible_portfolio_sample_is_deterministic_capped_and_reconciled() -> None:
    expected_returns = np.asarray([0.08, 0.12, 0.18])
    covariance = np.asarray(
        [
            [0.0225, 0.0040, 0.0060],
            [0.0040, 0.0400, 0.0090],
            [0.0060, 0.0090, 0.0900],
        ]
    )

    first = sample_feasible_portfolios(expected_returns, covariance, count=80)
    second = sample_feasible_portfolios(expected_returns, covariance, count=80)

    assert len(first) == 80
    cap = position_weight_cap(3)
    for left, right in zip(first, second, strict=True):
        np.testing.assert_allclose(left.weights, right.weights)
        assert left.weights.sum() == pytest.approx(1.0)
        assert np.all(left.weights >= 0)
        assert np.all(left.weights <= cap + 1e-10)
        assert left.annual_return == pytest.approx(float(left.weights @ expected_returns))
        assert left.volatility == pytest.approx(portfolio_volatility(left.weights, covariance))
        assert left.sharpe_ratio == pytest.approx(
            portfolio_sharpe(left.weights, expected_returns, covariance)
        )


def test_equal_risk_contribution_respects_the_governed_position_cap() -> None:
    covariance = np.diag([0.0001, 0.04, 0.09, 0.16])

    weights, success, message = equal_risk_contribution(covariance)

    assert success, message
    assert weights.sum() == pytest.approx(1.0)
    assert np.all(weights >= 0)
    assert np.all(weights <= position_weight_cap(4) + 1e-8)
