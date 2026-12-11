from datetime import date
from decimal import Decimal

import pytest
from portfolio_analyst.analysis.constant_exposure import (
    ConstantExposureError,
    apply_constant_exposure,
    financed_period_returns,
    periodic_margin_rate,
)
from portfolio_analyst.types import DailyReturnPoint, DailyReturnSeries


def _series(returns: list[float]) -> DailyReturnSeries:
    points = []
    wealth = 1.0
    for index, value in enumerate([None, *returns]):
        if value is not None:
            wealth *= 1 + value
        points.append(
            DailyReturnPoint(
                valuation_date=date(2024, 1, 1 + index),
                account_value=Decimal(str(round(100 * wealth, 2))),
                external_flow=Decimal("0"),
                daily_return=value,
                cumulative_return=wealth - 1,
                evidence_status="hypothetical_historical",
            )
        )
    return DailyReturnSeries(
        available=True,
        evidence_status="hypothetical_historical",
        methodology="test",
        detail="test.",
        observations=len(points),
        return_observations=len(returns),
        start_date=points[0].valuation_date,
        end_date=points[-1].valuation_date,
        points=points,
    )


def test_unit_exposure_reproduces_the_source_at_any_rate() -> None:
    source = _series([0.01, -0.02, 0.03])
    levered = apply_constant_exposure(
        source, exposure=1.0, annual_margin_rate=0.3, initial_value=100
    )
    assert [p.cumulative_return for p in levered.daily_returns.points] == pytest.approx(
        [p.cumulative_return for p in source.points]
    )
    assert levered.borrowed_share == 0
    assert levered.financing_drag == 0


def test_borrowing_is_charged_only_above_full_exposure() -> None:
    source = _series([0.01, 0.01])
    half = apply_constant_exposure(source, exposure=0.5, annual_margin_rate=0.1, initial_value=100)
    assert half.borrowed_share == 0
    assert half.daily_returns.points[1].daily_return == pytest.approx(0.005)
    double = apply_constant_exposure(
        source, exposure=2.0, annual_margin_rate=0.06, initial_value=100
    )
    expected = 0.02 - periodic_margin_rate(0.06)
    assert double.daily_returns.points[1].daily_return == pytest.approx(expected)
    free = apply_constant_exposure(source, exposure=2.0, annual_margin_rate=0.0, initial_value=100)
    free_end = free.daily_returns.points[-1].cumulative_return
    double_end = double.daily_returns.points[-1].cumulative_return
    assert double.unfinanced_cumulative_return == pytest.approx(free_end)
    assert double.financing_drag == pytest.approx(free_end - double_end)
    assert double.daily_returns.points[-1].account_value == Decimal(
        str(round(100 * (1 + double_end), 2))
    )


def test_wipeout_and_bounds_fail_explicitly() -> None:
    with pytest.raises(ConstantExposureError, match="wiped out"):
        apply_constant_exposure(
            _series([-0.4, 0.1]), exposure=3.0, annual_margin_rate=0.0, initial_value=100
        )
    with pytest.raises(ConstantExposureError, match="Exposure"):
        financed_period_returns([0.01], exposure=3.5, annual_margin_rate=0.0)
    with pytest.raises(ConstantExposureError, match="margin rate"):
        financed_period_returns([0.01], exposure=1.0, annual_margin_rate=0.5)
