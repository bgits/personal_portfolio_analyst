from contextlib import suppress
from math import erf, isfinite, prod, sqrt
from statistics import StatisticsError, correlation, covariance, fmean, stdev

import numpy as np

from portfolio_analyst.analysis.return_conventions import (
    ASSUMED_ANNUAL_RISK_FREE_RATE,
    ASSUMED_DAILY_RISK_FREE_RATE,
    MINIMUM_SHARPE_OBSERVATIONS,
    ROLLING_SHARPE_OBSERVATIONS,
    TRADING_PERIODS_PER_YEAR,
)
from portfolio_analyst.types import (
    TearSheetMetric,
    TearSheetMetricFormat,
    TearSheetMetricStatus,
)

MINIMUM_TAIL_OBSERVATIONS = 20
MINIMUM_RELATIVE_OBSERVATIONS = 20


def metric(
    key: str,
    label: str,
    group: str,
    format: TearSheetMetricFormat,
    *,
    value: float | None = None,
    status: TearSheetMetricStatus = "available",
    detail: str,
) -> TearSheetMetric:
    if value is not None and not isfinite(value):
        value = None
        status = "not_derivable"
        detail = "The calculation does not have a finite result for this return history."
    return TearSheetMetric(
        key=key,
        label=label,
        group=group,
        value=value,
        format=format,
        status=status,
        detail=detail,
    )


def available_or_insufficient(
    key: str,
    label: str,
    group: str,
    format: TearSheetMetricFormat,
    value: float | None,
    *,
    requirement: str,
    detail: str,
) -> TearSheetMetric:
    if value is None:
        return metric(
            key,
            label,
            group,
            format,
            status="insufficient_history",
            detail=requirement,
        )
    return metric(key, label, group, format, value=value, detail=detail)


def sample_skew(values: list[float]) -> float | None:
    count = len(values)
    if count < 3:
        return None
    mean = fmean(values)
    second_moment = fmean((value - mean) ** 2 for value in values)
    if second_moment == 0:
        return None
    third_moment = fmean((value - mean) ** 3 for value in values)
    return sqrt(count * (count - 1)) / (count - 2) * third_moment / second_moment**1.5


def sample_excess_kurtosis(values: list[float]) -> float | None:
    count = len(values)
    if count < 4:
        return None
    mean = fmean(values)
    second_moment = fmean((value - mean) ** 2 for value in values)
    if second_moment == 0:
        return None
    fourth_moment = fmean((value - mean) ** 4 for value in values)
    biased_excess = fourth_moment / second_moment**2 - 3.0
    return (count - 1) / ((count - 2) * (count - 3)) * ((count + 1) * biased_excess + 6.0)


def empirical_tail_ratio(values: list[float]) -> float | None:
    if len(values) < MINIMUM_TAIL_OBSERVATIONS:
        return None
    lower = float(np.quantile(values, 0.05, method="linear"))
    upper = float(np.quantile(values, 0.95, method="linear"))
    return abs(upper / lower) if lower != 0 else None


def _annualized_sharpe(values: list[float]) -> float | None:
    if len(values) < MINIMUM_SHARPE_OBSERVATIONS:
        return None
    excess_returns = [value - ASSUMED_DAILY_RISK_FREE_RATE for value in values]
    volatility = stdev(excess_returns)
    if volatility == 0:
        return None
    return fmean(excess_returns) / volatility * sqrt(TRADING_PERIODS_PER_YEAR)


def _probabilistic_sharpe(values: list[float]) -> float | None:
    if len(values) < MINIMUM_SHARPE_OBSERVATIONS:
        return None
    excess_returns = [value - ASSUMED_DAILY_RISK_FREE_RATE for value in values]
    volatility = stdev(excess_returns)
    skew = sample_skew(excess_returns)
    excess_kurtosis = sample_excess_kurtosis(excess_returns)
    if volatility == 0 or skew is None or excess_kurtosis is None:
        return None

    periodic_sharpe = fmean(excess_returns) / volatility
    pearson_kurtosis = excess_kurtosis + 3.0
    estimator_variance = (
        1.0 - skew * periodic_sharpe + ((pearson_kurtosis - 1.0) / 4.0) * periodic_sharpe**2
    )
    if estimator_variance <= 0:
        return None
    z_score = periodic_sharpe * sqrt(len(excess_returns) - 1) / sqrt(estimator_variance)
    return 0.5 * (1.0 + erf(z_score / sqrt(2.0)))


