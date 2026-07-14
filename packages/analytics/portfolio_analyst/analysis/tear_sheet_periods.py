from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil, isfinite, prod, sqrt
from statistics import covariance, fmean, stdev

import numpy as np

from portfolio_analyst.analysis.return_conventions import (
    ASSUMED_DAILY_RISK_FREE_RATE,
    MINIMUM_VOLATILITY_OBSERVATIONS,
    TRADING_PERIODS_PER_YEAR,
)
from portfolio_analyst.types import (
    TearSheetCalendarComparison,
    TearSheetCalendarReturn,
    TearSheetComparisonHistogramBin,
    TearSheetDailyPoint,
    TearSheetDistribution,
    TearSheetDrawdownPeriod,
    TearSheetHistogramBin,
    TearSheetTrailingReturn,
)

ROLLING_RETURN_OBSERVATIONS = 252
ROLLING_VOLATILITY_OBSERVATIONS = 63
QUANTSTATS_HALF_YEAR_OBSERVATIONS = 126
MINIMUM_CAGR_DAYS = 365


@dataclass(frozen=True)
class AggregateReturn:
    key: tuple[int, ...]
    period_end: date
    return_value: float
    observations: int
    is_partial: bool


@dataclass
class _ActiveDrawdown:
    started: date
    trough: date
    depth: float


def compound_returns(values: list[float]) -> float:
    return prod(1.0 + value for value in values) - 1.0


def aggregate_returns(
    dated_returns: list[tuple[date, float]],
    key_for_date,
    *,
    mark_edge_periods_partial: bool = True,
) -> list[AggregateReturn]:
    groups: dict[tuple[int, ...], list[tuple[date, float]]] = defaultdict(list)
    for return_date, return_value in dated_returns:
        groups[key_for_date(return_date)].append((return_date, return_value))

    ordered_keys = sorted(groups)
    edge_keys = {ordered_keys[0], ordered_keys[-1]} if ordered_keys else set()
    return [
        AggregateReturn(
            key=key,
            period_end=values[-1][0],
            return_value=compound_returns([value for _, value in values]),
            observations=len(values),
            is_partial=mark_edge_periods_partial and key in edge_keys,
        )
        for key in ordered_keys
        if (values := sorted(groups[key], key=lambda item: item[0]))
    ]


def calendar_return(period: AggregateReturn, *, month: int | None) -> TearSheetCalendarReturn:
    return TearSheetCalendarReturn(
        period_end=period.period_end,
        year=period.key[0],
        month=month,
        return_value=period.return_value,
        observations=period.observations,
        is_partial=period.is_partial,
    )


def distribution(horizon: str, label: str, periods: list[AggregateReturn]) -> TearSheetDistribution:
    complete_values = [period.return_value for period in periods if not period.is_partial]
    if len(complete_values) < 2:
        return TearSheetDistribution(
            horizon=horizon,
            label=label,
            observations=len(complete_values),
            status="insufficient_history",
            detail="Requires at least two complete, independent calendar periods.",
        )
    minimum, q1, median, q3, maximum = np.quantile(
        complete_values, [0.0, 0.25, 0.5, 0.75, 1.0], method="linear"
    )
    return TearSheetDistribution(
        horizon=horizon,
        label=label,
        observations=len(complete_values),
        status="available",
        detail="Independent compounded observations from complete calendar periods.",
        minimum=float(minimum),
        q1=float(q1),
        median=float(median),
        q3=float(q3),
        maximum=float(maximum),
    )


def histogram(values: list[float]) -> list[TearSheetHistogramBin]:
    if not values:
        return []
    minimum = min(values)
    maximum = max(values)
    if minimum == maximum:
        padding = max(abs(minimum) * 0.05, 0.005)
        return [
            TearSheetHistogramBin(
                lower_bound=minimum - padding,
                upper_bound=maximum + padding,
                count=len(values),
            )
        ]
    bin_count = min(12, max(5, ceil(sqrt(len(values)))))
    counts, edges = np.histogram(values, bins=bin_count)
    return [
        TearSheetHistogramBin(
            lower_bound=float(edges[index]),
            upper_bound=float(edges[index + 1]),
            count=int(count),
        )
        for index, count in enumerate(counts)
    ]


