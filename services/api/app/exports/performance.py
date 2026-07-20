from __future__ import annotations

from collections.abc import Iterable
from datetime import date

from portfolio_analyst.types import (
    DailyReturnSeries,
    DashboardData,
    PassiveReplicaPoint,
    TearSheetCalendarComparison,
    TearSheetCalendarReturn,
    TearSheetMetric,
    TearSheetTrailingReturn,
)

from app.exports.csv_format import CsvCell, build_csv, joined_text

DAILY_PERFORMANCE_HEADERS = [
    "valuation_date",
    "account_value",
    "external_flow",
    "portfolio_daily_return",
    "portfolio_cumulative_return",
    "portfolio_evidence_status",
    "benchmark_price_as_of",
    "benchmark_daily_return",
    "benchmark_cumulative_return",
    "portfolio_drawdown",
    "benchmark_drawdown",
    "active_daily_return",
    "cumulative_active_return",
    "volatility_matched_portfolio_cumulative_return",
    "rolling_beta_126",
    "rolling_beta_252",
    "rolling_return_252",
    "rolling_volatility_63",
    "rolling_volatility_126",
    "benchmark_rolling_volatility_126",
    "rolling_sharpe_126",
    "benchmark_rolling_sharpe_126",
    "passive_replica_cumulative_return",
    "passive_replica_benchmark_cumulative_return",
    "passive_replica_volatility_matched_portfolio_cumulative_return",
    "passive_replica_phase",
]


def build_account_balances_csv(daily_returns: DailyReturnSeries) -> str:
    return build_csv(
        ["date", "account_balance"],
        [
            [point.valuation_date, point.account_value]
            for point in sorted(daily_returns.points, key=lambda item: item.valuation_date)
        ],
    )


def _replica_phase(data: DashboardData, observation_date: date) -> str:
    replica = data.passive_replica
    if replica.holdout_start_date is not None and observation_date >= replica.holdout_start_date:
        return "holdout"
    if (
        replica.training_start_date is not None
        and replica.training_end_date is not None
        and replica.training_start_date <= observation_date <= replica.training_end_date
    ):
        return "training"
    return ""


def _replica_points(data: DashboardData) -> dict[date, PassiveReplicaPoint]:
    points = data.passive_replica.full_points or data.passive_replica.points
    return {point.observation_date: point for point in points}


def build_daily_performance_csv(data: DashboardData) -> str:
    benchmark_points = {point.valuation_date: point for point in data.benchmark.points}
    tear_sheet_points = {point.valuation_date: point for point in data.tear_sheet.daily_points}
    replica_points = _replica_points(data)
    rows: list[list[CsvCell]] = []
    for point in sorted(data.daily_returns.points, key=lambda item: item.valuation_date):
        benchmark = benchmark_points.get(point.valuation_date)
        tear_sheet = tear_sheet_points.get(point.valuation_date)
        replica = replica_points.get(point.valuation_date)
        rows.append(
            [
                point.valuation_date,
                point.account_value,
                point.external_flow,
                point.daily_return,
                point.cumulative_return,
                point.evidence_status,
                benchmark.price_as_of if benchmark else None,
                benchmark.daily_return if benchmark else None,
                benchmark.cumulative_return if benchmark else None,
                tear_sheet.drawdown if tear_sheet else None,
                tear_sheet.benchmark_drawdown if tear_sheet else None,
                tear_sheet.active_daily_return if tear_sheet else None,
                tear_sheet.cumulative_active_return if tear_sheet else None,
                tear_sheet.volatility_matched_cumulative_return if tear_sheet else None,
                tear_sheet.rolling_beta_126 if tear_sheet else None,
                tear_sheet.rolling_beta_252 if tear_sheet else None,
                tear_sheet.rolling_return_252 if tear_sheet else None,
                tear_sheet.rolling_volatility_63 if tear_sheet else None,
                tear_sheet.rolling_volatility_126 if tear_sheet else None,
                tear_sheet.benchmark_rolling_volatility_126 if tear_sheet else None,
                tear_sheet.rolling_sharpe_126 if tear_sheet else None,
                tear_sheet.benchmark_rolling_sharpe_126 if tear_sheet else None,
                replica.replica_cumulative_return if replica else None,
                replica.benchmark_cumulative_return if replica else None,
                (
                    replica.portfolio_volatility_matched_to_replica_cumulative_return
                    if replica
                    else None
                ),
                _replica_phase(data, point.valuation_date) if replica else "",
            ]
        )
    return build_csv(DAILY_PERFORMANCE_HEADERS, rows)


