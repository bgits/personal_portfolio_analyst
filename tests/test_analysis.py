from datetime import UTC, date, datetime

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
from portfolio_analyst.types import HistoryPeriod, Holding, PortfolioRecord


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
