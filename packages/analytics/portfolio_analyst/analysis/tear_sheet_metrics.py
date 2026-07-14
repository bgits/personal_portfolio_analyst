from math import isfinite, sqrt
from statistics import fmean

from portfolio_analyst.types import (
    TearSheetMetric,
    TearSheetMetricFormat,
    TearSheetMetricStatus,
)

MINIMUM_TAIL_OBSERVATIONS = 20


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

    return [
        metric(
            "positive_day_rate",
            "Positive day rate",
            "period_behavior",
            "percent",
            value=_win_rate(daily_values),
            status="available" if _win_rate(daily_values) is not None else "not_derivable",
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


def unavailable_input_metrics() -> list[TearSheetMetric]:
    risk_free_detail = "Requires aligned daily risk-free returns; zero is not assumed."
    target_detail = "Requires an aligned target-return series or minimum acceptable return."
    benchmark_detail = "Requires an aligned daily total-return benchmark."
    exposure_detail = "Cannot be inferred from account values or return observations."
    return [
        metric(
            "sharpe",
            "Sharpe ratio",
            "risk_adjusted",
            "ratio",
            status="missing_risk_free",
            detail=risk_free_detail,
        ),
        metric(
            "probabilistic_sharpe",
            "Probabilistic Sharpe",
            "risk_adjusted",
            "percent",
            status="missing_risk_free",
            detail=risk_free_detail,
        ),
        metric(
            "rolling_sharpe",
            "Rolling Sharpe",
            "risk_adjusted",
            "ratio",
            status="missing_risk_free",
            detail=risk_free_detail,
        ),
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
                "Requires both an aligned daily total-return benchmark for beta and "
                "aligned daily risk-free returns for excess return."
            ),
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