def _metric_rows(
    strategy: Iterable[TearSheetMetric],
    benchmark: Iterable[TearSheetMetric],
) -> list[list[CsvCell]]:
    strategy_rows = list(strategy)
    benchmark_rows = list(benchmark)
    benchmark_by_key = {item.key: item for item in benchmark_rows}
    rows: list[list[CsvCell]] = []
    seen: set[str] = set()
    for item in strategy_rows:
        comparison = benchmark_by_key.get(item.key)
        rows.append(
            [
                item.key,
                item.label,
                item.group,
                item.format,
                item.value,
                item.status,
                item.detail,
                comparison.value if comparison else None,
                comparison.status if comparison else None,
                comparison.detail if comparison else None,
            ]
        )
        seen.add(item.key)
    for item in benchmark_rows:
        if item.key in seen:
            continue
        rows.append(
            [
                item.key,
                item.label,
                item.group,
                item.format,
                None,
                None,
                None,
                item.value,
                item.status,
                item.detail,
            ]
        )
    return rows


def _trailing_rows(
    strategy: Iterable[TearSheetTrailingReturn],
    benchmark: Iterable[TearSheetTrailingReturn],
) -> list[list[CsvCell]]:
    benchmark_by_key = {item.key: item for item in benchmark}
    rows: list[list[CsvCell]] = []
    for item in strategy:
        comparison = benchmark_by_key.get(item.key)
        rows.append(
            [
                item.key,
                item.label,
                item.start_date,
                item.end_date,
                item.return_value,
                item.observations,
                item.annualized,
                item.status,
                item.detail,
                comparison.return_value if comparison else None,
                comparison.observations if comparison else None,
                comparison.status if comparison else None,
                comparison.detail if comparison else None,
            ]
        )
    return rows


def _calendar_rows(
    period_type: str,
    strategy: Iterable[TearSheetCalendarReturn],
    comparisons: Iterable[TearSheetCalendarComparison],
) -> list[list[CsvCell]]:
    comparison_by_period = {(item.year, item.month): item for item in comparisons}
    rows: list[list[CsvCell]] = []
    for item in strategy:
        comparison = comparison_by_period.get((item.year, item.month))
        rows.append(
            [
                period_type,
                item.period_end,
                item.year,
                item.month,
                item.return_value,
                comparison.benchmark_return if comparison else None,
                comparison.arithmetic_active_return if comparison else None,
                comparison.geometric_active_return if comparison else None,
                comparison.multiplier if comparison else None,
                comparison.outcome if comparison else None,
                item.observations,
                item.is_partial,
            ]
        )
    return rows


