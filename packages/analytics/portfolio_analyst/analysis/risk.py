from dataclasses import dataclass

import numpy as np

from portfolio_analyst.types import Holding


@dataclass(frozen=True)
class RiskModel:
    symbols: list[str]
    weights: np.ndarray
    volatility: np.ndarray
    covariance: np.ndarray
    risk_contribution: np.ndarray
    portfolio_volatility: float


def volatility_prior(holding: Holding) -> float:
    security_type = holding.security_type.lower()
    if security_type == "cash":
        return 0.01
    if security_type == "bond":
        return 0.08
    if security_type == "mutual fund":
        return 0.18
    if security_type == "etf":
        return 0.22
    return 0.40


def build_proxy_risk_model(holdings: list[Holding]) -> RiskModel:
    modeled = [item for item in holdings if item.supported and item.market_value > 0]
    if len(modeled) < 2:
        raise ValueError("At least two supported positive-value holdings are required")
    values = np.array([item.market_value for item in modeled], dtype=float)
    weights = values / values.sum()
    volatility = np.array([volatility_prior(item) for item in modeled], dtype=float)

    correlation = np.full((len(modeled), len(modeled)), 0.25, dtype=float)
    for left, left_holding in enumerate(modeled):
        for right, right_holding in enumerate(modeled):
            if left == right:
                correlation[left, right] = 1.0
            elif "cash" in {
                left_holding.security_type.lower(),
                right_holding.security_type.lower(),
            }:
                correlation[left, right] = 0.0
            elif left_holding.security_type == right_holding.security_type:
                correlation[left, right] = 0.35
    covariance = np.outer(volatility, volatility) * correlation
    variance = float(weights @ covariance @ weights)
    marginal = covariance @ weights
    risk_contribution = weights * marginal / variance if variance > 0 else np.zeros_like(weights)
    return RiskModel(
        symbols=[item.symbol for item in modeled],
        weights=weights,
        volatility=volatility,
        covariance=covariance,
        risk_contribution=risk_contribution,
        portfolio_volatility=float(np.sqrt(max(variance, 0.0))),
    )
