from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from itertools import combinations
from math import prod, sqrt

import numpy as np
from scipy.optimize import minimize

from portfolio_analyst.analysis.factor_public_sources import PublicFactorObservation
from portfolio_analyst.analysis.tear_sheet import calculate_return_path_metrics
from portfolio_analyst.analysis.tear_sheet_periods import volatility_match_scale
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    DailyReturnSeries,
    PassiveReplicaAnalysis,
    PassiveReplicaCatalogItem,
    PassiveReplicaComparisonMetric,
    PassiveReplicaDiagnostics,
    PassiveReplicaFactorLoading,
    PassiveReplicaGate,
    PassiveReplicaPoint,
    PassiveReplicaWeight,
    ReplicaFactorKey,
)

PASSIVE_REPLICA_MODEL_ID = "historical_factor_replica_v1"
PASSIVE_REPLICA_FORMULA_VERSION = "ff6_frozen_path_v3"
MINIMUM_COMMON_INTERVALS = 252
MINIMUM_HOLDOUT_INTERVALS = 63
TRAINING_SHARE = 0.75
MAXIMUM_PROXY_COUNT = 5
MINIMUM_SELECTED_WEIGHT = 0.05
TRACKING_ERROR_OBJECTIVE_WEIGHT = 0.05
ADDITIONAL_PROXY_PENALTY = 0.002

FACTOR_KEYS: tuple[ReplicaFactorKey, ...] = (
    "market",
    "size",
    "value",
    "profitability",
    "investment",
    "momentum",
)
FACTOR_LABELS: dict[ReplicaFactorKey, str] = {
    "market": "Market",
    "size": "Size",
    "value": "Value",
    "profitability": "Profitability",
    "investment": "Investment",
    "momentum": "Momentum",
}


