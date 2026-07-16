from datetime import date, timedelta

import numpy as np
import pytest
from portfolio_analyst.analysis.black_litterman import (
    analyze_black_litterman,
    black_litterman_posterior,
)
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    BlackLittermanRequest,
    BlackLittermanView,
    Holding,
    SecurityPriceSeries,
)
from pydantic import ValidationError


def price_series(
    symbol: str,
    *,
    phase: float,
    snapshot_date: date = date(2026, 7, 13),
) -> SecurityPriceSeries:
    dates = [snapshot_date - timedelta(days=799 - index) for index in range(800)]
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


def holdings() -> list[Holding]:
    return [
        Holding(symbol="ONE", name="One", quantity=1, market_value=70, security_type="Stock"),
        Holding(symbol="TWO", name="Two", quantity=1, market_value=30, security_type="ETF"),
    ]


def test_higher_confidence_moves_posterior_closer_to_the_absolute_view() -> None:
    covariance = np.array([[0.04, 0.01], [0.01, 0.03]])
    prior = np.array([0.04, 0.04])
    view = np.array([0.16])

    lower, _ = black_litterman_posterior(
        covariance,
        prior,
        np.array([0]),
        view,
        np.array([0.40]),
    )
    higher, _ = black_litterman_posterior(
        covariance,
        prior,
        np.array([0]),
        view,
        np.array([0.90]),
    )

    assert abs(higher[0] - view[0]) < abs(lower[0] - view[0])
    assert higher[1] > prior[1]


def test_black_litterman_analysis_returns_a_capped_long_only_target() -> None:
    snapshot_date = date(2026, 7, 13)
    request = BlackLittermanRequest(
        views=[
            BlackLittermanView(symbol="ONE", expected_return=0.18, confidence=0.80),
            BlackLittermanView(symbol="TWO", expected_return=0.08, confidence=0.55),
        ]
    )

    result = analyze_black_litterman(
        holdings(),
        [price_series("ONE", phase=0), price_series("TWO", phase=1.7)],
        snapshot_date,
        request,
    )

    assert result.available is True
    assert result.gate == "ready"
    assert result.view_count == 2
    assert result.model == "historical_shrinkage_v1"
    assert result.observations == 799
    assert result.weight_cap == pytest.approx(0.55)
    assert sum(row.target_weight for row in result.allocations) == pytest.approx(1)
    assert all(
        0 <= row.target_weight <= (result.weight_cap or 0) + 1e-7 for row in result.allocations
    )
    assert result.posterior_expected_return is not None
    assert result.modeled_volatility is not None
    assert result.sharpe_ratio is not None
    assert result.turnover > 0
    assert result.modeled_value == pytest.approx(100)
    assert {row.symbol for row in result.allocations} == {"ONE", "TWO"}
    assert all(row.prior_return == pytest.approx(0.04) for row in result.allocations)
    assert result.frontier is not None
    assert result.frontier.available is True
    assert result.frontier.model == "black_litterman_v1"
    assert result.frontier.return_methodology.startswith("Black-Litterman posterior")
    assert len(result.frontier.points) == 15
    assert len(result.frontier.feasible_portfolios) == 100
    assert {portfolio.method for portfolio in result.frontier.portfolios} == {
        "current",
        "minimum_variance",
        "maximum_sharpe",
        "risk_parity",
    }
    adjusted_maximum_sharpe = next(
        portfolio
        for portfolio in result.frontier.portfolios
        if portfolio.method == "maximum_sharpe"
    )
    assert adjusted_maximum_sharpe.annual_return == pytest.approx(result.posterior_expected_return)
    assert adjusted_maximum_sharpe.modeled_volatility == pytest.approx(result.modeled_volatility)


def test_black_litterman_keeps_unviewed_assets_in_the_posterior_universe() -> None:
    snapshot_date = date(2026, 7, 13)
    result = analyze_black_litterman(
        holdings(),
        [price_series("ONE", phase=0), price_series("TWO", phase=1.7)],
        snapshot_date,
        BlackLittermanRequest(
            views=[BlackLittermanView(symbol="ONE", expected_return=0.18, confidence=0.75)]
        ),
    )

    unviewed = next(row for row in result.allocations if row.symbol == "TWO")
    assert unviewed.view_return is None
    assert unviewed.confidence is None
    assert unviewed.posterior_return != pytest.approx(unviewed.prior_return)


def test_black_litterman_rejects_unknown_and_duplicate_view_symbols() -> None:
    with pytest.raises(ValidationError, match="must be unique"):
        BlackLittermanRequest(
            views=[
                BlackLittermanView(symbol="ONE", expected_return=0.10),
                BlackLittermanView(symbol="one", expected_return=0.12),
            ]
        )

    with pytest.raises(ValueError, match="UNKNOWN"):
        analyze_black_litterman(
            holdings(),
            [price_series("ONE", phase=0), price_series("TWO", phase=1.7)],
            date(2026, 7, 13),
            BlackLittermanRequest(
                views=[BlackLittermanView(symbol="UNKNOWN", expected_return=0.15)]
            ),
        )


def test_black_litterman_is_gated_without_historical_covariance() -> None:
    result = analyze_black_litterman(
        holdings(),
        [],
        date(2026, 7, 13),
        BlackLittermanRequest(views=[BlackLittermanView(symbol="ONE", expected_return=0.15)]),
    )

    assert result.available is False
    assert result.gate == "missing_historical_returns"
    assert result.frontier is None
    assert result.allocations == []