def build_assumed_risk_free_metrics(daily_values: list[float]) -> list[TearSheetMetric]:
    sharpe = _annualized_sharpe(daily_values)
    probabilistic_sharpe = _probabilistic_sharpe(daily_values)
    rolling_sharpe = (
        _annualized_sharpe(daily_values[-ROLLING_SHARPE_OBSERVATIONS:])
        if len(daily_values) >= ROLLING_SHARPE_OBSERVATIONS
        else None
    )
    assumption_detail = (
        "Uses a fixed 4.00% annual effective risk-free rate, converted geometrically "
        "to each of 252 return periods; this is an assumption, not sourced market data."
    )
    return [
        metric(
            "risk_free_rate_assumption",
            "Risk-free rate assumption",
            "risk_adjusted",
            "percent",
            value=ASSUMED_ANNUAL_RISK_FREE_RATE,
            detail=assumption_detail,
        ),
        metric(
            "sharpe",
            "Sharpe ratio",
            "risk_adjusted",
            "ratio",
            value=sharpe,
            status=(
                "available"
                if sharpe is not None
                else "insufficient_history"
                if len(daily_values) < MINIMUM_SHARPE_OBSERVATIONS
                else "not_derivable"
            ),
            detail=(
                assumption_detail
                + " Annualizes mean daily excess return divided by sample volatility."
            ),
        ),
        metric(
            "probabilistic_sharpe",
            "Probabilistic Sharpe",
            "risk_adjusted",
            "percent",
            value=probabilistic_sharpe,
            status=(
                "available"
                if probabilistic_sharpe is not None
                else "insufficient_history"
                if len(daily_values) < MINIMUM_SHARPE_OBSERVATIONS
                else "not_derivable"
            ),
            detail=(
                assumption_detail
                + " Estimates the probability that periodic Sharpe exceeds zero, adjusted "
                "for sample length, skew, and kurtosis under an IID approximation."
            ),
        ),
        metric(
            "rolling_sharpe",
            "Latest rolling Sharpe (252)",
            "risk_adjusted",
            "ratio",
            value=rolling_sharpe,
            status=(
                "available"
                if rolling_sharpe is not None
                else "insufficient_history"
                if len(daily_values) < ROLLING_SHARPE_OBSERVATIONS
                else "not_derivable"
            ),
            detail=(assumption_detail + " Uses the latest 252 reviewed return observations."),
        ),
    ]


def _streaks(values: list[float]) -> tuple[int, int]:
    longest_win = 0
    longest_loss = 0
    current_win = 0
    current_loss = 0
    for value in values:
        if value > 0:
            current_win += 1
            current_loss = 0
        elif value < 0:
            current_loss += 1
            current_win = 0
        else:
            current_win = 0
            current_loss = 0
        longest_win = max(longest_win, current_win)
        longest_loss = max(longest_loss, current_loss)
    return longest_win, longest_loss


def _win_rate(values: list[float]) -> float | None:
    positive = sum(value > 0 for value in values)
    negative = sum(value < 0 for value in values)
    denominator = positive + negative
    return positive / denominator if denominator else None