class PassiveReplicaError(ValueError):
    def __init__(
        self,
        code: str,
        detail: str,
        *,
        gate: PassiveReplicaGate,
        retryable: bool = False,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.gate = gate
        self.retryable = retryable


@dataclass(frozen=True)
class _AlignedInterval:
    start_date: date
    end_date: date
    portfolio_return: float
    candidate_returns: np.ndarray
    factors: PublicFactorObservation


@dataclass(frozen=True)
class _SubsetSolution:
    objective: float
    indices: tuple[int, ...]
    weights: np.ndarray


@dataclass(frozen=True)
class _PerformanceInterval:
    start_date: date
    end_date: date
    portfolio_return: float
    replica_return: float
    benchmark_return: float | None


def unavailable_passive_replica(
    detail: str = "Build a passive replica after reviewed daily return evidence is available.",
    *,
    gate: PassiveReplicaGate = "not_generated",
) -> PassiveReplicaAnalysis:
    return PassiveReplicaAnalysis(
        available=False,
        gate=gate,
        methodology="Unavailable",
        detail=detail,
    )


def _price_map(points: list[BenchmarkPricePoint], symbol: str) -> dict[date, float]:
    ordered = sorted(points, key=lambda point: point.price_date)
    dates = [point.price_date for point in ordered]
    if len(dates) != len(set(dates)):
        raise PassiveReplicaError(
            "candidate_price_dates_duplicated",
            f"Cached adjusted-close dates are duplicated for {symbol}.",
            gate="source_unavailable",
        )
    if not ordered:
        raise PassiveReplicaError(
            "candidate_price_history_missing",
            f"No normalized adjusted-close history is available for {symbol}.",
            gate="source_unavailable",
            retryable=True,
        )
    return {point.price_date: point.adjusted_close for point in ordered}


def _compound_portfolio_interval(
    returns_by_date: dict[date, float],
    start_date: date,
    end_date: date,
) -> float | None:
    values = [
        value
        for observation_date, value in returns_by_date.items()
        if start_date < observation_date <= end_date
    ]
    if not values:
        return None
    result = prod(1.0 + value for value in values) - 1.0
    return float(result) if np.isfinite(result) and result > -1.0 else None


def _aligned_intervals(
    series: DailyReturnSeries,
    candidate_prices: dict[str, list[BenchmarkPricePoint]],
    factor_points: list[PublicFactorObservation],
    candidates: list[PassiveReplicaCatalogItem],
) -> list[_AlignedInterval]:
    if not series.available or not series.start_date or not series.end_date:
        raise PassiveReplicaError(
            "daily_returns_unavailable",
            (
                "A complete daily return series from reviewed account evidence or an "
                "explicitly labeled historical simulation is required."
            ),
            gate="missing_daily_returns",
        )
    returns_by_date = {
        point.valuation_date: point.daily_return
        for point in series.points
        if point.daily_return is not None
    }
    valuation_dates = {point.valuation_date for point in series.points}
    if len(valuation_dates) != len(series.points):
        raise PassiveReplicaError(
            "daily_return_dates_duplicated",
            "The reviewed daily return series contains duplicated valuation dates.",
            gate="missing_daily_returns",
        )

    price_by_symbol = {
        candidate.symbol: _price_map(candidate_prices.get(candidate.symbol, []), candidate.symbol)
        for candidate in candidates
    }
    factors = sorted(
        (
            point
            for point in factor_points
            if series.start_date <= point.observation_date <= series.end_date
        ),
        key=lambda point: point.observation_date,
    )
    factor_dates = [point.observation_date for point in factors]
    if len(factor_dates) != len(set(factor_dates)):
        raise PassiveReplicaError(
            "factor_dates_duplicated",
            "The public factor-return series contains duplicated observation dates.",
            gate="source_unavailable",
        )
    if not factors:
        raise PassiveReplicaError(
            "factor_history_missing",
            "No public factor-return observations overlap the reviewed return period.",
            gate="source_unavailable",
            retryable=True,
        )

    factor_by_date = {point.observation_date: point for point in factors}
    common_dates = {
        observation_date
        for observation_date in factor_dates
        if observation_date in valuation_dates
        and all(observation_date in price_by_symbol[item.symbol] for item in candidates)
    }
    intervals: list[_AlignedInterval] = []
    for previous_date, current_date in zip(factor_dates, factor_dates[1:], strict=False):
        if previous_date not in common_dates or current_date not in common_dates:
            continue
        portfolio_return = _compound_portfolio_interval(
            returns_by_date,
            previous_date,
            current_date,
        )
        if portfolio_return is None:
            continue
        candidate_returns = np.asarray(
            [
                price_by_symbol[item.symbol][current_date]
                / price_by_symbol[item.symbol][previous_date]
                - 1.0
                for item in candidates
            ],
            dtype=float,
        )
        if (
            not np.all(np.isfinite(candidate_returns))
            or np.any(candidate_returns <= -1.0)
            or not np.isfinite(portfolio_return)
        ):
            continue
        intervals.append(
            _AlignedInterval(
                start_date=previous_date,
                end_date=current_date,
                portfolio_return=portfolio_return,
                candidate_returns=candidate_returns,
                factors=factor_by_date[current_date],
            )
        )
    return intervals


def _factor_design(intervals: list[_AlignedInterval]) -> tuple[np.ndarray, np.ndarray]:
    design = np.asarray(
        [
            [
                interval.factors.market_excess,
                interval.factors.size,
                interval.factors.value,
                interval.factors.profitability,
                interval.factors.investment,
                interval.factors.momentum,
            ]
            for interval in intervals
        ],
        dtype=float,
    )
    risk_free = np.asarray([interval.factors.risk_free for interval in intervals], dtype=float)
    return np.column_stack((np.ones(len(intervals)), design)), risk_free


def _loadings(
    returns: np.ndarray,
    design: np.ndarray,
    risk_free: np.ndarray,
) -> np.ndarray:
    if design.shape[0] != len(returns) or len(risk_free) != len(returns):
        raise PassiveReplicaError(
            "factor_alignment_invalid",
            "The aligned return and factor arrays have inconsistent lengths.",
            gate="source_unavailable",
        )
    if np.linalg.matrix_rank(design) != design.shape[1]:
        raise PassiveReplicaError(
            "factor_design_singular",
            "The common training factor design is singular and cannot support a stable fit.",
            gate="insufficient_history",
        )
    coefficients, _, _, _ = np.linalg.lstsq(design, returns - risk_free, rcond=None)
    output = np.asarray(coefficients[1:], dtype=float)
    if output.shape != (len(FACTOR_KEYS),) or not np.all(np.isfinite(output)):
        raise PassiveReplicaError(
            "factor_fit_invalid",
            "The historical factor-loading fit produced invalid coefficients.",
            gate="solver_failed",
        )
    return output


def _solve_replica(
    portfolio_loadings: np.ndarray,
    candidate_loadings: np.ndarray,
    portfolio_returns: np.ndarray,
    candidate_returns: np.ndarray,
) -> np.ndarray:
    candidate_count = candidate_loadings.shape[1]
    portfolio_variance = max(float(np.var(portfolio_returns)), 1e-10)
    best: _SubsetSolution | None = None

    for subset_size in range(1, min(MAXIMUM_PROXY_COUNT, candidate_count) + 1):
        for indices in combinations(range(candidate_count), subset_size):
            subset_loadings = candidate_loadings[:, indices]
            subset_returns = candidate_returns[:, indices]

            def objective(
                weights: np.ndarray,
                subset_loadings: np.ndarray = subset_loadings,
                subset_returns: np.ndarray = subset_returns,
                subset_size: int = subset_size,
            ) -> float:
                factor_loss = float(
                    np.mean(np.square(subset_loadings @ weights - portfolio_loadings))
                )
                tracking_loss = float(
                    np.mean(np.square(subset_returns @ weights - portfolio_returns))
                    / portfolio_variance
                )
                return (
                    factor_loss
                    + TRACKING_ERROR_OBJECTIVE_WEIGHT * tracking_loss
                    + ADDITIONAL_PROXY_PENALTY * (subset_size - 1)
                )

            if subset_size == 1:
                result_weights = np.ones(1, dtype=float)
                result_objective = objective(result_weights)
                success = True
            else:
                result = minimize(
                    objective,
                    np.full(subset_size, 1.0 / subset_size, dtype=float),
                    method="SLSQP",
                    bounds=[(MINIMUM_SELECTED_WEIGHT, 1.0)] * subset_size,
                    constraints=[{"type": "eq", "fun": lambda weights: float(weights.sum() - 1)}],
                    options={"ftol": 1e-12, "maxiter": 500},
                )
                result_weights = np.asarray(result.x, dtype=float)
                result_objective = float(result.fun)
                success = bool(result.success)
            if (
                not success
                or not np.isfinite(result_objective)
                or not np.all(np.isfinite(result_weights))
                or abs(float(result_weights.sum()) - 1.0) > 1e-7
                or np.any(result_weights < MINIMUM_SELECTED_WEIGHT - 1e-7)
            ):
                continue
            solution = _SubsetSolution(result_objective, indices, result_weights)
            if best is None or solution.objective < best.objective - 1e-12:
                best = solution

    if best is None:
        raise PassiveReplicaError(
            "replica_solver_failed",
            "No valid long-only passive-replica solution satisfied the subset constraints.",
            gate="solver_failed",
        )
    weights = np.zeros(candidate_count, dtype=float)
    for index, value in zip(best.indices, best.weights, strict=True):
        weights[index] = value
    if (
        abs(float(weights.sum()) - 1.0) > 1e-8
        or np.any(weights < -1e-10)
        or np.count_nonzero(weights > 1e-8) > MAXIMUM_PROXY_COUNT
    ):
        raise PassiveReplicaError(
            "replica_post_validation_failed",
            "The passive-replica solution failed post-solve validation.",
            gate="solver_failed",
        )
    return weights


def _tracking_error(portfolio: np.ndarray, replica: np.ndarray) -> float:
    difference = portfolio - replica
    return float(np.std(difference, ddof=1) * sqrt(252))


def _performance_intervals(
    series: DailyReturnSeries,
    candidate_prices: dict[str, list[BenchmarkPricePoint]],
    candidates: list[PassiveReplicaCatalogItem],
    weights: np.ndarray,
) -> list[_PerformanceInterval]:
    """Build the frozen path without requiring post-fit factor observations."""
    selected_indices = [index for index, weight in enumerate(weights) if weight > 1e-8]
    spy_index = next(
        (index for index, candidate in enumerate(candidates) if candidate.symbol == "SPY"),
        None,
    )
    required_indices = sorted(
        set(selected_indices) | ({spy_index} if spy_index is not None else set())
    )
    price_by_index = {
        index: _price_map(
            candidate_prices.get(candidates[index].symbol, []),
            candidates[index].symbol,
        )
        for index in required_indices
    }
    returns_by_date = {
        point.valuation_date: point.daily_return
        for point in series.points
        if point.daily_return is not None
    }
    valuation_dates = sorted({point.valuation_date for point in series.points})
    common_dates = [
        observation_date
        for observation_date in valuation_dates
        if all(observation_date in price_by_index[index] for index in required_indices)
    ]
    output: list[_PerformanceInterval] = []
    for previous_date, current_date in zip(common_dates, common_dates[1:], strict=False):
        portfolio_return = _compound_portfolio_interval(
            returns_by_date,
            previous_date,
            current_date,
        )
        if portfolio_return is None:
            continue
        replica_return = sum(
            float(weights[index])
            * (price_by_index[index][current_date] / price_by_index[index][previous_date] - 1.0)
            for index in selected_indices
        )
        benchmark_return = (
            price_by_index[spy_index][current_date] / price_by_index[spy_index][previous_date] - 1.0
            if spy_index is not None
            else None
        )
        values = [portfolio_return, replica_return]
        if benchmark_return is not None:
            values.append(benchmark_return)
        if any(not np.isfinite(value) or value <= -1.0 for value in values):
            continue
        output.append(
            _PerformanceInterval(
                start_date=previous_date,
                end_date=current_date,
                portfolio_return=float(portfolio_return),
                replica_return=float(replica_return),
                benchmark_return=(
                    float(benchmark_return) if benchmark_return is not None else None
                ),
            )
        )
    return output


def _comparison_path(intervals: list[_PerformanceInterval]) -> list[PassiveReplicaPoint]:
    if not intervals:
        return []
    benchmark_available = all(interval.benchmark_return is not None for interval in intervals)
    portfolio_cumulative = 1.0
    replica_cumulative = 1.0
    benchmark_cumulative = 1.0
    portfolio_volatility_scale = volatility_match_scale(
        [interval.portfolio_return for interval in intervals],
        [interval.replica_return for interval in intervals],
    )
    portfolio_volatility_matched_cumulative = 1.0
    points = [
        PassiveReplicaPoint(
            observation_date=intervals[0].start_date,
            portfolio_cumulative_return=0.0,
            replica_cumulative_return=0.0,
            benchmark_cumulative_return=0.0 if benchmark_available else None,
            portfolio_volatility_matched_to_replica_cumulative_return=(
                0.0 if portfolio_volatility_scale is not None else None
            ),
        )
    ]
    for interval in intervals:
        portfolio_cumulative *= 1.0 + interval.portfolio_return
        replica_cumulative *= 1.0 + interval.replica_return
        if portfolio_volatility_scale is not None:
            portfolio_volatility_matched_cumulative *= (
                1.0 + interval.portfolio_return * portfolio_volatility_scale
            )
        if benchmark_available:
            benchmark_cumulative *= 1.0 + float(interval.benchmark_return)
        points.append(
            PassiveReplicaPoint(
                observation_date=interval.end_date,
                portfolio_cumulative_return=portfolio_cumulative - 1.0,
                replica_cumulative_return=replica_cumulative - 1.0,
                benchmark_cumulative_return=(
                    benchmark_cumulative - 1.0 if benchmark_available else None
                ),
                portfolio_volatility_matched_to_replica_cumulative_return=(
                    portfolio_volatility_matched_cumulative - 1.0
                    if portfolio_volatility_scale is not None
                    else None
                ),
            )
        )
    return points


def _returns_from_cumulative(values: np.ndarray) -> np.ndarray:
    wealth = 1.0 + values
    if len(wealth) < 2 or np.any(~np.isfinite(wealth)) or np.any(wealth <= 0):
        raise ValueError("Cumulative comparison paths must contain positive finite wealth")
    return wealth[1:] / wealth[:-1] - 1.0


def _with_replica_volatility_matched_path(
    points: list[PassiveReplicaPoint],
) -> list[PassiveReplicaPoint]:
    if not points or all(
        point.portfolio_volatility_matched_to_replica_cumulative_return is not None
        for point in points
    ):
        return points

    portfolio_path = np.asarray(
        [point.portfolio_cumulative_return for point in points], dtype=float
    )
    replica_path = np.asarray([point.replica_cumulative_return for point in points], dtype=float)
    try:
        portfolio_returns = _returns_from_cumulative(portfolio_path)
        replica_returns = _returns_from_cumulative(replica_path)
    except ValueError:
        return points
    scale = volatility_match_scale(portfolio_returns.tolist(), replica_returns.tolist())
    if scale is None:
        return points

    matched_wealth = 1.0
    matched_values = [0.0]
    for return_value in portfolio_returns:
        matched_wealth *= 1.0 + float(return_value) * scale
        matched_values.append(matched_wealth - 1.0)
    return [
        point.model_copy(
            update={"portfolio_volatility_matched_to_replica_cumulative_return": matched_value}
        )
        for point, matched_value in zip(points, matched_values, strict=True)
    ]


def passive_replica_with_derived_volatility_match(
    analysis: PassiveReplicaAnalysis,
) -> PassiveReplicaAnalysis:
    """Project the V3 matched-risk path for older stored replicas without refitting."""
    if not analysis.available:
        return analysis
    points = _with_replica_volatility_matched_path(analysis.points)
    full_points = _with_replica_volatility_matched_path(analysis.full_points)
    if points is analysis.points and full_points is analysis.full_points:
        return analysis
    return analysis.model_copy(update={"points": points, "full_points": full_points})


def _maximum_drawdown(values: np.ndarray) -> float:
    wealth = 1.0 + values
    running_peak = np.maximum.accumulate(wealth)
    return float(np.min(wealth / running_peak - 1.0))


def passive_replica_comparison_metrics(
    points: list[PassiveReplicaPoint],
) -> list[PassiveReplicaComparisonMetric]:
    """Build same-interval held-out statistics for portfolio, replica, and SPY."""
    if len(points) < 3:
        return []
    portfolio_path = np.asarray(
        [point.portfolio_cumulative_return for point in points], dtype=float
    )
    replica_path = np.asarray([point.replica_cumulative_return for point in points], dtype=float)
    benchmark_values = [point.benchmark_cumulative_return for point in points]
    benchmark_path = (
        np.asarray(benchmark_values, dtype=float)
        if all(value is not None for value in benchmark_values)
        else None
    )
    portfolio_returns = _returns_from_cumulative(portfolio_path)
    replica_returns = _returns_from_cumulative(replica_path)
    benchmark_returns = (
        _returns_from_cumulative(benchmark_path) if benchmark_path is not None else None
    )

    def volatility(values: np.ndarray) -> float:
        return float(np.std(values, ddof=1) * sqrt(252))

    def correlation(values: np.ndarray) -> float | None:
        if np.std(values) <= 1e-12 or np.std(portfolio_returns) <= 1e-12:
            return None
        return float(np.corrcoef(portfolio_returns, values)[0, 1])

    return [
        PassiveReplicaComparisonMetric(
            key="cumulative_return",
            label="Cumulative return",
            format="percent",
            benchmark_value=(float(benchmark_path[-1]) if benchmark_path is not None else None),
            replica_value=float(replica_path[-1]),
            portfolio_value=float(portfolio_path[-1]),
            detail="Geometric return over the identical held-out interval.",
        ),
        PassiveReplicaComparisonMetric(
            key="annualized_volatility",
            label="Annualized volatility",
            format="percent",
            benchmark_value=(
                volatility(benchmark_returns) if benchmark_returns is not None else None
            ),
            replica_value=volatility(replica_returns),
            portfolio_value=volatility(portfolio_returns),
            detail="Sample return volatility annualized by the square root of 252.",
        ),
        PassiveReplicaComparisonMetric(
            key="maximum_drawdown",
            label="Maximum drawdown",
            format="percent",
            benchmark_value=(
                _maximum_drawdown(benchmark_path) if benchmark_path is not None else None
            ),
            replica_value=_maximum_drawdown(replica_path),
            portfolio_value=_maximum_drawdown(portfolio_path),
            detail="Deepest peak-to-trough decline within the held-out path.",
        ),
        PassiveReplicaComparisonMetric(
            key="correlation_to_portfolio",
            label="Correlation to portfolio",
            format="ratio",
            benchmark_value=(
                correlation(benchmark_returns) if benchmark_returns is not None else None
            ),
            replica_value=correlation(replica_returns),
            portfolio_value=(1.0 if np.std(portfolio_returns) > 1e-12 else None),
            detail="Daily return correlation to the portfolio over the held-out interval.",
        ),
    ]


def build_passive_replica(
    series: DailyReturnSeries,
    candidate_prices: dict[str, list[BenchmarkPricePoint]],
    factor_points: list[PublicFactorObservation],
    candidates: list[PassiveReplicaCatalogItem],
    *,
    compilation_id: str,
    catalog_version: str,
    factor_source_version: str,
    generated_at: datetime | None = None,
) -> PassiveReplicaAnalysis:
    if len(candidates) < 2 or len({item.symbol for item in candidates}) != len(candidates):
        raise PassiveReplicaError(
            "candidate_catalog_invalid",
            "The governed passive-replica catalog must contain unique candidate symbols.",
            gate="source_unavailable",
        )
    intervals = _aligned_intervals(series, candidate_prices, factor_points, candidates)
    if len(intervals) < MINIMUM_COMMON_INTERVALS:
        raise PassiveReplicaError(
            "common_history_insufficient",
            (
                f"Passive replication requires at least {MINIMUM_COMMON_INTERVALS} common "
                f"factor intervals; {len(intervals)} are available."
            ),
            gate="insufficient_history",
        )

    training_count = int(len(intervals) * TRAINING_SHARE)
    factor_holdout_count = len(intervals) - training_count
    if training_count < MINIMUM_COMMON_INTERVALS - MINIMUM_HOLDOUT_INTERVALS or (
        factor_holdout_count < MINIMUM_HOLDOUT_INTERVALS
    ):
        raise PassiveReplicaError(
            "holdout_history_insufficient",
            "The common history cannot provide the required chronological training and "
            "holdout intervals.",
            gate="insufficient_history",
        )
    training = intervals[:training_count]
    factor_holdout = intervals[training_count:]
    training_design, training_risk_free = _factor_design(training)
    training_portfolio = np.asarray(
        [interval.portfolio_return for interval in training], dtype=float
    )
    training_candidates = np.vstack([interval.candidate_returns for interval in training])
    portfolio_loadings = _loadings(
        training_portfolio,
        training_design,
        training_risk_free,
    )
    candidate_loadings = np.column_stack(
        [
            _loadings(
                training_candidates[:, index],
                training_design,
                training_risk_free,
            )
            for index in range(len(candidates))
        ]
    )
    weights = _solve_replica(
        portfolio_loadings,
        candidate_loadings,
        training_portfolio,
        training_candidates,
    )
    replica_loadings = candidate_loadings @ weights

    training_replica = training_candidates @ weights
    freeze_date = factor_holdout[0].start_date
    performance_intervals = _performance_intervals(
        series,
        candidate_prices,
        candidates,
        weights,
    )
    holdout = [interval for interval in performance_intervals if interval.start_date >= freeze_date]
    if len(holdout) < MINIMUM_HOLDOUT_INTERVALS:
        raise PassiveReplicaError(
            "holdout_price_history_insufficient",
            "The frozen proxy mix does not have enough comparable post-fit price intervals.",
            gate="insufficient_history",
        )
    holdout_portfolio = np.asarray([interval.portfolio_return for interval in holdout], dtype=float)
    holdout_replica = np.asarray([interval.replica_return for interval in holdout], dtype=float)
    if np.std(holdout_portfolio) <= 1e-12 or np.std(holdout_replica) <= 1e-12:
        raise PassiveReplicaError(
            "holdout_variance_insufficient",
            "The chronological holdout does not contain enough return variation for validation.",
            gate="insufficient_history",
        )
    correlation = float(np.corrcoef(holdout_portfolio, holdout_replica)[0, 1])
    sum_squared_error = float(np.square(holdout_portfolio - holdout_replica).sum())
    total_sum_squares = float(
        np.square(holdout_portfolio - float(np.mean(holdout_portfolio))).sum()
    )
    if total_sum_squares <= 1e-16 or not np.isfinite(correlation):
        raise PassiveReplicaError(
            "holdout_diagnostics_invalid",
            "The chronological holdout cannot support correlation and R-squared diagnostics.",
            gate="insufficient_history",
        )
    r_squared = 1.0 - sum_squared_error / total_sum_squares
    portfolio_return = float(prod(1.0 + value for value in holdout_portfolio) - 1.0)
    replica_return = float(prod(1.0 + value for value in holdout_replica) - 1.0)
    residual_return = (1.0 + portfolio_return) / (1.0 + replica_return) - 1.0

    selected_weights = [
        PassiveReplicaWeight(
            symbol=candidate.symbol,
            name=candidate.name,
            category=candidate.category,
            weight=float(weights[index]),
            official_url=candidate.official_url,
        )
        for index, candidate in enumerate(candidates)
        if weights[index] > 1e-8
    ]
    factor_loadings = [
        PassiveReplicaFactorLoading(
            key=key,
            label=FACTOR_LABELS[key],
            portfolio_loading=float(portfolio_loadings[index]),
            replica_loading=float(replica_loadings[index]),
            difference=float(replica_loadings[index] - portfolio_loadings[index]),
        )
        for index, key in enumerate(FACTOR_KEYS)
    ]

    points = _comparison_path(holdout)
    full_points = _comparison_path(performance_intervals)
    benchmark_dated_returns = (
        [
            (interval.end_date, float(interval.benchmark_return))
            for interval in performance_intervals
        ]
        if all(interval.benchmark_return is not None for interval in performance_intervals)
        else None
    )
    full_period_metrics = calculate_return_path_metrics(
        [(interval.end_date, interval.replica_return) for interval in performance_intervals],
        performance_intervals[0].start_date,
        performance_intervals[-1].end_date,
        benchmark_dated_returns=benchmark_dated_returns,
        benchmark_detail=(
            "SPY adjusted returns over the identical passive-replica comparison interval."
        ),
    )
    full_period_portfolio_metrics = calculate_return_path_metrics(
        [(interval.end_date, interval.portfolio_return) for interval in performance_intervals],
        performance_intervals[0].start_date,
        performance_intervals[-1].end_date,
        benchmark_dated_returns=benchmark_dated_returns,
        benchmark_detail=(
            "SPY adjusted returns over the identical passive-replica comparison interval."
        ),
    )
    full_period_benchmark_metrics = (
        [
            metric
            for metric in calculate_return_path_metrics(
                benchmark_dated_returns,
                performance_intervals[0].start_date,
                performance_intervals[-1].end_date,
            )
            if metric.group != "relative"
        ]
        if benchmark_dated_returns is not None
        else []
    )

    generated_at = generated_at or datetime.now(UTC)
    return PassiveReplicaAnalysis(
        available=True,
        gate="ready",
        methodology="Historical factor-loading passive replica with a daily-rebalanced path",
        detail=(
            "Weights were selected from an earlier training interval and frozen before the "
            "chronological holdout. The complete path applies those weights as a constant-weight "
            "daily-rebalanced synthetic mix; its pre-freeze segment is an in-sample backcast. "
            "ETF proxies are research comparators, not recommendations."
        ),
        model_id=PASSIVE_REPLICA_MODEL_ID,
        formula_version=PASSIVE_REPLICA_FORMULA_VERSION,
        catalog_version=catalog_version,
        compilation_id=compilation_id,
        generated_at=generated_at,
        as_of_date=performance_intervals[-1].end_date,
        evidence_status=series.evidence_status,
        factor_source_version=factor_source_version,
        training_start_date=training[0].start_date,
        training_end_date=training[-1].end_date,
        training_observations=len(training),
        holdout_start_date=holdout[0].start_date,
        holdout_end_date=holdout[-1].end_date,
        holdout_observations=len(holdout),
        full_start_date=performance_intervals[0].start_date,
        full_end_date=performance_intervals[-1].end_date,
        full_observations=len(performance_intervals),
        weights=selected_weights,
        factor_loadings=factor_loadings,
        diagnostics=PassiveReplicaDiagnostics(
            training_tracking_error=_tracking_error(training_portfolio, training_replica),
            holdout_tracking_error=_tracking_error(holdout_portfolio, holdout_replica),
            holdout_correlation=correlation,
            holdout_r_squared=r_squared,
            holdout_portfolio_return=portfolio_return,
            holdout_replica_return=replica_return,
            holdout_residual_return=float(residual_return),
            factor_loading_rmse=float(
                sqrt(float(np.mean(np.square(replica_loadings - portfolio_loadings))))
            ),
        ),
        comparison_metrics=passive_replica_comparison_metrics(points),
        points=points,
        full_period_metrics=full_period_metrics,
        full_period_portfolio_metrics=full_period_portfolio_metrics,
        full_period_benchmark_metrics=full_period_benchmark_metrics,
        full_points=full_points,
    )