def build_performance_files(data: DashboardData) -> dict[str, str]:
    summary = data.performance
    tear_sheet = data.tear_sheet
    performance_summary = build_csv(
        [
            "available",
            "methodology",
            "detail",
            "periods",
            "cumulative_return",
            "annualized_return",
            "annualized_volatility",
            "max_drawdown",
            "benchmark_return",
            "daily_evidence_status",
            "daily_start_date",
            "daily_end_date",
            "daily_observations",
            "daily_return_observations",
            "external_flow_dates",
            "benchmark_available",
            "benchmark_symbol",
            "comparison_available",
            "comparison_detail",
        ],
        [
            [
                summary.available,
                summary.methodology,
                summary.detail,
                summary.periods,
                summary.cumulative_return,
                summary.annualized_return,
                summary.annualized_volatility,
                summary.max_drawdown,
                summary.benchmark_return,
                data.daily_returns.evidence_status,
                data.daily_returns.start_date,
                data.daily_returns.end_date,
                data.daily_returns.observations,
                data.daily_returns.return_observations,
                data.daily_returns.external_flow_dates,
                data.benchmark.available,
                data.benchmark.symbol,
                tear_sheet.comparison_available,
                tear_sheet.comparison_detail,
            ]
        ],
    )
    legacy_monthly = build_csv(
        [
            "period_end",
            "period_return",
            "cumulative_return",
            "benchmark_cumulative_return",
        ],
        [
            [
                point.period_end,
                point.period_return,
                point.cumulative_return,
                point.benchmark_cumulative_return,
            ]
            for point in summary.points
        ],
    )
    metrics = build_csv(
        [
            "metric_key",
            "label",
            "group",
            "format",
            "strategy_value",
            "strategy_status",
            "strategy_detail",
            "benchmark_value",
            "benchmark_status",
            "benchmark_detail",
        ],
        _metric_rows(tear_sheet.metrics, tear_sheet.benchmark_metrics),
    )
    trailing = build_csv(
        [
            "horizon_key",
            "label",
            "start_date",
            "end_date",
            "strategy_return",
            "strategy_observations",
            "annualized",
            "strategy_status",
            "strategy_detail",
            "benchmark_return",
            "benchmark_observations",
            "benchmark_status",
            "benchmark_detail",
        ],
        _trailing_rows(tear_sheet.trailing_returns, tear_sheet.benchmark_trailing_returns),
    )
    calendar = build_csv(
        [
            "period_type",
            "period_end",
            "year",
            "month",
            "strategy_return",
            "benchmark_return",
            "arithmetic_active_return",
            "geometric_active_return",
            "multiplier",
            "outcome",
            "observations",
            "is_partial",
        ],
        [
            *_calendar_rows(
                "monthly",
                tear_sheet.monthly_returns,
                tear_sheet.monthly_comparisons,
            ),
            *_calendar_rows(
                "annual",
                tear_sheet.annual_returns,
                tear_sheet.annual_comparisons,
            ),
        ],
    )
    drawdowns = build_csv(
        [
            "started",
            "trough",
            "recovered",
            "depth",
            "days_to_trough",
            "recovery_days",
            "total_days",
            "ongoing",
        ],
        [
            [
                item.started,
                item.trough,
                item.recovered,
                item.depth,
                item.days_to_trough,
                item.recovery_days,
                item.total_days,
                item.ongoing,
            ]
            for item in tear_sheet.worst_drawdowns
        ],
    )
    distributions = build_csv(
        [
            "horizon",
            "label",
            "observations",
            "status",
            "detail",
            "minimum",
            "q1",
            "median",
            "q3",
            "maximum",
        ],
        [
            [
                item.horizon,
                item.label,
                item.observations,
                item.status,
                item.detail,
                item.minimum,
                item.q1,
                item.median,
                item.q3,
                item.maximum,
            ]
            for item in tear_sheet.distributions
        ],
    )
    histogram_rows: list[list[CsvCell]] = [
        ["strategy_monthly", item.lower_bound, item.upper_bound, item.count, None]
        for item in tear_sheet.monthly_histogram
    ]
    histogram_rows.extend(
        [
            "comparison_monthly",
            item.lower_bound,
            item.upper_bound,
            item.strategy_count,
            item.benchmark_count,
        ]
        for item in tear_sheet.comparison_monthly_histogram
    )
    histograms = build_csv(
        ["scope", "lower_bound", "upper_bound", "strategy_count", "benchmark_count"],
        histogram_rows,
    )
    extremes = build_csv(
        ["horizon", "direction", "period_end", "return_value", "is_partial"],
        [
            [
                item.horizon,
                item.direction,
                item.period_end,
                item.return_value,
                item.is_partial,
            ]
            for item in tear_sheet.extremes
        ],
    )
    gates = build_csv(
        ["gate_key", "label", "available", "detail", "affected_metrics"],
        [
            [
                item.key,
                item.label,
                item.available,
                item.detail,
                joined_text(item.affected_metrics),
            ]
            for item in tear_sheet.gates
        ],
    )
    daily_return_issues = build_csv(
        ["code", "severity", "message", "field", "row"],
        [
            [item.code, item.severity, item.message, item.field, item.row]
            for item in data.daily_returns.issues
        ],
    )
    return {
        "daily_performance.csv": build_daily_performance_csv(data),
        "daily_return_issues.csv": daily_return_issues,
        "performance_summary.csv": performance_summary,
        "legacy_monthly_performance.csv": legacy_monthly,
        "performance_metrics.csv": metrics,
        "trailing_returns.csv": trailing,
        "calendar_returns.csv": calendar,
        "drawdowns.csv": drawdowns,
        "return_distributions.csv": distributions,
        "return_histograms.csv": histograms,
        "return_extremes.csv": extremes,
        "performance_gates.csv": gates,
    }