def build_period_metrics(
    daily_values: list[float],
    monthly_values: list[float],
    quarterly_values: list[float],
    yearly_values: list[float],
) -> list[TearSheetMetric]:
    period_detail = "Counts return intervals, not trades; zero-return intervals are excluded."
    longest_wins, longest_losses = _streaks(daily_values)
    positive_daily = [value for value in daily_values if value > 0]
    negative_daily = [value for value in daily_values if value < 0]
    positive_monthly = [value for value in monthly_values if value > 0]
    negative_monthly = [value for value in monthly_values if value < 0]

    payoff_ratio = (
        fmean(positive_daily) / abs(fmean(negative_daily))
        if positive_daily and negative_daily and fmean(negative_daily) != 0
        else None
    )
    profit_factor = (
        sum(positive_daily) / abs(sum(negative_daily))
        if positive_daily and negative_daily and sum(negative_daily) != 0
        else None
    )
    gain_to_pain = (
        sum(daily_values) / abs(sum(negative_daily))
        if positive_daily and negative_daily and sum(negative_daily) != 0
        else None
    )
    monthly_win_rate = _win_rate(monthly_values) if len(monthly_values) >= 3 else None
    quarterly_win_rate = _win_rate(quarterly_values) if len(quarterly_values) >= 2 else None
    yearly_win_rate = _win_rate(yearly_values) if len(yearly_values) >= 2 else None
    daily_win_rate = _win_rate(daily_values)
    tail_ratio = empirical_tail_ratio(daily_values)
    composite_history_available = len(daily_values) >= MINIMUM_TAIL_OBSERVATIONS
    common_sense_ratio = (
        profit_factor * tail_ratio
        if composite_history_available and profit_factor is not None and tail_ratio is not None
        else None
    )
    cpc_index = (
        profit_factor * daily_win_rate * payoff_ratio
        if composite_history_available
        and profit_factor is not None
        and daily_win_rate is not None
        and payoff_ratio is not None
        else None
    )
    outlier_win_ratio = (
        float(np.quantile(daily_values, 0.99, method="linear")) / fmean(positive_daily)
        if composite_history_available and positive_daily
        else None
    )
    outlier_loss_ratio = (
        float(np.quantile(daily_values, 0.01, method="linear")) / fmean(negative_daily)
        if composite_history_available and negative_daily
        else None
    )
    monthly_gain_to_pain = (
        sum(monthly_values) / abs(sum(negative_monthly))
        if len(monthly_values) >= 3
        and positive_monthly
        and negative_monthly
        and sum(negative_monthly) != 0
        else None
    )

    return [
        metric(
            "positive_day_rate",
            "Positive day rate",
            "period_behavior",
            "percent",
            value=daily_win_rate,
            status="available" if daily_win_rate is not None else "not_derivable",
            detail=period_detail,
        ),
        metric(
            "positive_month_rate",
            "Positive month rate",
            "period_behavior",
            "percent",
            value=monthly_win_rate,
            status=(
                "available"
                if monthly_win_rate is not None
                else "insufficient_history"
                if len(monthly_values) < 3
                else "not_derivable"
            ),
            detail=period_detail + " Requires at least three complete calendar months.",
        ),
        metric(
            "positive_quarter_rate",
            "Positive quarter rate",
            "period_behavior",
            "percent",
            value=quarterly_win_rate,
            status=(
                "available"
                if quarterly_win_rate is not None
                else "insufficient_history"
                if len(quarterly_values) < 2
                else "not_derivable"
            ),
            detail=period_detail + " Requires at least two complete calendar quarters.",
        ),
        metric(
            "positive_year_rate",
            "Positive year rate",
            "period_behavior",
            "percent",
            value=yearly_win_rate,
            status=(
                "available"
                if yearly_win_rate is not None
                else "insufficient_history"
                if len(yearly_values) < 2
                else "not_derivable"
            ),
            detail=period_detail + " Requires at least two complete calendar years.",
        ),
        metric(
            "max_consecutive_positive_days",
            "Max consecutive positive days",
            "period_behavior",
            "count",
            value=float(longest_wins),
            detail=period_detail + " Zero returns reset a streak.",
        ),
        metric(
            "max_consecutive_negative_days",
            "Max consecutive negative days",
            "period_behavior",
            "count",
            value=float(longest_losses),
            detail=period_detail + " Zero returns reset a streak.",
        ),
        metric(
            "payoff_ratio",
            "Return-period payoff ratio",
            "period_behavior",
            "ratio",
            value=payoff_ratio,
            status="available" if payoff_ratio is not None else "not_derivable",
            detail=(
                "Average positive daily return divided by absolute average negative daily "
                "return; requires both. This is not a trade statistic."
            ),
        ),
        metric(
            "profit_factor",
            "Return-period profit factor",
            "period_behavior",
            "ratio",
            value=profit_factor,
            status="available" if profit_factor is not None else "not_derivable",
            detail=(
                "Sum of positive daily returns divided by absolute sum of negative daily "
                "returns; requires both. This is not a trade statistic."
            ),
        ),
        metric(
            "gain_to_pain_ratio",
            "Return-period gain-to-pain",
            "period_behavior",
            "ratio",
            value=gain_to_pain,
            status="available" if gain_to_pain is not None else "not_derivable",
            detail=(
                "Sum of daily returns divided by absolute sum of negative daily returns; "
                "requires positive and negative periods."
            ),
        ),
        metric(
            "monthly_gain_to_pain_ratio",
            "Monthly return-period gain-to-pain",
            "period_behavior",
            "ratio",
            value=monthly_gain_to_pain,
            status=(
                "available"
                if monthly_gain_to_pain is not None
                else "insufficient_history"
                if len(monthly_values) < 3
                else "not_derivable"
            ),
            detail=(
                "Sum of complete monthly returns divided by absolute summed negative "
                "complete-month returns; requires three months and both signs."
            ),
        ),
        metric(
            "common_sense_ratio",
            "Return-period Common Sense Ratio",
            "period_behavior",
            "ratio",
            value=common_sense_ratio,
            status=(
                "available"
                if common_sense_ratio is not None
                else "insufficient_history"
                if not composite_history_available
                else "not_derivable"
            ),
            detail=(
                "Return-period profit factor multiplied by the empirical daily tail ratio; "
                "requires 20 observations and both gain and loss periods."
            ),
        ),
        metric(
            "cpc_index",
            "Return-period CPC index",
            "period_behavior",
            "ratio",
            value=cpc_index,
            status=(
                "available"
                if cpc_index is not None
                else "insufficient_history"
                if not composite_history_available
                else "not_derivable"
            ),
            detail=(
                "Return-period profit factor multiplied by positive-period rate and payoff "
                "ratio; this is not a trade statistic."
            ),
        ),
        metric(
            "outlier_win_ratio",
            "Outlier positive-period ratio",
            "period_behavior",
            "ratio",
            value=outlier_win_ratio,
            status=(
                "available"
                if outlier_win_ratio is not None
                else "insufficient_history"
                if not composite_history_available
                else "not_derivable"
            ),
            detail="Daily 99th percentile divided by the mean positive daily return.",
        ),
        metric(
            "outlier_loss_ratio",
            "Outlier negative-period ratio",
            "period_behavior",
            "ratio",
            value=outlier_loss_ratio,
            status=(
                "available"
                if outlier_loss_ratio is not None
                else "insufficient_history"
                if not composite_history_available
                else "not_derivable"
            ),
            detail="Daily first percentile divided by the mean negative daily return.",
        ),
        metric(
            "average_up_month",
            "Average positive month",
            "period_behavior",
            "percent",
            value=fmean(positive_monthly) if positive_monthly else None,
            status="available" if positive_monthly else "not_derivable",
            detail="Arithmetic mean of positive complete calendar-month returns.",
        ),
        metric(
            "average_down_month",
            "Average negative month",
            "period_behavior",
            "percent",
            value=fmean(negative_monthly) if negative_monthly else None,
            status="available" if negative_monthly else "not_derivable",
            detail="Arithmetic mean of negative complete calendar-month returns.",
        ),
    ]


