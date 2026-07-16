from dataclasses import dataclass

import numpy as np
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import minimize
from scipy.spatial.distance import squareform

FRONTIER_POINT_COUNT = 41
FRONTIER_RISK_FREE_RATE = 0.04


@dataclass(frozen=True)
class FrontierSolution:
    weights: np.ndarray
    annual_return: float
    volatility: float
    sharpe_ratio: float | None


def _caps(count: int) -> np.ndarray:
    # Keep the 35% diversification cap when feasible while preserving a valid
    # simplex for portfolios with only two supported holdings.
    cap = min(1.0, max(0.35, 1.0 / count + 0.05))
    return np.full(count, cap, dtype=float)


def position_weight_cap(count: int) -> float:
    if count < 1:
        raise ValueError("At least one asset is required")
    return float(_caps(count)[0])


def _normalized(weights: np.ndarray) -> np.ndarray:
    clipped = np.clip(weights, 0.0, None)
    if clipped.sum() <= 0:
        return np.repeat(1.0 / len(clipped), len(clipped))
    return clipped / clipped.sum()


def minimum_variance(covariance: np.ndarray) -> tuple[np.ndarray, bool, str]:
    count = covariance.shape[0]
    initial = np.repeat(1.0 / count, count)
    caps = _caps(count)
    result = minimize(
        lambda weights: float(weights @ covariance @ weights),
        initial,
        method="SLSQP",
        bounds=[(0.0, float(cap)) for cap in caps],
        constraints={"type": "eq", "fun": lambda weights: weights.sum() - 1.0},
        options={"ftol": 1e-12, "maxiter": 1_000},
    )
    return _normalized(result.x), bool(result.success), str(result.message)


def equal_risk_contribution(covariance: np.ndarray) -> tuple[np.ndarray, bool, str]:
    count = covariance.shape[0]
    initial = np.repeat(1.0 / count, count)

    def objective(weights: np.ndarray) -> float:
        variance = float(weights @ covariance @ weights)
        contributions = weights * (covariance @ weights) / max(variance, 1e-12)
        return float(np.square(contributions - 1.0 / count).sum())

    result = minimize(
        objective,
        initial,
        method="SLSQP",
        bounds=[(1e-8, 1.0) for _ in range(count)],
        constraints={"type": "eq", "fun": lambda weights: weights.sum() - 1.0},
        options={"ftol": 1e-12, "maxiter": 2_000},
    )
    return _normalized(result.x), bool(result.success), str(result.message)


def _cluster_variance(covariance: np.ndarray, indices: list[int]) -> float:
    subset = covariance[np.ix_(indices, indices)]
    inverse = 1.0 / np.clip(np.diag(subset), 1e-12, None)
    weights = inverse / inverse.sum()
    return float(weights @ subset @ weights)


def hierarchical_risk_parity(covariance: np.ndarray) -> tuple[np.ndarray, bool, str]:
    volatility = np.sqrt(np.clip(np.diag(covariance), 1e-12, None))
    correlation = covariance / np.outer(volatility, volatility)
    distance = np.sqrt(np.clip((1.0 - correlation) / 2.0, 0.0, 1.0))
    order = leaves_list(linkage(squareform(distance, checks=False), method="single")).tolist()
    weights = np.ones(covariance.shape[0], dtype=float)
    clusters = [order]
    while clusters:
        cluster = clusters.pop(0)
        if len(cluster) <= 1:
            continue
        midpoint = len(cluster) // 2
        left, right = cluster[:midpoint], cluster[midpoint:]
        left_variance = _cluster_variance(covariance, left)
        right_variance = _cluster_variance(covariance, right)
        left_share = right_variance / max(left_variance + right_variance, 1e-12)
        weights[left] *= left_share
        weights[right] *= 1.0 - left_share
        clusters.extend([left, right])
    return _normalized(weights), True, "Recursive bisection completed"


def transition_path(
    current: np.ndarray, target: np.ndarray, turnover_cap: float = 0.27
) -> np.ndarray:
    full_turnover = 0.5 * float(np.abs(target - current).sum())
    if full_turnover <= turnover_cap:
        return target
    return _normalized(current + (target - current) * (turnover_cap / full_turnover))


def portfolio_volatility(weights: np.ndarray, covariance: np.ndarray) -> float:
    return float(np.sqrt(max(float(weights @ covariance @ weights), 0.0)))


def portfolio_sharpe(
    weights: np.ndarray,
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    risk_free_rate: float = FRONTIER_RISK_FREE_RATE,
) -> float | None:
    volatility = portfolio_volatility(weights, covariance)
    if volatility <= 0:
        return None
    return float((weights @ expected_returns - risk_free_rate) / volatility)


