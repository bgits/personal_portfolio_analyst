from math import prod, sqrt

import numpy as np

from portfolio_analyst.types import HistoryPeriod, PerformancePoint, PerformanceSummary


def calculate_performance(
    periods: list[HistoryPeriod], has_blocking_issue: bool
) -> PerformanceSummary:
    if not periods:
        return PerformanceSummary(
            available=False,
            methodology="Unavailable",
            detail="Upload validated monthly history to calculate Modified Dietz estimates.",
        )
    if has_blocking_issue:
        return PerformanceSummary(
            available=False,
            methodology="Unavailable",
            detail=(
                "Monthly history contains critical values or discontinuities that require review."
            ),
        )

    period_returns: list[float] = []
    benchmark_returns: list[float] = []
    points: list[PerformancePoint] = []
    cumulative = 1.0
    benchmark_cumulative = 1.0
    peak = 1.0
    max_drawdown = 0.0
    for period in periods:
        net_flow = period.contributions - period.withdrawals
        denominator = period.beginning_value + 0.5 * net_flow
        if denominator <= 0:
            return PerformanceSummary(
                available=False,
                methodology="Unavailable",
                detail=f"History ending {period.period_end} has a non-positive return denominator.",
            )
        period_return = (period.ending_value - period.beginning_value - net_flow) / denominator
        period_returns.append(period_return)
        cumulative *= 1.0 + period_return
        peak = max(peak, cumulative)
        max_drawdown = min(max_drawdown, cumulative / peak - 1.0)

        benchmark_value = None
        if period.benchmark_return is not None:
            benchmark_returns.append(period.benchmark_return)
            benchmark_cumulative *= 1.0 + period.benchmark_return
            benchmark_value = benchmark_cumulative - 1.0
        points.append(
            PerformancePoint(
                period_end=period.period_end,
                period_return=period_return,
                cumulative_return=cumulative - 1.0,
                benchmark_cumulative_return=benchmark_value,
            )
        )

    annualized_return = cumulative ** (12.0 / len(periods)) - 1.0 if periods else None
    annualized_volatility = (
        float(np.std(period_returns, ddof=1) * sqrt(12)) if len(period_returns) > 1 else 0.0
    )
    benchmark_return = (
        prod(1.0 + value for value in benchmark_returns) - 1.0 if benchmark_returns else None
    )
    return PerformanceSummary(
        available=True,
        methodology="Modified Dietz estimate",
        detail=(
            "Uses period beginning and ending values with external cash flows weighted at "
            "mid-period; "
            "it is not an exact time-weighted return."
        ),
        periods=len(periods),
        cumulative_return=cumulative - 1.0,
        annualized_return=annualized_return,
        annualized_volatility=annualized_volatility,
        max_drawdown=max_drawdown,
        benchmark_return=benchmark_return,
        points=points,
    )
