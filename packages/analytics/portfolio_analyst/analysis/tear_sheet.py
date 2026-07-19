from dataclasses import dataclass
from datetime import date
from math import isfinite, sqrt
from statistics import fmean, stdev

import numpy as np

from portfolio_analyst.analysis.return_conventions import (
    ASSUMED_ANNUAL_RISK_FREE_RATE,
    MINIMUM_VOLATILITY_OBSERVATIONS,
)
from portfolio_analyst.analysis.tear_sheet_metrics import (
    MINIMUM_TAIL_OBSERVATIONS,
    available_or_insufficient,
    build_assumed_risk_free_metrics,
    build_benchmark_metrics,
    build_period_metrics,
    empirical_tail_ratio,
    metric,
    sample_excess_kurtosis,
    sample_skew,
    unavailable_input_metrics,
)
from portfolio_analyst.analysis.tear_sheet_periods import (
    MINIMUM_CAGR_DAYS,
    TRADING_PERIODS_PER_YEAR,
    AggregateReturn,
    aggregate_returns,
    calendar_comparisons,
    calendar_return,
    comparison_histogram,
    compound_returns,
    daily_points,
    distribution,
    drawdown_path_and_periods,
    histogram,
    trailing_returns,
)
from portfolio_analyst.types import (
    BenchmarkSeries,
    DailyReturnSeries,
    StrategyTearSheet,
    TearSheetCalendarReturn,
    TearSheetDailyPoint,
    TearSheetDistribution,
    TearSheetDrawdownPeriod,
    TearSheetExtreme,
    TearSheetGate,
    TearSheetHistogramBin,
    TearSheetMetric,
    TearSheetTrailingReturn,
)


@dataclass(frozen=True)
class _SeriesProjection:
    daily_values: list[float]
    metrics: list[TearSheetMetric]
    trailing_returns: list[TearSheetTrailingReturn]
    daily_points: list[TearSheetDailyPoint]
    monthly_returns: list[TearSheetCalendarReturn]
    annual_returns: list[TearSheetCalendarReturn]
    worst_drawdowns: list[TearSheetDrawdownPeriod]
    distributions: list[TearSheetDistribution]
    monthly_histogram: list[TearSheetHistogramBin]
    extremes: list[TearSheetExtreme]
    path: list[tuple[date, float, float]]
    monthly_periods: list[AggregateReturn]
    annual_periods: list[AggregateReturn]
    complete_monthly: list[float]


def _gates(
    daily_available: bool,
    benchmark: BenchmarkSeries | None = None,
    *,
    hypothetical_historical: bool = False,
) -> list[TearSheetGate]:
    benchmark_available = bool(benchmark and benchmark.available)
    return [
        TearSheetGate(
            key="daily_series",
            label=(
                "Hypothetical historical return path"
                if hypothetical_historical
                else "Reviewed daily return history"
            ),
            available=daily_available,
            detail=(
                (
                    "Detailed performance uses the complete fixed-weight historical "
                    "simulation built from observed adjusted closes."
                    if hypothetical_historical
                    else "Detailed performance uses the complete cash-flow-reviewed daily series."
                )
                if daily_available
                else (
                    "A complete hypothetical historical return path is required."
                    if hypothetical_historical
                    else "A complete cash-flow-reviewed daily series is required."
                )
            ),
            affected_metrics=["all_strategy_metrics"],
        ),
        TearSheetGate(
            key="risk_free",
            label="Fixed 4% annual risk-free assumption",
            available=True,
            detail=(
                f"Uses {ASSUMED_ANNUAL_RISK_FREE_RATE:.2%} annual effective, converted "
                "geometrically to 252 daily return periods. This is an assumption, not "
                "sourced market data."
            ),
            affected_metrics=[
                "sharpe",
                "probabilistic_sharpe",
                "rolling_sharpe",
                "treynor_ratio",
            ],
        ),
        TearSheetGate(
            key="target_return",
            label="Aligned target-return series",
            available=False,
            detail="No aligned target-return series or minimum acceptable return is attached.",
            affected_metrics=["sortino", "omega", "rolling_sortino"],
        ),
        TearSheetGate(
            key="benchmark",
            label=(
                f"{benchmark.name} ({benchmark.symbol})"
                if benchmark_available and benchmark
                else "Aligned daily total-return benchmark"
            ),
            available=benchmark_available,
            detail=(
                benchmark.detail
                if benchmark_available and benchmark
                else benchmark.detail
                if benchmark
                else "No aligned daily total-return benchmark is attached."
            ),
            affected_metrics=[
                "alpha",
                "beta",
                "correlation",
                "r_squared",
                "information_ratio",
                "treynor_ratio",
                "rolling_beta",
                "benchmark_return",
                "active_return",
            ],
        ),
        TearSheetGate(
            key="exposure",
            label="Historical exposure and trade evidence",
            available=False,
            detail=(
                "A hypothetical model portfolio does not establish investor trades, time in "
                "market, or independent bets."
                if hypothetical_historical
                else "Account values do not reveal time in market, trades, or independent bets."
            ),
            affected_metrics=["time_in_market", "kelly_criterion", "risk_of_ruin"],
        ),
    ]