def _beta(portfolio_values: list[float], benchmark_values: list[float]) -> float | None:
    if len(portfolio_values) < 2 or len(portfolio_values) != len(benchmark_values):
        return None
    try:
        benchmark_variance = covariance(benchmark_values, benchmark_values)
        if benchmark_variance == 0:
            return None
        return covariance(portfolio_values, benchmark_values) / benchmark_variance
    except StatisticsError:
        return None


def _missing_benchmark_metrics() -> list[TearSheetMetric]:
    benchmark_detail = "Requires an aligned daily total-return benchmark."
    return [
        *[
            metric(
                key,
                label,
                "relative",
                format,
                status="missing_benchmark",
                detail=benchmark_detail,
            )
            for key, label, format in [
                ("alpha", "Alpha", "percent"),
                ("beta", "Beta", "ratio"),
                ("correlation", "Correlation", "ratio"),
                ("r_squared", "R-squared", "ratio"),
                ("information_ratio", "Information ratio", "ratio"),
                ("rolling_beta", "Rolling beta", "ratio"),
                ("benchmark_return", "Benchmark return", "percent"),
                ("active_return", "Active return", "percent"),
            ]
        ],
        metric(
            "treynor_ratio",
            "Treynor ratio",
            "relative",
            "ratio",
            status="missing_benchmark",
            detail=(
                "Uses the fixed 4.00% annual effective risk-free assumption for excess "
                "return, but still requires an aligned daily total-return benchmark for beta."
            ),
        ),
    ]


