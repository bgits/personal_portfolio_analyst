from datetime import date

import numpy as np

from portfolio_analyst.analysis.optimization import (
    FRONTIER_RISK_FREE_RATE,
    maximum_sharpe,
    portfolio_sharpe,
    portfolio_volatility,
    position_weight_cap,
)
from portfolio_analyst.analysis.risk import build_historical_risk_model
from portfolio_analyst.types import (
    BlackLittermanAllocationRow,
    BlackLittermanAnalysis,
    BlackLittermanRequest,
    Holding,
    SecurityPriceSeries,
)

BLACK_LITTERMAN_TAU = 0.05
BLACK_LITTERMAN_METHODOLOGY = (
    "Black-Litterman absolute return views with a neutral risk-free prior, "
    "Idzorek confidence uncertainty, posterior covariance, and a capped long-only "
    "maximum-Sharpe allocation"
)


def black_litterman_posterior(
    covariance: np.ndarray,
    prior_returns: np.ndarray,
    view_indices: np.ndarray,
    view_returns: np.ndarray,
    view_confidences: np.ndarray,
    *,
    tau: float = BLACK_LITTERMAN_TAU,
) -> tuple[np.ndarray, np.ndarray]:
    covariance = np.asarray(covariance, dtype=float)
    prior_returns = np.asarray(prior_returns, dtype=float)
    view_indices = np.asarray(view_indices, dtype=int)
    view_returns = np.asarray(view_returns, dtype=float)
    view_confidences = np.asarray(view_confidences, dtype=float)
    asset_count = covariance.shape[0]
    view_count = len(view_indices)

    if covariance.shape != (asset_count, asset_count):
        raise ValueError("Black-Litterman covariance must be square")
    if prior_returns.shape != (asset_count,):
        raise ValueError("Black-Litterman prior must align with covariance")
    if view_returns.shape != (view_count,) or view_confidences.shape != (view_count,):
        raise ValueError("Black-Litterman views and confidences must align")
    if view_count < 1:
        raise ValueError("At least one Black-Litterman view is required")
    if len(set(view_indices.tolist())) != view_count:
        raise ValueError("Black-Litterman view indices must be unique")
    if np.any(view_indices < 0) or np.any(view_indices >= asset_count):
        raise ValueError("Black-Litterman view index is outside the asset universe")
    if not 0 < tau <= 1:
        raise ValueError("Black-Litterman tau must be greater than 0 and no more than 1")
    if np.any(view_confidences <= 0) or np.any(view_confidences >= 1):
        raise ValueError("Black-Litterman confidences must be between 0 and 1")
    if not all(
        np.isfinite(values).all()
        for values in (covariance, prior_returns, view_returns, view_confidences)
    ):
        raise ValueError("Black-Litterman inputs must be finite")

    picking = np.zeros((view_count, asset_count), dtype=float)
    picking[np.arange(view_count), view_indices] = 1.0
    tau_covariance = tau * covariance
    view_variance = np.diag(picking @ covariance @ picking.T)
    alpha = (1.0 - view_confidences) / view_confidences
    omega = np.diag(tau * alpha * view_variance)
    system = picking @ tau_covariance @ picking.T + omega

    try:
        posterior_returns = prior_returns + tau_covariance @ picking.T @ np.linalg.solve(
            system,
            view_returns - picking @ prior_returns,
        )
        posterior_adjustment = tau_covariance - tau_covariance @ picking.T @ np.linalg.solve(
            system,
            picking @ tau_covariance,
        )
    except np.linalg.LinAlgError as exc:
        raise ValueError("Black-Litterman posterior system is singular") from exc

    posterior_covariance = covariance + posterior_adjustment
    posterior_covariance = (posterior_covariance + posterior_covariance.T) / 2.0
    if not np.isfinite(posterior_returns).all() or not np.isfinite(posterior_covariance).all():
        raise ValueError("Black-Litterman posterior contains non-finite values")
    return posterior_returns, posterior_covariance


def _unavailable_analysis(
    gate: str,
    detail: str,
    *,
    solver_message: str,
    request: BlackLittermanRequest,
    historical=None,
) -> BlackLittermanAnalysis:
    return BlackLittermanAnalysis(
        available=False,
        gate=gate,
        detail=detail,
        methodology=BLACK_LITTERMAN_METHODOLOGY,
        risk_free_rate=FRONTIER_RISK_FREE_RATE,
        tau=BLACK_LITTERMAN_TAU,
        start_date=historical.start_date if historical else None,
        end_date=historical.end_date if historical else None,
        observations=historical.observations if historical else 0,
        model="historical_shrinkage_v1" if historical and historical.model is not None else None,
        view_count=len(request.views),
        solver_message=solver_message,
        exclusions=historical.exclusions if historical else [],
        history_exceptions=historical.history_exceptions if historical else [],
    )


