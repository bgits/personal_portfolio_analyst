from dataclasses import dataclass

import numpy as np

from portfolio_analyst.types import Holding, RiskMatrix, RiskStressScenario

RISK_MATRIX_ASSET_LIMIT = 20


@dataclass(frozen=True)
class RiskModel:
    symbols: list[str]
    weights: np.ndarray
    volatility: np.ndarray
    correlation: np.ndarray
    covariance: np.ndarray
    risk_contribution: np.ndarray
    weighted_average_correlation: np.ndarray
    portfolio_volatility: float


def normalized_security_type(holding: Holding) -> str:
    return holding.security_type.strip().casefold()


def volatility_prior(holding: Holding) -> float:
    security_type = normalized_security_type(holding)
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
    security_types = [normalized_security_type(item) for item in modeled]

    correlation = np.full((len(modeled), len(modeled)), 0.25, dtype=float)
    for left, left_security_type in enumerate(security_types):
        for right, right_security_type in enumerate(security_types):
            if left == right:
                correlation[left, right] = 1.0
            elif "cash" in {left_security_type, right_security_type}:
                correlation[left, right] = 0.0
            elif left_security_type == right_security_type:
                correlation[left, right] = 0.35
    covariance = np.outer(volatility, volatility) * correlation
    variance = float(weights @ covariance @ weights)
    marginal = covariance @ weights
    risk_contribution = weights * marginal / variance if variance > 0 else np.zeros_like(weights)
    weighted_average_correlation = np.zeros_like(weights)
    for index, weight in enumerate(weights):
        other_weight = 1.0 - float(weight)
        if other_weight <= 0:
            continue
        weighted_average_correlation[index] = float(
            (correlation[index] @ weights - weight) / other_weight
        )
    return RiskModel(
        symbols=[item.symbol for item in modeled],
        weights=weights,
        volatility=volatility,
        correlation=correlation,
        covariance=covariance,
        risk_contribution=risk_contribution,
        weighted_average_correlation=weighted_average_correlation,
        portfolio_volatility=float(np.sqrt(max(variance, 0.0))),
    )


def project_risk_matrix(model: RiskModel, asset_limit: int = RISK_MATRIX_ASSET_LIMIT) -> RiskMatrix:
    if asset_limit < 1:
        raise ValueError("Risk matrix asset limit must be positive")
    ordered_indices = np.argsort(-model.weights, kind="stable")
    displayed_indices = ordered_indices[:asset_limit]
    displayed_correlation = model.correlation[np.ix_(displayed_indices, displayed_indices)]
    displayed_covariance = model.covariance[np.ix_(displayed_indices, displayed_indices)]
    return RiskMatrix(
        symbols=[model.symbols[index] for index in displayed_indices],
        correlation=displayed_correlation.astype(float).tolist(),
        covariance=displayed_covariance.astype(float).tolist(),
        total_modeled_assets=len(model.symbols),
        displayed_modeled_value_share=float(model.weights[displayed_indices].sum()),
    )


def build_stress_scenarios(holdings: list[Holding], total_value: float) -> list[RiskStressScenario]:
    if total_value <= 0:
        return []
    modeled_non_cash = sorted(
        (
            item
            for item in holdings
            if item.supported and item.market_value > 0 and normalized_security_type(item) != "cash"
        ),
        key=lambda item: item.market_value,
        reverse=True,
    )
    if not modeled_non_cash:
        return []

    top_group = modeled_non_cash[:3]
    top_group_label = (
        "Top modeled non-cash position down 20%"
        if len(top_group) == 1
        else f"Top {len(top_group)} modeled non-cash positions down 20%"
    )
    scenario_inputs = [
        (
            "largest_position_down_30",
            "Largest modeled non-cash position down 30%",
            -0.30,
            modeled_non_cash[:1],
        ),
        (
            "top_three_down_20",
            top_group_label,
            -0.20,
            top_group,
        ),
        (
            "modeled_non_cash_down_15",
            "All modeled non-cash positions down 15%",
            -0.15,
            modeled_non_cash,
        ),
    ]
    detail = (
        "Instantaneous current-snapshot assumption; not a forecast, probability, "
        "or trade instruction."
    )
    scenarios: list[RiskStressScenario] = []
    for key, label, shock, affected in scenario_inputs:
        affected_value = sum(item.market_value for item in affected)
        value_impact = affected_value * shock
        scenarios.append(
            RiskStressScenario(
                key=key,
                label=label,
                shock=shock,
                affected_symbols=[item.symbol for item in affected],
                affected_weight=affected_value / total_value,
                portfolio_impact=value_impact / total_value,
                value_impact=value_impact,
                ending_value=total_value + value_impact,
                detail=detail,
            )
        )
    return scenarios