def build_benchmark_metrics(
    portfolio_values: list[float],
    benchmark_values: list[float] | None,
    *,
    benchmark_detail: str = "",
) -> list[TearSheetMetric]:
    if benchmark_values is None or len(portfolio_values) != len(benchmark_values):
        return _missing_benchmark_metrics()

    observations = len(portfolio_values)
    portfolio_return = prod(1.0 + value for value in portfolio_values) - 1.0
    benchmark_return = prod(1.0 + value for value in benchmark_values) - 1.0
    active_return = (1.0 + portfolio_return) / (1.0 + benchmark_return) - 1.0
    sufficient = observations >= MINIMUM_RELATIVE_OBSERVATIONS
    beta = _beta(portfolio_values, benchmark_values) if sufficient else None

    correlation_value = None
    if sufficient:
        with suppress(StatisticsError):
            correlation_value = correlation(portfolio_values, benchmark_values)
    r_squared = correlation_value**2 if correlation_value is not None else None

    daily_alpha = None
    treynor = None
    if beta is not None:
        portfolio_excess = [value - ASSUMED_DAILY_RISK_FREE_RATE for value in portfolio_values]
        benchmark_excess = [value - ASSUMED_DAILY_RISK_FREE_RATE for value in benchmark_values]
        daily_alpha = fmean(portfolio_excess) - beta * fmean(benchmark_excess)
        if beta != 0:
            treynor = fmean(portfolio_excess) * TRADING_PERIODS_PER_YEAR / beta

    information_ratio = None
    if sufficient:
        active_daily = [
            portfolio - benchmark
            for portfolio, benchmark in zip(
                portfolio_values,
                benchmark_values,
                strict=True,
            )
        ]
        tracking_error = stdev(active_daily)
        if tracking_error > 1e-12:
            information_ratio = (
                fmean(active_daily) / tracking_error * sqrt(TRADING_PERIODS_PER_YEAR)
            )

    rolling_beta = (
        _beta(
            portfolio_values[-ROLLING_SHARPE_OBSERVATIONS:],
            benchmark_values[-ROLLING_SHARPE_OBSERVATIONS:],
        )
        if observations >= ROLLING_SHARPE_OBSERVATIONS
        else None
    )
    lineage = benchmark_detail or "Uses the configured aligned total-return benchmark."
    minimum_detail = (
        f"Requires at least {MINIMUM_RELATIVE_OBSERVATIONS} aligned daily return observations."
    )

    def relative_metric(
        key: str,
        label: str,
        format: TearSheetMetricFormat,
        value: float | None,
        detail: str,
    ) -> TearSheetMetric:
        return metric(
            key,
            label,
            "relative",
            format,
            value=value,
            status=(
                "available"
                if value is not None
                else "insufficient_history"
                if not sufficient
                else "not_derivable"
            ),
            detail=minimum_detail if not sufficient else f"{detail} {lineage}",
        )

    return [
        relative_metric(
            "alpha",
            "Alpha",
            "percent",
            daily_alpha * TRADING_PERIODS_PER_YEAR if daily_alpha is not None else None,
            (
                "Arithmetic Jensen alpha annualized over 252 periods using the fixed 4.00% "
                "annual effective risk-free assumption."
            ),
        ),
        relative_metric(
            "beta",
            "Beta",
            "ratio",
            beta,
            "Sample covariance with the benchmark divided by benchmark sample variance.",
        ),
        relative_metric(
            "correlation",
            "Correlation",
            "ratio",
            correlation_value,
            "Pearson correlation over identical aligned daily return intervals.",
        ),
        relative_metric(
            "r_squared",
            "R-squared",
            "ratio",
            r_squared,
            "Squared Pearson correlation over identical aligned daily intervals.",
        ),
        relative_metric(
            "information_ratio",
            "Information ratio",
            "ratio",
            information_ratio,
            "Mean arithmetic active daily return divided by tracking error, annualized.",
        ),
        metric(
            "rolling_beta",
            "Latest rolling beta (252)",
            "relative",
            "ratio",
            value=rolling_beta,
            status=(
                "available"
                if rolling_beta is not None
                else "insufficient_history"
                if observations < ROLLING_SHARPE_OBSERVATIONS
                else "not_derivable"
            ),
            detail=(
                f"Requires {ROLLING_SHARPE_OBSERVATIONS} aligned observations."
                if observations < ROLLING_SHARPE_OBSERVATIONS
                else f"Beta over the latest 252 aligned return intervals. {lineage}"
            ),
        ),
        metric(
            "benchmark_return",
            "Benchmark return",
            "relative",
            "percent",
            value=benchmark_return,
            detail=f"Compounds every aligned benchmark return interval. {lineage}",
        ),
        metric(
            "active_return",
            "Geometric active return",
            "relative",
            "percent",
            value=active_return,
            detail=(
                "Portfolio wealth divided by benchmark wealth minus one over the aligned "
                f"period. {lineage}"
            ),
        ),
        relative_metric(
            "treynor_ratio",
            "Treynor ratio",
            "ratio",
            treynor,
            (
                "Annualized arithmetic portfolio excess return divided by beta using the "
                "fixed 4.00% annual effective risk-free assumption."
            ),
        ),
    ]


def unavailable_input_metrics() -> list[TearSheetMetric]:
    target_detail = "Requires an aligned target-return series or minimum acceptable return."
    exposure_detail = "Cannot be inferred from account values or return observations."
    return [
        metric(
            "sortino",
            "Sortino ratio",
            "risk_adjusted",
            "ratio",
            status="missing_target",
            detail=target_detail,
        ),
        metric(
            "omega",
            "Omega ratio",
            "risk_adjusted",
            "ratio",
            status="missing_target",
            detail=target_detail,
        ),
        metric(
            "rolling_sortino",
            "Rolling Sortino",
            "risk_adjusted",
            "ratio",
            status="missing_target",
            detail=target_detail,
        ),
        metric(
            "time_in_market",
            "Time in market",
            "exposure",
            "percent",
            status="not_derivable",
            detail=exposure_detail,
        ),
        metric(
            "kelly_criterion",
            "Kelly criterion",
            "exposure",
            "percent",
            status="not_derivable",
            detail="Return observations are not independent bets or trade outcomes.",
        ),
        metric(
            "risk_of_ruin",
            "Risk of ruin",
            "exposure",
            "percent",
            status="not_derivable",
            detail="No trade-sizing, exposure, or independent-bet contract exists.",
        ),
    ]