def maximum_sharpe(
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    risk_free_rate: float = FRONTIER_RISK_FREE_RATE,
) -> tuple[np.ndarray, bool, str]:
    count = covariance.shape[0]
    if expected_returns.shape != (count,):
        raise ValueError("Expected returns must align with covariance")
    initial, minimum_success, minimum_message = minimum_variance(covariance)
    if not minimum_success:
        return initial, False, minimum_message
    caps = _caps(count)

    def objective(weights: np.ndarray) -> float:
        sharpe = portfolio_sharpe(weights, expected_returns, covariance, risk_free_rate)
        return -sharpe if sharpe is not None else 1e12

    result = minimize(
        objective,
        initial,
        method="SLSQP",
        bounds=[(0.0, float(cap)) for cap in caps],
        constraints={"type": "eq", "fun": lambda weights: weights.sum() - 1.0},
        options={"ftol": 1e-12, "maxiter": 2_000},
    )
    return _normalized(result.x), bool(result.success), str(result.message)


def _maximum_return_weights(expected_returns: np.ndarray) -> np.ndarray:
    count = len(expected_returns)
    caps = _caps(count)
    weights = np.zeros(count, dtype=float)
    remaining = 1.0
    for index in np.argsort(-expected_returns, kind="stable"):
        allocation = min(float(caps[index]), remaining)
        weights[index] = allocation
        remaining -= allocation
        if remaining <= 1e-12:
            break
    if remaining > 1e-8:
        raise ValueError("Position caps do not admit a fully invested portfolio")
    return _normalized(weights)


def efficient_frontier(
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    *,
    risk_free_rate: float = FRONTIER_RISK_FREE_RATE,
    points: int = FRONTIER_POINT_COUNT,
) -> tuple[list[FrontierSolution], bool, str]:
    covariance = np.asarray(covariance, dtype=float)
    expected_returns = np.asarray(expected_returns, dtype=float)
    count = covariance.shape[0]
    if covariance.shape != (count, count) or expected_returns.shape != (count,):
        raise ValueError("Expected returns and covariance must describe the same assets")
    if count < 2:
        raise ValueError("At least two assets are required for an efficient frontier")
    if points < 2:
        raise ValueError("Efficient frontier requires at least two points")
    if not np.isfinite(covariance).all() or not np.isfinite(expected_returns).all():
        raise ValueError("Efficient frontier inputs must be finite")

    minimum_weights, minimum_success, minimum_message = minimum_variance(covariance)
    if not minimum_success:
        return [], False, minimum_message
    maximum_return_weights = _maximum_return_weights(expected_returns)
    minimum_return = float(minimum_weights @ expected_returns)
    maximum_return = float(maximum_return_weights @ expected_returns)
    if maximum_return - minimum_return <= 1e-8:
        return [], False, "Historical annualized returns do not span a usable frontier"

    caps = _caps(count)
    solutions: list[FrontierSolution] = []
    for alpha, target_return in zip(
        np.linspace(0.0, 1.0, points),
        np.linspace(minimum_return, maximum_return, points),
        strict=True,
    ):
        initial = (1.0 - alpha) * minimum_weights + alpha * maximum_return_weights
        result = minimize(
            lambda weights: float(weights @ covariance @ weights),
            initial,
            method="SLSQP",
            bounds=[(0.0, float(cap)) for cap in caps],
            constraints=[
                {"type": "eq", "fun": lambda weights: weights.sum() - 1.0},
                {
                    "type": "eq",
                    "fun": lambda weights, target=target_return: (
                        float(weights @ expected_returns) - target
                    ),
                },
            ],
            options={"ftol": 1e-12, "maxiter": 2_000},
        )
        weights = _normalized(result.x)
        solved_return = float(weights @ expected_returns)
        if (
            not result.success
            or not np.isfinite(weights).all()
            or abs(float(weights.sum()) - 1.0) > 1e-6
            or abs(solved_return - target_return) > 1e-6
            or np.any(weights < -1e-8)
            or np.any(weights - caps > 1e-6)
        ):
            continue
        solutions.append(
            FrontierSolution(
                weights=weights,
                annual_return=solved_return,
                volatility=portfolio_volatility(weights, covariance),
                sharpe_ratio=portfolio_sharpe(
                    weights,
                    expected_returns,
                    covariance,
                    risk_free_rate,
                ),
            )
        )

    if len(solutions) < max(3, points // 2):
        return [], False, "The solver could not establish a stable efficient frontier"
    return solutions, True, "Constrained efficient frontier completed"