def comparison_histogram(
    strategy_values: list[float], benchmark_values: list[float]
) -> list[TearSheetComparisonHistogramBin]:
    pooled = [*strategy_values, *benchmark_values]
    if not strategy_values or not benchmark_values:
        return []
    minimum = min(pooled)
    maximum = max(pooled)
    if minimum == maximum:
        padding = max(abs(minimum) * 0.05, 0.005)
        edges = np.array([minimum - padding, maximum + padding])
    else:
        bin_count = min(12, max(5, ceil(sqrt(len(pooled)))))
        edges = np.histogram_bin_edges(pooled, bins=bin_count)
    strategy_counts, _ = np.histogram(strategy_values, bins=edges)
    benchmark_counts, _ = np.histogram(benchmark_values, bins=edges)
    return [
        TearSheetComparisonHistogramBin(
            lower_bound=float(edges[index]),
            upper_bound=float(edges[index + 1]),
            strategy_count=int(strategy_counts[index]),
            benchmark_count=int(benchmark_counts[index]),
        )
        for index in range(len(edges) - 1)
    ]


def calendar_comparisons(
    strategy_periods: list[AggregateReturn],
    benchmark_periods: list[AggregateReturn],
) -> list[TearSheetCalendarComparison] | None:
    if [period.key for period in strategy_periods] != [period.key for period in benchmark_periods]:
        return None
    rows: list[TearSheetCalendarComparison] = []
    for strategy, benchmark in zip(strategy_periods, benchmark_periods, strict=True):
        if strategy.observations != benchmark.observations:
            return None
        difference = strategy.return_value - benchmark.return_value
        outcome = "tied" if abs(difference) <= 1e-12 else "won" if difference > 0 else "lost"
        multiplier = (
            strategy.return_value / benchmark.return_value
            if benchmark.return_value != 0.0
            else None
        )
        if multiplier is not None and not isfinite(multiplier):
            multiplier = None
        rows.append(
            TearSheetCalendarComparison(
                period_end=strategy.period_end,
                year=strategy.key[0],
                month=strategy.key[1] if len(strategy.key) > 1 else None,
                strategy_return=strategy.return_value,
                benchmark_return=benchmark.return_value,
                arithmetic_active_return=difference,
                geometric_active_return=(
                    (1.0 + strategy.return_value) / (1.0 + benchmark.return_value) - 1.0
                ),
                multiplier=multiplier,
                outcome=outcome,
                observations=strategy.observations,
                is_partial=strategy.is_partial or benchmark.is_partial,
            )
        )
    return rows


def _subtract_months(value: date, months: int) -> date:
    absolute_month = value.year * 12 + value.month - 1 - months
    year, zero_based_month = divmod(absolute_month, 12)
    month = zero_based_month + 1
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    last_day = (next_month - timedelta(days=1)).day
    return date(year, month, min(value.day, last_day))


