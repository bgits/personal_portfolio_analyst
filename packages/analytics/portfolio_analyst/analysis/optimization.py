import numpy as np
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import minimize
from scipy.spatial.distance import squareform


def _caps(count: int) -> np.ndarray:
    # Keep the 35% diversification cap when feasible while preserving a valid
    # simplex for portfolios with only two supported holdings.
    cap = min(1.0, max(0.35, 1.0 / count + 0.05))
    return np.full(count, cap, dtype=float)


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
