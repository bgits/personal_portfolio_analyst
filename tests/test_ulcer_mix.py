from datetime import date, timedelta

import numpy as np
import pytest
from portfolio_analyst.analysis.hypothetical_portfolio import (
    build_quarterly_rebalanced_hypothetical_portfolio,
)
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.analysis.ulcer_mix import (
    UlcerMixError,
    cagr_of_wealth,
    optimize_ulcer_mix,
    price_matrix,
    quarterly_rebalanced_wealth,
    ulcer_index_of_wealth,
)
from portfolio_analyst.types import BenchmarkPricePoint, SecurityPriceSeries


def _dates(count: int, start: date = date(2021, 1, 4)) -> list[date]:
    out: list[date] = []
    current = start
    while len(out) < count:
        if current.weekday() < 5:
            out.append(current)
        current += timedelta(days=1)
    return out


def _series(symbol: str, closes: list[float], dates: list[date]) -> SecurityPriceSeries:
    return SecurityPriceSeries(
        symbol=symbol,
        provider_symbol=symbol,
        provider="test",
        points=[
            BenchmarkPricePoint(price_date=d, adjusted_close=c)
            for d, c in zip(dates, closes, strict=True)
        ],
    )


def _universe(count: int = 700) -> list[SecurityPriceSeries]:
    rng = np.random.default_rng(11)
    dates = _dates(count)
    steady = np.cumprod(1 + rng.normal(0.0004, 0.004, count)) * 100
    wild = np.cumprod(1 + rng.normal(0.0008, 0.02, count)) * 50
    sinking = np.cumprod(1 + rng.normal(-0.0003, 0.01, count)) * 80
    return [
        _series("STEADY", steady.tolist(), dates),
        _series("WILD", wild.tolist(), dates),
        _series("SINK", sinking.tolist(), dates),
    ]


def test_fast_path_matches_the_governed_simulator_and_tear_sheet() -> None:
    prices = _universe()
    weights = {"STEADY": 0.5, "WILD": 0.3, "SINK": 0.2}
    path = build_quarterly_rebalanced_hypothetical_portfolio(prices, weights, initial_value=1000)
    tear = calculate_strategy_tear_sheet(path.daily_returns, None)
    metrics = {m.key: m.value for m in tear.metrics}
    matrix = price_matrix(prices)
    wealth = quarterly_rebalanced_wealth(matrix, np.array([0.5, 0.3, 0.2]))
    assert wealth[-1] - 1.0 == pytest.approx(
        path.daily_returns.points[-1].cumulative_return, abs=1e-9
    )
    assert ulcer_index_of_wealth(wealth) == pytest.approx(metrics["ulcer_index"], abs=1e-9)
    assert cagr_of_wealth(wealth, matrix.dates) == pytest.approx(metrics["cagr"], abs=1e-9)


def test_search_prefers_the_steady_asset_and_is_deterministic() -> None:
    prices = _universe()
    first = optimize_ulcer_mix(prices, objective="minimum_ulcer", weight_cap=1.0)
    second = optimize_ulcer_mix(prices, objective="minimum_ulcer", weight_cap=1.0)
    assert first.weights == second.weights
    assert first.weights.get("STEADY", 0) > 0.8
    assert sum(first.weights.values()) == pytest.approx(1.0, abs=1e-9)
    assert first.evaluations > first.starts
    equal = quarterly_rebalanced_wealth(price_matrix(prices), np.full(3, 1 / 3))
    assert first.ulcer_index <= ulcer_index_of_wealth(equal)


def test_cap_is_respected_and_infeasible_cap_fails() -> None:
    prices = _universe()
    capped = optimize_ulcer_mix(
        prices,
        objective="return_per_ulcer",
        weight_cap=0.6,
        current_weights={"STEADY": 0.2, "WILD": 0.4, "SINK": 0.4},
    )
    assert max(capped.weights.values()) <= 0.6 + 1e-9
    assert all(round(w, 3) == w for w in capped.weights.values())
    assert capped.return_per_ulcer is not None and capped.return_per_ulcer > 0
    with pytest.raises(UlcerMixError, match="raise the cap"):
        optimize_ulcer_mix(prices, objective="minimum_ulcer", weight_cap=0.3)
    with pytest.raises(UlcerMixError, match="shared trading days"):
        optimize_ulcer_mix(
            [s.model_copy(update={"points": s.points[:20]}) for s in prices],
            objective="minimum_ulcer",
            weight_cap=1.0,
        )


def test_objective_gradients_match_finite_differences() -> None:
    """The exact gradients the solver uses agree with central differences."""

    from portfolio_analyst.analysis.ulcer_mix import _objective_and_gradient

    matrix = price_matrix(_universe(500))
    rng = np.random.default_rng(5)
    step = 1e-6
    for objective in ("minimum_ulcer", "return_per_ulcer"):
        for _ in range(3):
            weights = rng.dirichlet(np.ones(3))
            _, gradient = _objective_and_gradient(objective, matrix, weights)
            for index in range(3):
                bump = np.zeros(3)
                bump[index] = step
                up = _objective_and_gradient(objective, matrix, weights + bump)[0]
                down = _objective_and_gradient(objective, matrix, weights - bump)[0]
                central = (up - down) / (2 * step)
                assert gradient[index] == pytest.approx(central, rel=1e-5, abs=1e-7)
