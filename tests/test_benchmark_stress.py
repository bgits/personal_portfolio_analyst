from datetime import date, timedelta

import pytest
from portfolio_analyst.analysis.benchmark_stress import build_benchmark_stress_analysis
from portfolio_analyst.types import BenchmarkPricePoint, Holding, SecurityPriceSeries

AS_OF = date(2026, 7, 10)


def _weekdays(count: int) -> list[date]:
    current = AS_OF
    dates: list[date] = []
    while len(dates) < count:
        if current.weekday() < 5:
            dates.append(current)
        current -= timedelta(days=1)
    return list(reversed(dates))


def _series(symbol: str, returns: list[float]) -> SecurityPriceSeries:
    dates = _weekdays(len(returns) + 1)
    prices = [100.0]
    for value in returns:
        prices.append(prices[-1] * (1.0 + value))
    return SecurityPriceSeries(
        symbol=symbol,
        provider_symbol=symbol,
        provider="synthetic",
        points=[
            BenchmarkPricePoint(price_date=price_date, adjusted_close=price)
            for price_date, price in zip(dates, prices, strict=True)
        ],
    )


def _holding(
    symbol: str,
    value: float,
    *,
    security_type: str = "Stock",
    supported: bool = True,
) -> Holding:
    return Holding(
        symbol=symbol,
        name=f"{symbol} synthetic holding",
        quantity=value,
        price=1.0,
        market_value=value,
        security_type=security_type,
        supported=supported,
    )


def _benchmark_returns(count: int = 180) -> list[float]:
    return [0.0005 + 0.003 * ((index % 9) - 4) / 4 for index in range(count)]


def _analysis(
    holdings: list[Holding],
    security_prices: list[SecurityPriceSeries],
    benchmark: SecurityPriceSeries | None,
    *,
    shock: float = -0.30,
):
    return build_benchmark_stress_analysis(
        holdings,
        security_prices,
        benchmark,
        AS_OF,
        benchmark_symbol="SPY",
        benchmark_name="Synthetic S&P 500 ETF proxy",
        benchmark_provider="synthetic",
        shock=shock,
    )


def test_current_holdings_beta_stress_reconciles_to_total_portfolio_value() -> None:
    benchmark_returns = _benchmark_returns()
    security_returns = [0.0002 + 1.2 * value for value in benchmark_returns]
    result = _analysis(
        [_holding("AAA", 80), _holding("CASH", 20, security_type="Cash")],
        [_series("AAA", security_returns)],
        _series("SPY", benchmark_returns),
    )

    assert result.available is True
    assert result.gate == "ready"
    assert result.beta_coverage == pytest.approx(1.0)
    assert result.modeled_weight == pytest.approx(0.8)
    assert result.cash_weight == pytest.approx(0.2)
    assert result.unchanged_weight == pytest.approx(0.2)
    assert result.portfolio_beta == pytest.approx(0.96)
    assert result.portfolio_impact == pytest.approx(-0.288)
    assert result.relative_impact == pytest.approx(0.012)
    assert result.value_impact == pytest.approx(-28.8)
    assert result.ending_value == pytest.approx(71.2)
    assert result.minimum_observations == 180
    assert result.drivers[0].beta == pytest.approx(1.2)
    assert result.drivers[0].estimated_return == pytest.approx(-0.36)


def test_partial_coverage_requires_ninety_percent_of_non_cash_value() -> None:
    benchmark_returns = _benchmark_returns()
    security = _series("AAA", [value for value in benchmark_returns])
    benchmark = _series("SPY", benchmark_returns)

    available = _analysis([_holding("AAA", 90), _holding("MISS", 10)], [security], benchmark)
    assert available.available is True
    assert available.gate == "partial_coverage"
    assert available.beta_coverage == pytest.approx(0.9)
    assert available.unchanged_weight == pytest.approx(0.1)
    assert available.exclusions[0].symbol == "MISS"

    unavailable = _analysis(
        [_holding("AAA", 89), _holding("MISS", 11)],
        [security],
        benchmark,
    )
    assert unavailable.available is False
    assert unavailable.gate == "insufficient_coverage"
    assert unavailable.beta_coverage == pytest.approx(0.89)
    assert unavailable.portfolio_impact is None


def test_severe_shock_floors_a_long_holding_loss_at_current_value() -> None:
    benchmark_returns = _benchmark_returns()
    result = _analysis(
        [_holding("LEV", 100)],
        [_series("LEV", [2.0 * value for value in benchmark_returns])],
        _series("SPY", benchmark_returns),
        shock=-0.60,
    )

    assert result.available is True
    assert result.drivers[0].beta == pytest.approx(2.0)
    assert result.drivers[0].estimated_return == -1.0
    assert result.drivers[0].loss_floor_applied is True
    assert result.value_impact == pytest.approx(-100.0)
    assert result.ending_value == 0.0


def test_missing_or_stale_benchmark_returns_an_explicit_unavailable_gate() -> None:
    result = _analysis([_holding("AAA", 100)], [], None)
    assert result.available is False
    assert result.gate == "missing_benchmark"
    assert result.drivers == []
    assert "No cached SPY" in result.detail

    benchmark_returns = _benchmark_returns()
    stale = _series("SPY", benchmark_returns).model_copy(
        update={
            "points": [
                point.model_copy(update={"price_date": point.price_date - timedelta(days=30)})
                for point in _series("SPY", benchmark_returns).points
            ]
        }
    )
    stale_result = _analysis([_holding("AAA", 100)], [], stale)
    assert stale_result.available is False
    assert stale_result.gate == "missing_benchmark"
    assert "not fresh enough" in stale_result.detail


def test_request_bounds_are_enforced_in_analytics() -> None:
    with pytest.raises(ValueError, match="between -60% and -1%"):
        _analysis([_holding("AAA", 100)], [], None, shock=-0.75)
