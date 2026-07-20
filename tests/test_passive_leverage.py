from datetime import date, timedelta

import pytest
from portfolio_analyst.analysis.passive_leverage import (
    PassiveLeverageError,
    build_passive_leverage_analysis,
)
from portfolio_analyst.types import (
    PassiveLeverageRequest,
    PassiveReplicaAnalysis,
    PassiveReplicaPoint,
)


def _cumulative(returns: list[float]) -> list[float]:
    wealth = 1.0
    values = [0.0]
    for value in returns:
        wealth *= 1.0 + value
        values.append(wealth - 1.0)
    return values


def _replica(
    *,
    portfolio_returns: list[float] | None = None,
    replica_returns: list[float] | None = None,
    benchmark_returns: list[float] | None = None,
) -> PassiveReplicaAnalysis:
    portfolio_returns = portfolio_returns or [
        0.001 + 0.006 * ((index % 5) - 2) for index in range(30)
    ]
    replica_returns = replica_returns or [0.0008 + 0.004 * ((index % 5) - 2) for index in range(30)]
    benchmark_returns = benchmark_returns or [
        0.0007 + 0.003 * ((index % 5) - 2) for index in range(30)
    ]
    portfolio_path = _cumulative(portfolio_returns)
    replica_path = _cumulative(replica_returns)
    benchmark_path = _cumulative(benchmark_returns)
    start = date(2026, 1, 2)
    points = [
        PassiveReplicaPoint(
            observation_date=start + timedelta(days=index),
            portfolio_cumulative_return=portfolio,
            replica_cumulative_return=replica,
            benchmark_cumulative_return=benchmark,
        )
        for index, (portfolio, replica, benchmark) in enumerate(
            zip(portfolio_path, replica_path, benchmark_path, strict=True)
        )
    ]
    return PassiveReplicaAnalysis.model_construct(
        available=True,
        gate="ready",
        methodology="Synthetic test replica",
        detail="Synthetic test replica",
        holdout_start_date=start + timedelta(days=20),
        full_points=points,
    )


def _build(
    replica: PassiveReplicaAnalysis,
    *,
    source: str = "replica",
    exposure: float = 1.0,
    margin: float = 0.0,
):
    return build_passive_leverage_analysis(
        replica,
        PassiveLeverageRequest(
            source=source,
            exposure=exposure,
            annual_margin_rate=margin,
        ),
        benchmark_symbol="SPY",
        benchmark_name="S&P 500 ETF proxy",
    )


@pytest.mark.parametrize("source", ["benchmark", "replica"])
def test_one_hundred_percent_without_margin_reproduces_selected_source(source: str) -> None:
    replica = _replica()

    result = _build(replica, source=source)

    assert result.borrowed_share == 0
    assert result.financing_drag == 0
    assert result.scenario_cumulative_return == pytest.approx(result.source_cumulative_return)
    assert [point.scenario_cumulative_return for point in result.points] == pytest.approx(
        [point.source_cumulative_return for point in result.points]
    )


def test_margin_cost_reduces_a_borrowed_constant_exposure_path() -> None:
    replica = _replica()

    free = _build(replica, exposure=1.5, margin=0)
    financed = _build(replica, exposure=1.5, margin=0.12)

    assert financed.borrowed_share == pytest.approx(0.5)
    assert financed.scenario_cumulative_return < free.scenario_cumulative_return
    assert financed.financing_drag == pytest.approx(
        free.scenario_cumulative_return - financed.scenario_cumulative_return
    )
    assert financed.scenario_volatility == pytest.approx(free.scenario_volatility)


def test_match_exposure_reconciles_modeled_and_portfolio_volatility() -> None:
    replica = _replica()
    initial = _build(replica)

    matched = _build(replica, exposure=initial.volatility_match_exposure, margin=0.08)

    assert matched.volatility_match_limited is False
    assert matched.scenario_volatility == pytest.approx(matched.portfolio_volatility)


def test_match_exposure_reports_when_the_allowed_range_limits_the_target() -> None:
    portfolio_returns = [0.002 + 0.012 * ((index % 5) - 2) for index in range(30)]
    passive_returns = [0.0005 + 0.001 * ((index % 5) - 2) for index in range(30)]

    result = _build(
        _replica(
            portfolio_returns=portfolio_returns,
            replica_returns=passive_returns,
        )
    )

    assert result.volatility_match_exposure == 3
    assert result.volatility_match_limited is True


def test_missing_benchmark_path_and_wipeout_fail_explicitly() -> None:
    missing_benchmark = _replica()
    missing_benchmark.full_points[5].benchmark_cumulative_return = None

    with pytest.raises(PassiveLeverageError, match="does not cover"):
        _build(missing_benchmark, source="benchmark")

    wipeout_returns = [-0.40 if index == 10 else 0.002 * ((index % 3) - 1) for index in range(30)]
    with pytest.raises(PassiveLeverageError, match="zero or below"):
        _build(_replica(replica_returns=wipeout_returns), exposure=3)