def analyze_black_litterman(
    holdings: list[Holding],
    security_prices: list[SecurityPriceSeries],
    as_of: date,
    request: BlackLittermanRequest,
) -> BlackLittermanAnalysis:
    historical = build_historical_risk_model(holdings, security_prices, as_of)
    if historical.model is None or historical.return_observations is None:
        return _unavailable_analysis(
            "missing_historical_returns",
            (
                "Black-Litterman allocation requires the same governed historical covariance "
                "used by the efficient frontier; proxy covariance is not used for return views."
            ),
            solver_message=historical.failure_reason or "Historical return evidence is unavailable",
            request=request,
            historical=historical,
        )

    model = historical.model
    symbol_indices = {symbol: index for index, symbol in enumerate(model.symbols)}
    unknown_symbols = [view.symbol for view in request.views if view.symbol not in symbol_indices]
    if unknown_symbols:
        raise ValueError(
            "Black-Litterman views must use historically modeled symbols: "
            + ", ".join(unknown_symbols)
        )

    prior_returns = np.full(len(model.symbols), FRONTIER_RISK_FREE_RATE, dtype=float)
    view_indices = np.array([symbol_indices[view.symbol] for view in request.views], dtype=int)
    view_returns = np.array([view.expected_return for view in request.views], dtype=float)
    view_confidences = np.array([view.confidence for view in request.views], dtype=float)
    posterior_returns, posterior_covariance = black_litterman_posterior(
        model.covariance,
        prior_returns,
        view_indices,
        view_returns,
        view_confidences,
    )

    if np.max(np.abs(posterior_returns - FRONTIER_RISK_FREE_RATE)) <= 1e-8:
        return _unavailable_analysis(
            "insufficient_view_signal",
            "The submitted views do not create a usable expected excess-return signal.",
            solver_message="Posterior returns do not differ from the neutral prior",
            request=request,
            historical=historical,
        )

    target, success, message = maximum_sharpe(
        posterior_returns,
        posterior_covariance,
        FRONTIER_RISK_FREE_RATE,
    )
    cap = position_weight_cap(len(model.symbols))
    if (
        not success
        or not np.isfinite(target).all()
        or abs(float(target.sum()) - 1.0) > 1e-6
        or np.any(target < -1e-8)
        or np.any(target - cap > 1e-6)
    ):
        return _unavailable_analysis(
            "solver_failed",
            "The posterior estimates did not produce a valid capped long-only allocation.",
            solver_message=message,
            request=request,
            historical=historical,
        )

    modeled_value = sum(
        holding.market_value
        for holding in holdings
        if holding.market_value > 0 and holding.symbol in symbol_indices
    )
    view_by_symbol = {view.symbol: view for view in request.views}
    allocations = [
        BlackLittermanAllocationRow(
            symbol=symbol,
            current_weight=float(model.weights[index]),
            prior_return=float(prior_returns[index]),
            view_return=(
                view_by_symbol[symbol].expected_return if symbol in view_by_symbol else None
            ),
            confidence=view_by_symbol[symbol].confidence if symbol in view_by_symbol else None,
            posterior_return=float(posterior_returns[index]),
            target_weight=float(target[index]),
            change_weight=float(target[index] - model.weights[index]),
            change_value=float((target[index] - model.weights[index]) * modeled_value),
        )
        for index, symbol in enumerate(model.symbols)
    ]
    turnover = 0.5 * float(np.abs(target - model.weights).sum())
    return BlackLittermanAnalysis(
        available=True,
        gate="ready",
        detail=(
            "User-authored annual return views were blended with a neutral 4.00% prior through "
            "historical covariance. The result is an assumption scenario, not a forecast."
        ),
        methodology=BLACK_LITTERMAN_METHODOLOGY,
        risk_free_rate=FRONTIER_RISK_FREE_RATE,
        tau=BLACK_LITTERMAN_TAU,
        weight_cap=cap,
        start_date=historical.start_date,
        end_date=historical.end_date,
        observations=historical.observations,
        model="historical_shrinkage_v1",
        modeled_value=modeled_value,
        view_count=len(request.views),
        posterior_expected_return=float(target @ posterior_returns),
        modeled_volatility=portfolio_volatility(target, posterior_covariance),
        sharpe_ratio=portfolio_sharpe(
            target,
            posterior_returns,
            posterior_covariance,
            FRONTIER_RISK_FREE_RATE,
        ),
        turnover=turnover,
        solver_success=True,
        solver_message=message,
        allocations=allocations,
        exclusions=historical.exclusions,
        history_exceptions=historical.history_exceptions,
    )
