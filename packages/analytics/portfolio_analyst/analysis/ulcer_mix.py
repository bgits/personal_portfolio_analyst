"""Search for the starting mix whose quarterly-rebalanced path had the lowest ulcer index.

The search objective is a fast numpy re-statement of the quarterly-rebalanced hypothetical
portfolio. Reported numbers are always recomputed through the governed simulator and tear
sheet by the caller; this module only chooses weights.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import isfinite
from typing import Literal

import numpy as np
from scipy.optimize import minimize

from portfolio_analyst.analysis.tear_sheet_periods import MINIMUM_CAGR_DAYS
from portfolio_analyst.types import SecurityPriceSeries

UlcerObjective = Literal["minimum_ulcer", "return_per_ulcer"]

MINIMUM_WEIGHT_CAP = 0.05
MINIMUM_REPORTED_WEIGHT = 0.005
WEIGHT_RESOLUTION = 0.001
MINIMUM_OBSERVATIONS = 60


class UlcerMixError(ValueError):
    """Raised when the search cannot be run honestly."""


@dataclass(frozen=True)
class PriceMatrix:
    symbols: list[str]
    dates: list[date]
    closes: np.ndarray  # shape (observations, assets)
    relative: np.ndarray  # close / close at the segment's rebalance point, per asset
    segment_ends: np.ndarray  # index of the last observation of each rebalance segment
    segment_of: np.ndarray  # segment number per observation


def price_matrix(prices: list[SecurityPriceSeries]) -> PriceMatrix:
    if len(prices) < 2:
        raise UlcerMixError("At least two assets are needed to search for a mix")
    symbols = [series.symbol for series in prices]
    if len(set(symbols)) != len(symbols):
        raise UlcerMixError("Price series symbols must be unique")
    dates = [point.price_date for point in prices[0].points]
    for series in prices[1:]:
        if [point.price_date for point in series.points] != dates:
            raise UlcerMixError("Every asset must share one exact price date axis")
    if len(dates) < MINIMUM_OBSERVATIONS:
        raise UlcerMixError(
            f"At least {MINIMUM_OBSERVATIONS} shared trading days are needed to search for a mix"
        )
    closes = np.array(
        [[point.adjusted_close for point in series.points] for series in prices], dtype=float
    ).T
    if not np.all(np.isfinite(closes)) or np.any(closes <= 0):
        raise UlcerMixError("Adjusted closes must be positive and finite")
    quarters = np.array([(value.year, (value.month - 1) // 3 + 1) for value in dates])
    # The simulator values the first close of a new quarter with the old shares and only
    # then rebalances at that close, so each segment runs from one rebalance close through
    # the next one inclusive, and the next segment is priced relative to that same close.
    breaks = np.zeros(len(dates), dtype=bool)
    breaks[1:] = np.any(quarters[1:] != quarters[:-1], axis=1)
    rebalance_points = np.concatenate(([0], np.flatnonzero(breaks)))
    segment_of = np.concatenate(([0], np.cumsum(breaks.astype(int))[:-1]))
    base = closes[rebalance_points[segment_of]]
    relative = closes / base
    segment_ends = np.concatenate((rebalance_points[1:], [len(dates) - 1]))
    return PriceMatrix(
        symbols=symbols,
        dates=dates,
        closes=closes,
        relative=relative,
        segment_ends=segment_ends,
        segment_of=segment_of,
    )


def quarterly_rebalanced_wealth(matrix: PriceMatrix, weights: np.ndarray) -> np.ndarray:
    """Wealth path (starting at 1) matching build_quarterly_rebalanced_hypothetical_portfolio."""

    growth = matrix.relative @ weights  # wealth relative to the segment's rebalance point
    end_factors = growth[matrix.segment_ends]
    segment_start_wealth = np.concatenate(([1.0], np.cumprod(end_factors)[:-1]))
    return segment_start_wealth[matrix.segment_of] * growth


def wealth_log_sensitivity(matrix: PriceMatrix, weights: np.ndarray) -> np.ndarray:
    """d ln(wealth_t) / d weights, one row per observation.

    Within a segment, wealth is the segment's starting wealth times ``relative @ weights``,
    and the starting wealth is the product of every earlier segment's end factor. The log
    derivative is therefore the segment's own ``relative_t / growth_t`` plus the sum of the
    same term at every earlier rebalance close.
    """

    growth = matrix.relative @ weights
    local = matrix.relative / growth[:, None]
    end_terms = local[matrix.segment_ends]
    carried = np.vstack((np.zeros((1, len(weights))), np.cumsum(end_terms, axis=0)[:-1]))
    return local + carried[matrix.segment_of]


def _running_peak_index(wealth: np.ndarray) -> np.ndarray:
    """Index of the observation that set the running maximum at each point."""

    is_new_peak = np.concatenate(([True], wealth[1:] > np.maximum.accumulate(wealth)[:-1]))
    return np.maximum.accumulate(np.where(is_new_peak, np.arange(len(wealth)), 0))


def ulcer_index_and_gradient(
    wealth: np.ndarray, sensitivity: np.ndarray
) -> tuple[float, np.ndarray]:
    """The ulcer index and its exact gradient with respect to the weights."""

    peaks = np.maximum.accumulate(wealth)
    drawdowns = wealth / peaks - 1.0
    flat = drawdowns > -1e-12
    drawdowns[flat] = 0.0
    ulcer = float(np.sqrt(np.mean(drawdowns**2)))
    if ulcer <= 0:
        return ulcer, np.zeros(sensitivity.shape[1])
    peak_index = _running_peak_index(wealth)
    ratio = (wealth / peaks)[:, None]
    drawdown_gradient = ratio * (sensitivity - sensitivity[peak_index])
    drawdown_gradient[flat] = 0.0
    gradient = (drawdowns[:, None] * drawdown_gradient).sum(axis=0) / (ulcer * len(wealth))
    return ulcer, gradient


def ulcer_index_of_wealth(wealth: np.ndarray) -> float:
    drawdowns = wealth / np.maximum.accumulate(wealth) - 1.0
    drawdowns[drawdowns > -1e-12] = 0.0
    return float(np.sqrt(np.mean(drawdowns**2)))


def cagr_of_wealth(wealth: np.ndarray, dates: list[date]) -> float | None:
    elapsed = (dates[-1] - dates[0]).days
    if elapsed < MINIMUM_CAGR_DAYS or wealth[-1] <= 0:
        return None
    return float(wealth[-1] ** (365.2425 / elapsed) - 1.0)


def return_per_ulcer(cagr: float | None, ulcer: float) -> float | None:
    if cagr is None or ulcer <= 1e-12:
        return None
    return cagr / ulcer


@dataclass(frozen=True)
class UlcerMixSolution:
    objective: UlcerObjective
    weight_cap: float
    symbols: list[str]
    weights: dict[str, float]
    ulcer_index: float
    cagr: float | None
    return_per_ulcer: float | None
    starts: int
    evaluations: int
    converged: bool
    best_start: str


def _objective_value(objective: UlcerObjective, wealth: np.ndarray, dates: list[date]) -> float:
    ulcer = ulcer_index_of_wealth(wealth)
    if objective == "minimum_ulcer":
        return ulcer
    cagr = cagr_of_wealth(wealth, dates)
    ratio = return_per_ulcer(cagr, ulcer)
    if ratio is None:
        # A zero-drawdown path with positive growth is the best possible outcome.
        return -1e6 if cagr is not None and cagr > 0 else 1e6
    return -ratio


def _objective_and_gradient(
    objective: UlcerObjective,
    matrix: PriceMatrix,
    weights: np.ndarray,
) -> tuple[float, np.ndarray]:
    """Objective value and its gradient for a normalized, in-bounds weight vector."""

    wealth = quarterly_rebalanced_wealth(matrix, weights)
    if not np.all(np.isfinite(wealth)) or np.any(wealth <= 0):
        return 1e6, np.zeros_like(weights)
    sensitivity = wealth_log_sensitivity(matrix, weights)
    ulcer, ulcer_gradient = ulcer_index_and_gradient(wealth, sensitivity)
    if objective == "minimum_ulcer":
        return ulcer, ulcer_gradient
    cagr = cagr_of_wealth(wealth, matrix.dates)
    ratio = return_per_ulcer(cagr, ulcer)
    if ratio is None or cagr is None:
        value = -1e6 if cagr is not None and cagr > 0 else 1e6
        return value, np.zeros_like(weights)
    years = 365.2425 / (matrix.dates[-1] - matrix.dates[0]).days
    cagr_gradient = years * (cagr + 1.0) * sensitivity[-1]
    ratio_gradient = (cagr_gradient * ulcer - cagr * ulcer_gradient) / ulcer**2
    return -ratio, -ratio_gradient


def _round_to_resolution(weights: np.ndarray, cap: float) -> np.ndarray:
    weights = np.where(weights < MINIMUM_REPORTED_WEIGHT, 0.0, weights)
    if weights.sum() <= 0:
        raise UlcerMixError("The search produced an empty mix")
    weights = weights / weights.sum()
    for _ in range(20):
        over = weights > cap + 1e-12
        if not over.any():
            break
        excess = float((weights[over] - cap).sum())
        weights[over] = cap
        room = ~over & (weights > 0)
        if not room.any():
            raise UlcerMixError("The position cap cannot be respected by this universe")
        weights[room] += excess * weights[room] / weights[room].sum()
    units = weights / WEIGHT_RESOLUTION
    floors = np.floor(units)
    remainder = int(round(1.0 / WEIGHT_RESOLUTION)) - int(floors.sum())
    order = np.argsort(-(units - floors))
    for index in order[:remainder]:
        floors[index] += 1
    rounded = floors * WEIGHT_RESOLUTION
    if np.any(rounded > cap + WEIGHT_RESOLUTION / 2):
        rounded = np.minimum(rounded, cap)
        rounded = rounded / rounded.sum()
    return rounded


def _starting_points(
    count: int, cap: float, current: np.ndarray | None
) -> list[tuple[str, np.ndarray]]:
    starts: list[tuple[str, np.ndarray]] = [("equal weight", np.full(count, 1.0 / count))]
    if current is not None and np.all(current >= 0) and current.sum() > 0:
        starts.append(("current mix", np.minimum(current / current.sum(), cap)))
    for index in range(count):
        vertex = np.full(count, (1.0 - cap) / (count - 1))
        vertex[index] = cap
        starts.append((f"{cap:.0%} in asset {index + 1}", vertex))
    rng = np.random.default_rng(7)
    for seed in range(3):
        starts.append((f"spread {seed + 1}", np.minimum(rng.dirichlet(np.ones(count)), cap)))
    normalized = []
    for label, weights in starts:
        weights = weights / weights.sum()
        normalized.append((label, weights))
    return normalized


def optimize_ulcer_mix(
    prices: list[SecurityPriceSeries],
    *,
    objective: UlcerObjective,
    weight_cap: float,
    current_weights: dict[str, float] | None = None,
) -> UlcerMixSolution:
    """Deterministic multistart search; the answer is never worse than the best start."""

    matrix = price_matrix(prices)
    count = len(matrix.symbols)
    if not (MINIMUM_WEIGHT_CAP <= weight_cap <= 1.0):
        raise UlcerMixError("The position cap must be between 5% and 100%")
    if weight_cap * count < 1.0 - 1e-9:
        raise UlcerMixError(
            f"A {weight_cap:.0%} cap cannot reach 100% across {count} assets; raise the cap"
        )
    current = (
        np.array([current_weights.get(symbol, 0.0) for symbol in matrix.symbols], dtype=float)
        if current_weights
        else None
    )
    evaluations = 0

    def evaluate(weights: np.ndarray) -> float:
        nonlocal evaluations
        evaluations += 1
        clipped = np.clip(weights, 0.0, weight_cap)
        if clipped.sum() <= 0:
            return 1e6
        wealth = quarterly_rebalanced_wealth(matrix, clipped / clipped.sum())
        if not np.all(np.isfinite(wealth)) or np.any(wealth <= 0):
            return 1e6
        return _objective_value(objective, wealth, matrix.dates)

    def evaluate_with_gradient(weights: np.ndarray) -> tuple[float, np.ndarray]:
        nonlocal evaluations
        evaluations += 1
        clipped = np.clip(weights, 0.0, weight_cap)
        total = clipped.sum()
        if total <= 0:
            return 1e6, np.zeros_like(weights)
        normalized = clipped / total
        value, gradient = _objective_and_gradient(objective, matrix, normalized)
        # Chain through the normalization so the solver sees the function it is given.
        gradient = (gradient - float(normalized @ gradient)) / total
        gradient[(weights <= 0.0) | (weights >= weight_cap)] = 0.0
        return value, gradient

    bounds = [(0.0, weight_cap)] * count
    constraints = [
        {
            "type": "eq",
            "fun": lambda w: float(w.sum() - 1.0),
            "jac": lambda w: np.ones_like(w),
        }
    ]
    best_value = float("inf")
    best_weights: np.ndarray | None = None
    best_label = ""
    converged = False
    starts = _starting_points(count, weight_cap, current)
    for label, start in starts:
        start_value = evaluate(start)
        if start_value < best_value:
            best_value, best_weights, best_label = start_value, start, label
        result = minimize(
            evaluate_with_gradient,
            start,
            jac=True,
            method="SLSQP",
            bounds=bounds,
            constraints=constraints,
            options={"maxiter": 200, "ftol": 1e-10},
        )
        candidate = np.clip(result.x, 0.0, weight_cap)
        if candidate.sum() <= 0:
            continue
        candidate = candidate / candidate.sum()
        value = evaluate(candidate)
        if isfinite(value) and value < best_value - 1e-12:
            best_value, best_weights, best_label = value, candidate, f"solver from {label}"
            converged = converged or bool(result.success)
        elif result.success:
            converged = True
    if best_weights is None:
        raise UlcerMixError("No starting mix produced a finite path")

    rounded = _round_to_resolution(best_weights.copy(), weight_cap)
    rounded_value = evaluate(rounded)
    if not isfinite(rounded_value) or rounded_value > best_value + 1e-6:
        # Rounding moved off the optimum; fall back to the best start rounded the same way.
        fallback = _round_to_resolution(
            dict(starts)[best_label.removeprefix("solver from ")].copy(), weight_cap
        )
        if evaluate(fallback) < rounded_value:
            rounded = fallback
    wealth = quarterly_rebalanced_wealth(matrix, rounded)
    ulcer = ulcer_index_of_wealth(wealth)
    cagr = cagr_of_wealth(wealth, matrix.dates)
    return UlcerMixSolution(
        objective=objective,
        weight_cap=weight_cap,
        symbols=list(matrix.symbols),
        weights={
            symbol: float(weight)
            for symbol, weight in zip(matrix.symbols, rounded, strict=True)
            if weight > 0
        },
        ulcer_index=ulcer,
        cagr=cagr,
        return_per_ulcer=return_per_ulcer(cagr, ulcer),
        starts=len(starts),
        evaluations=evaluations,
        converged=converged,
        best_start=best_label,
    )


def slice_prices(
    prices: list[SecurityPriceSeries], start: date, end: date
) -> list[SecurityPriceSeries]:
    return [
        series.model_copy(
            update={"points": [p for p in series.points if start <= p.price_date <= end]}
        )
        for series in prices
    ]