def _unavailable(
    series: DailyReturnSeries,
    detail: str,
    benchmark: BenchmarkSeries | None = None,
) -> StrategyTearSheet:
    return StrategyTearSheet(
        available=False,
        evidence_status=series.evidence_status,
        methodology=series.methodology,
        detail=detail,
        start_date=series.start_date,
        end_date=series.end_date,
        observations=series.observations,
        gates=_gates(
            False,
            benchmark,
            hypothetical_historical=series.evidence_status == "hypothetical_historical",
        ),
    )


def _build_series_projection(
    dated_returns: list[tuple[date, float]],
    start_date: date,
    end_date: date,
) -> _SeriesProjection:
    daily_values = [value for _, value in dated_returns]
    total_return = compound_returns(daily_values)
    elapsed_days = (end_date - start_date).days

    monthly_periods = aggregate_returns(dated_returns, lambda value: (value.year, value.month))
    annual_periods = aggregate_returns(dated_returns, lambda value: (value.year,))
    weekly_periods = aggregate_returns(
        dated_returns,
        lambda value: (value.isocalendar().year, value.isocalendar().week),
    )
    quarterly_periods = aggregate_returns(
        dated_returns, lambda value: (value.year, (value.month - 1) // 3 + 1)
    )
    daily_periods = [
        AggregateReturn(
            key=(point_date.toordinal(),),
            period_end=point_date,
            return_value=value,
            observations=1,
            is_partial=False,
        )
        for point_date, value in dated_returns
    ]

    complete_monthly = [period.return_value for period in monthly_periods if not period.is_partial]
    complete_quarterly = [
        period.return_value for period in quarterly_periods if not period.is_partial
    ]
    complete_yearly = [period.return_value for period in annual_periods if not period.is_partial]

    path, drawdown_periods = drawdown_path_and_periods(dated_returns, start_date)
    drawdowns = [drawdown for _, _, drawdown in path]
    max_drawdown = min(drawdowns)
    cagr = (
        (1.0 + total_return) ** (1.0 / (elapsed_days / 365.2425)) - 1.0
        if elapsed_days >= MINIMUM_CAGR_DAYS
        else None
    )
    annualized_volatility = (
        stdev(daily_values) * sqrt(TRADING_PERIODS_PER_YEAR)
        if len(daily_values) >= MINIMUM_VOLATILITY_OBSERVATIONS
        else None
    )
    calmar = cagr / abs(max_drawdown) if cagr is not None and max_drawdown < 0 else None
    recovery_factor = total_return / abs(max_drawdown) if max_drawdown < 0 else None
    ulcer_index = sqrt(fmean(drawdown**2 for drawdown in drawdowns))

    average_drawdown = (
        fmean(period.depth for period in drawdown_periods) if drawdown_periods else None
    )
    average_drawdown_days = (
        fmean(period.total_days for period in drawdown_periods) if drawdown_periods else None
    )
    longest_drawdown_days = (
        float(max(period.total_days for period in drawdown_periods)) if drawdown_periods else None
    )

    skew = sample_skew(daily_values)
    kurtosis = sample_excess_kurtosis(daily_values)
    var_95 = (
        float(np.quantile(daily_values, 0.05, method="linear"))
        if len(daily_values) >= MINIMUM_TAIL_OBSERVATIONS
        else None
    )
    expected_shortfall_95 = (
        fmean(value for value in daily_values if value <= var_95) if var_95 is not None else None
    )
    tail_ratio = empirical_tail_ratio(daily_values)

    metrics = [
        metric(
            "cumulative_return",
            "Cumulative return",
            "returns",
            "percent",
            value=total_return,
            detail="Compounds every reviewed daily return interval.",
        ),
        available_or_insufficient(
            "cagr",
            "CAGR",
            "returns",
            "percent",
            cagr,
            requirement="Requires at least 365 elapsed calendar days.",
            detail="Annualized over actual elapsed calendar years using 365.2425 days.",
        ),
        available_or_insufficient(
            "annualized_volatility",
            "Annualized volatility",
            "risk",
            "percent",
            annualized_volatility,
            requirement="Requires at least 20 daily return observations.",
            detail="Sample daily volatility annualized using sqrt(252).",
        ),
        metric(
            "max_drawdown",
            "Maximum drawdown",
            "drawdown",
            "percent",
            value=max_drawdown,
            detail="Largest peak-to-trough decline in the compounded wealth path.",
        ),
        metric(
            "current_drawdown",
            "Current drawdown",
            "drawdown",
            "percent",
            value=drawdowns[-1],
            detail="Latest distance below the prior compounded-wealth peak.",
        ),
        metric(
            "calmar_ratio",
            "Calmar ratio",
            "risk_adjusted",
            "ratio",
            value=calmar,
            status=(
                "available"
                if calmar is not None
                else "insufficient_history"
                if cagr is None
                else "not_derivable"
            ),
            detail="CAGR divided by absolute maximum drawdown; requires one year and a drawdown.",
        ),
        metric(
            "recovery_factor",
            "Recovery factor",
            "drawdown",
            "ratio",
            value=recovery_factor,
            status="available" if recovery_factor is not None else "not_derivable",
            detail="Cumulative return divided by absolute maximum drawdown.",
        ),
        metric(
            "ulcer_index",
            "Ulcer index",
            "drawdown",
            "percent",
            value=ulcer_index,
            detail="Root mean square of daily drawdowns from the prior peak.",
        ),
        metric(
            "average_drawdown",
            "Average drawdown episode",
            "drawdown",
            "percent",
            value=average_drawdown,
            status="available" if average_drawdown is not None else "not_derivable",
            detail="Arithmetic mean of completed and ongoing episode depths.",
        ),
        metric(
            "average_drawdown_days",
            "Average drawdown days",
            "drawdown",
            "days",
            value=average_drawdown_days,
            status="available" if average_drawdown_days is not None else "not_derivable",
            detail="Inclusive calendar days from prior peak to recovery or series end.",
        ),
        metric(
            "longest_drawdown_days",
            "Longest drawdown days",
            "drawdown",
            "days",
            value=longest_drawdown_days,
            status="available" if longest_drawdown_days is not None else "not_derivable",
            detail="Longest inclusive peak-to-recovery or peak-to-series-end episode.",
        ),
        metric(
            "skew",
            "Daily return skew",
            "distribution",
            "ratio",
            value=skew,
            status=(
                "available"
                if skew is not None
                else "insufficient_history"
                if len(daily_values) < 3
                else "not_derivable"
            ),
            detail="Requires at least three non-constant daily returns.",
        ),
        metric(
            "excess_kurtosis",
            "Daily excess kurtosis",
            "distribution",
            "ratio",
            value=kurtosis,
            status=(
                "available"
                if kurtosis is not None
                else "insufficient_history"
                if len(daily_values) < 4
                else "not_derivable"
            ),
            detail="Requires at least four non-constant daily returns.",
        ),
        available_or_insufficient(
            "historical_var_95",
            "Historical daily VaR (95%)",
            "distribution",
            "percent",
            var_95,
            requirement="Requires at least 20 daily return observations.",
            detail="Empirical fifth percentile of daily returns; no distribution is assumed.",
        ),
        available_or_insufficient(
            "historical_expected_shortfall_95",
            "Historical daily expected shortfall (95%)",
            "distribution",
            "percent",
            expected_shortfall_95,
            requirement="Requires at least 20 daily return observations.",
            detail="Mean daily return at or below the empirical fifth percentile.",
        ),
        metric(
            "tail_ratio",
            "Daily tail ratio",
            "distribution",
            "ratio",
            value=tail_ratio,
            status=(
                "available"
                if tail_ratio is not None
                else "insufficient_history"
                if len(daily_values) < MINIMUM_TAIL_OBSERVATIONS
                else "not_derivable"
            ),
            detail="Ninety-fifth percentile divided by absolute fifth percentile.",
        ),
        metric(
            "expected_daily_return",
            "Average daily return",
            "returns",
            "percent",
            value=fmean(daily_values),
            detail="Arithmetic mean of reviewed daily return observations.",
        ),
        available_or_insufficient(
            "expected_monthly_return",
            "Average monthly return",
            "returns",
            "percent",
            fmean(complete_monthly) if len(complete_monthly) >= 3 else None,
            requirement="Requires at least three complete calendar months.",
            detail="Arithmetic mean of independent compounded complete calendar months.",
        ),
        available_or_insufficient(
            "expected_yearly_return",
            "Average yearly return",
            "returns",
            "percent",
            fmean(complete_yearly) if len(complete_yearly) >= 2 else None,
            requirement="Requires at least two complete calendar years.",
            detail="Arithmetic mean of independent compounded complete calendar years.",
        ),
    ]
    metrics.extend(
        build_period_metrics(
            daily_values,
            complete_monthly,
            complete_quarterly,
            complete_yearly,
        )
    )
    metrics.extend(build_assumed_risk_free_metrics(daily_values))

    distributions = [
        distribution("daily", "Daily", daily_periods),
        distribution("weekly", "Weekly", weekly_periods),
        distribution("monthly", "Monthly", monthly_periods),
        distribution("quarterly", "Quarterly", quarterly_periods),
        distribution("yearly", "Yearly", annual_periods),
    ]

    extremes: list[TearSheetExtreme] = []
    for horizon, periods in [
        ("daily", daily_periods),
        ("monthly", monthly_periods),
        ("yearly", annual_periods),
    ]:
        if not periods:
            continue
        for direction, selected in [
            ("best", max(periods, key=lambda item: item.return_value)),
            ("worst", min(periods, key=lambda item: item.return_value)),
        ]:
            extremes.append(
                TearSheetExtreme(
                    horizon=horizon,
                    direction=direction,
                    period_end=selected.period_end,
                    return_value=selected.return_value,
                    is_partial=selected.is_partial,
                )
            )

    return _SeriesProjection(
        daily_values=daily_values,
        metrics=metrics,
        trailing_returns=trailing_returns(dated_returns, start_date, end_date),
        daily_points=daily_points(path, dated_returns),
        monthly_returns=[
            calendar_return(period, month=period.key[1]) for period in monthly_periods
        ],
        annual_returns=[calendar_return(period, month=None) for period in annual_periods],
        worst_drawdowns=drawdown_periods[:10],
        distributions=distributions,
        monthly_histogram=histogram(complete_monthly),
        extremes=extremes,
        path=path,
        monthly_periods=monthly_periods,
        annual_periods=annual_periods,
        complete_monthly=complete_monthly,
    )


def calculate_return_path_metrics(
    dated_returns: list[tuple[date, float]],
    start_date: date,
    end_date: date,
    *,
    benchmark_dated_returns: list[tuple[date, float]] | None = None,
    benchmark_detail: str = "",
) -> list[TearSheetMetric]:
    """Project the standard metric catalog for one already-reviewed return path.

    This keeps synthetic comparison series on the same metric definitions as the strategy
    tear sheet without pretending that the synthetic series is an account-value history.
    Callers remain responsible for identical-date alignment and evidence labeling.
    """
    if not dated_returns or any(not isfinite(value) or value <= -1.0 for _, value in dated_returns):
        raise ValueError("Return-path metrics require finite returns greater than -100%")
    if dated_returns != sorted(dated_returns, key=lambda item: item[0]):
        raise ValueError("Return-path metrics require chronological observations")
    projection = _build_series_projection(dated_returns, start_date, end_date)
    benchmark_projection = None
    if benchmark_dated_returns is not None:
        if [item[0] for item in benchmark_dated_returns] != [item[0] for item in dated_returns]:
            raise ValueError("Benchmark return-path metrics require identical dates")
        if any(not isfinite(value) or value <= -1.0 for _, value in benchmark_dated_returns):
            raise ValueError("Benchmark return-path metrics require valid finite returns")
        benchmark_projection = _build_series_projection(
            benchmark_dated_returns,
            start_date,
            end_date,
        )
    return [
        *projection.metrics,
        *build_benchmark_metrics(
            projection.daily_values,
            benchmark_projection.daily_values if benchmark_projection else None,
            benchmark_detail=benchmark_detail,
        ),
        *unavailable_input_metrics(),
    ]


def calculate_strategy_tear_sheet(
    series: DailyReturnSeries,
    benchmark: BenchmarkSeries | None = None,
) -> StrategyTearSheet:
    if not series.available:
        return _unavailable(series, series.detail, benchmark)

    ordered_points = sorted(series.points, key=lambda point: point.valuation_date)
    dated_returns = [
        (point.valuation_date, point.daily_return)
        for point in ordered_points
        if point.daily_return is not None
    ]
    if (
        len(ordered_points) < 2
        or not dated_returns
        or ordered_points[0].daily_return is not None
        or any(point.daily_return is None for point in ordered_points[1:])
        or len({point.valuation_date for point in ordered_points}) != len(ordered_points)
        or series.observations != len(ordered_points)
        or series.return_observations != len(dated_returns)
        or any(not isfinite(value) or value <= -1.0 for _, value in dated_returns)
    ):
        return _unavailable(
            series,
            "The stored daily return points are incomplete or invalid for performance analysis.",
            benchmark,
        )

    start_date = ordered_points[0].valuation_date
    end_date = ordered_points[-1].valuation_date
    strategy_projection = _build_series_projection(dated_returns, start_date, end_date)
    active_benchmark = _validated_benchmark(benchmark, ordered_points)

    benchmark_projection: _SeriesProjection | None = None
    benchmark_dated_returns: list[tuple[date, float]] | None = None
    monthly_comparison_rows = None
    annual_comparison_rows = None
    if active_benchmark:
        benchmark_dated_returns = [
            (point.valuation_date, point.daily_return)
            for point in active_benchmark.points
            if point.daily_return is not None
        ]
        benchmark_projection = _build_series_projection(
            benchmark_dated_returns,
            start_date,
            end_date,
        )
        monthly_comparison_rows = calendar_comparisons(
            strategy_projection.monthly_periods,
            benchmark_projection.monthly_periods,
        )
        annual_comparison_rows = calendar_comparisons(
            strategy_projection.annual_periods,
            benchmark_projection.annual_periods,
        )

    comparison_available = bool(
        active_benchmark
        and benchmark_projection
        and benchmark_dated_returns
        and monthly_comparison_rows is not None
        and annual_comparison_rows is not None
    )
    if not comparison_available:
        active_benchmark = None
        benchmark_projection = None
        benchmark_dated_returns = None
        monthly_comparison_rows = None
        annual_comparison_rows = None

    benchmark_values = (
        benchmark_projection.daily_values if benchmark_projection is not None else None
    )
    metrics = [
        *strategy_projection.metrics,
        *build_benchmark_metrics(
            strategy_projection.daily_values,
            benchmark_values,
            benchmark_detail=active_benchmark.detail if active_benchmark else "",
        ),
        *unavailable_input_metrics(),
    ]
    benchmark_metrics = (
        [*benchmark_projection.metrics, *unavailable_input_metrics()]
        if benchmark_projection
        else []
    )
    projected_daily_points = (
        daily_points(
            strategy_projection.path,
            dated_returns,
            benchmark_path=benchmark_projection.path,
            benchmark_dated_returns=benchmark_dated_returns,
        )
        if benchmark_projection and benchmark_dated_returns
        else strategy_projection.daily_points
    )
    comparison_detail = (
        active_benchmark.detail
        if active_benchmark
        else benchmark.detail
        if benchmark and not benchmark.available
        else "The attached benchmark failed complete aligned-return validation."
        if benchmark
        else "No aligned daily total-return benchmark is attached."
    )

    return StrategyTearSheet(
        available=True,
        evidence_status=series.evidence_status,
        methodology=series.methodology,
        detail=(
            f"{series.detail} All statistics are deterministic projections of return periods, "
            "not trades. First and final calendar periods are conservatively marked partial "
            "because no trading-calendar completeness contract is attached."
        ),
        start_date=start_date,
        end_date=end_date,
        observations=series.observations,
        metrics=metrics,
        trailing_returns=strategy_projection.trailing_returns,
        daily_points=projected_daily_points,
        monthly_returns=strategy_projection.monthly_returns,
        annual_returns=strategy_projection.annual_returns,
        worst_drawdowns=strategy_projection.worst_drawdowns,
        distributions=strategy_projection.distributions,
        monthly_histogram=strategy_projection.monthly_histogram,
        extremes=strategy_projection.extremes,
        gates=_gates(
            True,
            active_benchmark or (benchmark if benchmark and not benchmark.available else None),
            hypothetical_historical=series.evidence_status == "hypothetical_historical",
        ),
        comparison_available=comparison_available,
        comparison_detail=comparison_detail,
        benchmark_metrics=benchmark_metrics,
        benchmark_trailing_returns=(
            benchmark_projection.trailing_returns if benchmark_projection else []
        ),
        monthly_comparisons=monthly_comparison_rows or [],
        annual_comparisons=annual_comparison_rows or [],
        comparison_monthly_histogram=(
            comparison_histogram(
                strategy_projection.complete_monthly,
                benchmark_projection.complete_monthly,
            )
            if benchmark_projection
            else []
        ),
    )


def _validated_benchmark(
    benchmark: BenchmarkSeries | None,
    ordered_portfolio_points: list,
) -> BenchmarkSeries | None:
    if not benchmark or not benchmark.available:
        return None
    ordered_benchmark = sorted(benchmark.points, key=lambda point: point.valuation_date)
    portfolio_dates = [point.valuation_date for point in ordered_portfolio_points]
    benchmark_dates = [point.valuation_date for point in ordered_benchmark]
    benchmark_returns = [
        point.daily_return for point in ordered_benchmark if point.daily_return is not None
    ]
    if (
        portfolio_dates != benchmark_dates
        or not ordered_benchmark
        or ordered_benchmark[0].daily_return is not None
        or any(point.daily_return is None for point in ordered_benchmark[1:])
        or benchmark.observations != len(ordered_benchmark)
        or benchmark.return_observations != len(benchmark_returns)
        or any(not isfinite(value) or value <= -1.0 for value in benchmark_returns)
    ):
        return None
    return benchmark.model_copy(update={"points": ordered_benchmark})
