from datetime import date, timedelta

import numpy as np
import pytest
from portfolio_analyst.analysis.black_litterman import analyze_black_litterman
from portfolio_analyst.analysis.engine import build_dashboard
from portfolio_analyst.analysis.risk import (
    build_historical_risk_model,
    extend_historical_model_with_candidates,
)
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    BlackLittermanRequest,
    BlackLittermanView,
    Holding,
    PortfolioRecord,
    SecurityPriceSeries,
)

SNAPSHOT = date(2026, 7, 13)


def record() -> PortfolioRecord:
    return PortfolioRecord(
        id="candidates",
        name="Candidate fixture",
        source_label="Synthetic fixture",
        snapshot_date=SNAPSHOT,
        created_at=SNAPSHOT,
    )


def holdings() -> list[Holding]:
    return [
        Holding(symbol="ONE", name="One", quantity=1, market_value=70, security_type="Stock"),
        Holding(symbol="TWO", name="Two", quantity=1, market_value=30, security_type="ETF"),
    ]


def prices(symbol: str, phase: float, *, drop_dates: int = 0) -> SecurityPriceSeries:
    dates = [SNAPSHOT - timedelta(days=799 - index) for index in range(800)]
    random = np.random.default_rng(int(phase * 1000) + 7)
    value = 100.0
    points = []
    for index, price_date in enumerate(dates):
        value *= 1 + 0.0004 + 0.002 * np.sin(index / 9 + phase) + random.normal(0, 0.006)
        points.append(BenchmarkPricePoint(price_date=price_date, adjusted_close=value))
    if drop_dates:
        points = points[:100] + points[100 + drop_dates :]
    return SecurityPriceSeries(
        symbol=symbol, provider_symbol=symbol, provider="tiingo", points=points
    )


def test_no_candidates_leaves_the_dashboard_identical() -> None:
    base = build_dashboard(
        record(), holdings(), [], [], security_prices=[prices("ONE", 0), prices("TWO", 1.7)]
    )
    same = build_dashboard(
        record(),
        holdings(),
        [],
        [],
        security_prices=[prices("ONE", 0), prices("TWO", 1.7)],
        candidate_prices=[],
    )
    assert same.model_dump(exclude={"generated_at"}) == base.model_dump(exclude={"generated_at"})
    assert base.efficient_frontier.candidate_symbols == []


def test_candidates_widen_the_frontier_without_touching_the_risk_model() -> None:
    series = [prices("ONE", 0), prices("TWO", 1.7)]
    base = build_dashboard(record(), holdings(), [], [], security_prices=series)
    extended = build_dashboard(
        record(),
        holdings(),
        [],
        [],
        security_prices=series,
        candidate_prices=[prices("NEW", 3.1), prices("ALT", 0.4)],
    )

    assert extended.risk.model_dump() == base.risk.model_dump()
    assert [item.model_dump() for item in extended.optimizations] == [
        item.model_dump() for item in base.optimizations
    ]
    frontier = extended.efficient_frontier
    assert frontier.available is True
    assert frontier.symbols == ["ONE", "TWO", "ALT", "NEW"]
    assert frontier.candidate_symbols == ["ALT", "NEW"]
    assert frontier.candidate_exclusions == []
    assert frontier.current_weights == pytest.approx([0.7, 0.3, 0.0, 0.0])
    assert frontier.modeled_value == pytest.approx(base.efficient_frontier.modeled_value)
    current = next(item for item in frontier.portfolios if item.method == "current")
    base_current = next(
        item for item in base.efficient_frontier.portfolios if item.method == "current"
    )
    assert current.annual_return == pytest.approx(base_current.annual_return)
    assert current.turnover == 0
    assert all(len(point.weights) == 4 for point in frontier.points)
    assert any(point.weights[2] > 0.01 or point.weights[3] > 0.01 for point in frontier.points)
    assert "candidate assets" in frontier.detail
    assert "zero current weight" in frontier.detail


def test_candidates_are_excluded_visibly_when_they_cannot_share_the_window() -> None:
    series = [prices("ONE", 0), prices("TWO", 1.7)]
    historical = build_historical_risk_model(holdings(), series, SNAPSHOT)
    extension = extend_historical_model_with_candidates(
        historical,
        [prices("GAP", 2.0, drop_dates=5), prices("ONE", 0), prices("OK", 2.5)],
    )

    assert extension is not None
    assert extension.candidate_symbols == ["OK"]
    assert [item.symbol for item in extension.exclusions] == ["GAP", "ONE"]
    assert "Missing 5 of 800 shared price dates" in extension.exclusions[0].reason
    assert "Already part of the modeled holdings" in extension.exclusions[1].reason
    assert extension.model.symbols == ["ONE", "TWO", "OK"]
    assert extension.model.weights == pytest.approx([0.7, 0.3, 0.0])


def test_candidate_extension_needs_a_historical_model() -> None:
    historical = build_historical_risk_model(holdings(), [], SNAPSHOT)
    assert historical.model is None
    assert extend_historical_model_with_candidates(historical, [prices("OK", 2.5)]) is None


def test_black_litterman_accepts_views_on_candidate_assets() -> None:
    series = [prices("ONE", 0), prices("TWO", 1.7)]
    request = BlackLittermanRequest(
        views=[BlackLittermanView(symbol="NEW", expected_return=0.25, confidence=0.9)]
    )
    with pytest.raises(ValueError, match="historically modeled symbols"):
        analyze_black_litterman(holdings(), series, SNAPSHOT, request)

    result = analyze_black_litterman(
        holdings(),
        series,
        SNAPSHOT,
        request,
        candidate_prices=[prices("NEW", 3.1)],
    )

    assert result.available is True
    assert result.frontier is not None
    assert result.frontier.symbols == ["ONE", "TWO", "NEW"]
    assert result.frontier.candidate_symbols == ["NEW"]
    assert result.frontier.current_weights == pytest.approx([0.7, 0.3, 0.0])
    row = next(item for item in result.allocations if item.symbol == "NEW")
    assert row.current_weight == 0
    assert row.view_return == pytest.approx(0.25)
    assert row.target_weight > 0.1
    assert result.modeled_value == pytest.approx(100)


def test_a_candidate_that_breaks_the_solver_is_dropped_with_a_visible_reason() -> None:
    series = [prices("ONE", 0), prices("TWO", 1.7)]
    base = build_dashboard(record(), holdings(), [], [], security_prices=series)
    # A candidate that exactly duplicates a holding's path makes the covariance singular.
    duplicate = prices("ONE", 0).model_copy(update={"symbol": "DUP", "provider_symbol": "DUP"})
    extended = build_dashboard(
        record(),
        holdings(),
        [],
        [],
        security_prices=series,
        candidate_prices=[duplicate],
    )

    frontier = extended.efficient_frontier
    assert frontier.symbols == base.efficient_frontier.symbols
    assert frontier.candidate_symbols == [] or frontier.candidate_symbols == ["DUP"]
    if not frontier.candidate_symbols:
        assert [item.symbol for item in frontier.candidate_exclusions] == ["DUP"]
        assert "solver" in frontier.candidate_exclusions[0].reason