def trailing_returns(
    dated_returns: list[tuple[date, float]], start_date: date, end_date: date
) -> list[TearSheetTrailingReturn]:
    month_start = date(end_date.year, end_date.month, 1)
    quarter_start = date(end_date.year, ((end_date.month - 1) // 3) * 3 + 1, 1)
    year_start = date(end_date.year, 1, 1)
    specs = [
        ("mtd", "MTD", month_start, False),
        ("qtd", "QTD", quarter_start, False),
        ("three_month", "3M", _subtract_months(end_date, 3), False),
        ("six_month", "6M", _subtract_months(end_date, 6), False),
        ("ytd", "YTD", year_start, False),
        ("one_year", "1Y", _subtract_months(end_date, 12), False),
        ("three_year_annualized", "3Y annualized", _subtract_months(end_date, 36), True),
        ("five_year_annualized", "5Y annualized", _subtract_months(end_date, 60), True),
        ("ten_year_annualized", "10Y annualized", _subtract_months(end_date, 120), True),
    ]
    rows: list[TearSheetTrailingReturn] = []
    for key, label, cutoff, annualized in specs:
        selected = [
            (point_date, value) for point_date, value in dated_returns if point_date > cutoff
        ]
        covered = start_date <= cutoff and bool(selected)
        if not covered:
            rows.append(
                TearSheetTrailingReturn(
                    key=key,
                    label=label,
                    start_date=cutoff,
                    end_date=end_date,
                    observations=len(selected),
                    annualized=annualized,
                    status="insufficient_history",
                    detail=(
                        f"Requires account value coverage on or before {cutoff.isoformat()}; "
                        f"available history begins {start_date.isoformat()}."
                    ),
                )
            )
            continue
        compounded = compound_returns([value for _, value in selected])
        if annualized:
            elapsed_years = (end_date - cutoff).days / 365.2425
            compounded = (1.0 + compounded) ** (1.0 / elapsed_years) - 1.0
        rows.append(
            TearSheetTrailingReturn(
                key=key,
                label=label,
                start_date=cutoff,
                end_date=end_date,
                return_value=compounded,
                observations=len(selected),
                annualized=annualized,
                status="available",
                detail=(
                    "Compounds returns whose valuation endpoint is strictly after the exact "
                    "calendar cutoff"
                    + (" and annualizes over elapsed calendar time." if annualized else ".")
                ),
            )
        )

    all_time_days = (end_date - start_date).days
    if all_time_days < MINIMUM_CAGR_DAYS:
        rows.append(
            TearSheetTrailingReturn(
                key="all_time_annualized",
                label="All-time annualized",
                start_date=start_date,
                end_date=end_date,
                observations=len(dated_returns),
                annualized=True,
                status="insufficient_history",
                detail="Annualized all-time return requires at least 365 elapsed calendar days.",
            )
        )
    else:
        total_return = compound_returns([value for _, value in dated_returns])
        elapsed_years = all_time_days / 365.2425
        rows.append(
            TearSheetTrailingReturn(
                key="all_time_annualized",
                label="All-time annualized",
                start_date=start_date,
                end_date=end_date,
                return_value=(1.0 + total_return) ** (1.0 / elapsed_years) - 1.0,
                observations=len(dated_returns),
                annualized=True,
                status="available",
                detail="Annualized over actual elapsed calendar years.",
            )
        )
    return rows


def drawdown_path_and_periods(
    dated_returns: list[tuple[date, float]], initial_date: date
) -> tuple[list[tuple[date, float, float]], list[TearSheetDrawdownPeriod]]:
    wealth = 1.0
    peak = 1.0
    peak_date = initial_date
    path: list[tuple[date, float, float]] = [(initial_date, wealth, 0.0)]
    active: _ActiveDrawdown | None = None
    periods: list[TearSheetDrawdownPeriod] = []

    for point_date, return_value in dated_returns:
        wealth *= 1.0 + return_value
        if wealth >= peak * (1.0 - 1e-12):
            if active is not None:
                periods.append(
                    TearSheetDrawdownPeriod(
                        started=active.started,
                        trough=active.trough,
                        recovered=point_date,
                        depth=active.depth,
                        days_to_trough=(active.trough - active.started).days + 1,
                        recovery_days=(point_date - active.trough).days + 1,
                        total_days=(point_date - active.started).days + 1,
                        ongoing=False,
                    )
                )
                active = None
            peak = max(peak, wealth)
            peak_date = point_date
            drawdown = 0.0
        else:
            drawdown = wealth / peak - 1.0
            if active is None:
                active = _ActiveDrawdown(
                    started=peak_date,
                    trough=point_date,
                    depth=drawdown,
                )
            elif drawdown < active.depth:
                active.trough = point_date
                active.depth = drawdown
        path.append((point_date, wealth, drawdown))

    if active is not None:
        end_date = dated_returns[-1][0]
        periods.append(
            TearSheetDrawdownPeriod(
                started=active.started,
                trough=active.trough,
                depth=active.depth,
                days_to_trough=(active.trough - active.started).days + 1,
                total_days=(end_date - active.started).days + 1,
                ongoing=True,
            )
        )

    periods.sort(key=lambda item: (item.depth, item.started))
    return path, periods


def _rolling_beta(
    strategy_values: list[float], benchmark_values: list[float], observations: int
) -> float | None:
    if len(strategy_values) < observations or len(benchmark_values) < observations:
        return None
    strategy_window = strategy_values[-observations:]
    benchmark_window = benchmark_values[-observations:]
    benchmark_variance = covariance(benchmark_window, benchmark_window)
    if benchmark_variance == 0:
        return None
    return covariance(strategy_window, benchmark_window) / benchmark_variance


def _rolling_volatility(values: list[float], observations: int) -> float | None:
    if len(values) < observations:
        return None
    return stdev(values[-observations:]) * sqrt(TRADING_PERIODS_PER_YEAR)


def _rolling_sharpe(values: list[float], observations: int) -> float | None:
    if len(values) < observations:
        return None
    excess = [value - ASSUMED_DAILY_RISK_FREE_RATE for value in values[-observations:]]
    volatility = stdev(excess)
    if volatility == 0:
        return None
    return fmean(excess) / volatility * sqrt(TRADING_PERIODS_PER_YEAR)


def _volatility_match_scale(
    strategy_values: list[float], benchmark_values: list[float]
) -> float | None:
    if len(strategy_values) < MINIMUM_VOLATILITY_OBSERVATIONS or len(strategy_values) != len(
        benchmark_values
    ):
        return None
    strategy_volatility = stdev(strategy_values)
    benchmark_volatility = stdev(benchmark_values)
    if strategy_volatility == 0 or benchmark_volatility == 0:
        return None
    scale = benchmark_volatility / strategy_volatility
    if not isfinite(scale) or any(
        not isfinite(value * scale) or value * scale <= -1.0 for value in strategy_values
    ):
        return None
    return scale


def daily_points(
    path: list[tuple[date, float, float]],
    dated_returns: list[tuple[date, float]],
    *,
    benchmark_path: list[tuple[date, float, float]] | None = None,
    benchmark_dated_returns: list[tuple[date, float]] | None = None,
) -> list[TearSheetDailyPoint]:
    comparison_available = bool(
        benchmark_path
        and benchmark_dated_returns
        and len(benchmark_path) == len(path)
        and len(benchmark_dated_returns) == len(dated_returns)
        and [point[0] for point in benchmark_path] == [point[0] for point in path]
        and [point[0] for point in benchmark_dated_returns] == [point[0] for point in dated_returns]
    )
    benchmark_values = (
        [value for _, value in benchmark_dated_returns]
        if comparison_available and benchmark_dated_returns
        else []
    )
    strategy_values = [value for _, value in dated_returns]
    volatility_scale = (
        _volatility_match_scale(strategy_values, benchmark_values) if comparison_available else None
    )
    rows = [
        TearSheetDailyPoint(
            valuation_date=path[0][0],
            cumulative_return=path[0][1] - 1.0,
            drawdown=path[0][2],
            benchmark_cumulative_return=(
                benchmark_path[0][1] - 1.0 if comparison_available and benchmark_path else None
            ),
            benchmark_drawdown=(
                benchmark_path[0][2] if comparison_available and benchmark_path else None
            ),
            cumulative_active_return=0.0 if comparison_available else None,
            volatility_matched_cumulative_return=(
                0.0 if comparison_available and volatility_scale is not None else None
            ),
        )
    ]
    observed: list[float] = []
    benchmark_observed: list[float] = []
    matched_wealth = 1.0
    cumulative_active = 0.0
    for index, ((point_date, wealth, drawdown), (_, return_value)) in enumerate(
        zip(path[1:], dated_returns, strict=True), start=1
    ):
        observed.append(return_value)
        benchmark_wealth = None
        benchmark_drawdown = None
        benchmark_return = None
        if comparison_available and benchmark_path and benchmark_dated_returns:
            benchmark_wealth = benchmark_path[index][1]
            benchmark_drawdown = benchmark_path[index][2]
            benchmark_return = benchmark_dated_returns[index - 1][1]
            benchmark_observed.append(benchmark_return)
            cumulative_active += return_value - benchmark_return
        if volatility_scale is not None:
            matched_wealth *= 1.0 + return_value * volatility_scale
        rolling_return = (
            compound_returns(observed[-ROLLING_RETURN_OBSERVATIONS:])
            if len(observed) >= ROLLING_RETURN_OBSERVATIONS
            else None
        )
        rolling_volatility = (
            stdev(observed[-ROLLING_VOLATILITY_OBSERVATIONS:]) * sqrt(TRADING_PERIODS_PER_YEAR)
            if len(observed) >= ROLLING_VOLATILITY_OBSERVATIONS
            else None
        )
        rows.append(
            TearSheetDailyPoint(
                valuation_date=point_date,
                cumulative_return=wealth - 1.0,
                drawdown=drawdown,
                benchmark_cumulative_return=(
                    benchmark_wealth - 1.0 if benchmark_wealth is not None else None
                ),
                benchmark_drawdown=benchmark_drawdown,
                active_daily_return=(
                    return_value - benchmark_return if benchmark_return is not None else None
                ),
                cumulative_active_return=(
                    cumulative_active if benchmark_wealth is not None else None
                ),
                volatility_matched_cumulative_return=(
                    matched_wealth - 1.0 if volatility_scale is not None else None
                ),
                rolling_beta_126=(
                    _rolling_beta(observed, benchmark_observed, QUANTSTATS_HALF_YEAR_OBSERVATIONS)
                    if comparison_available
                    else None
                ),
                rolling_beta_252=(
                    _rolling_beta(observed, benchmark_observed, ROLLING_RETURN_OBSERVATIONS)
                    if comparison_available
                    else None
                ),
                rolling_return_252=rolling_return,
                rolling_volatility_63=rolling_volatility,
                rolling_volatility_126=_rolling_volatility(
                    observed, QUANTSTATS_HALF_YEAR_OBSERVATIONS
                ),
                benchmark_rolling_volatility_126=(
                    _rolling_volatility(benchmark_observed, QUANTSTATS_HALF_YEAR_OBSERVATIONS)
                    if comparison_available
                    else None
                ),
                rolling_sharpe_126=_rolling_sharpe(observed, QUANTSTATS_HALF_YEAR_OBSERVATIONS),
                benchmark_rolling_sharpe_126=(
                    _rolling_sharpe(benchmark_observed, QUANTSTATS_HALF_YEAR_OBSERVATIONS)
                    if comparison_available
                    else None
                ),
            )
        )
    return rows
