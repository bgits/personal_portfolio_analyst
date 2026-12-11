from datetime import date
from typing import Literal

import numpy as np

from portfolio_analyst.analysis.optimization import (
    FRONTIER_RISK_FREE_RATE,
    efficient_frontier,
    equal_risk_contribution,
    maximum_sharpe,
    minimum_variance,
    portfolio_sharpe,
    portfolio_volatility,
    position_weight_cap,
    sample_feasible_portfolios,
)
from portfolio_analyst.analysis.risk import (
    build_historical_risk_model,
    extend_historical_model_with_candidates,
)
from portfolio_analyst.types import (
    BlackLittermanAllocationRow,
    BlackLittermanAnalysis,
    BlackLittermanRequest,
    EfficientFrontierAnalysis,
    EfficientFrontierPoint,
    EfficientFrontierPortfolio,
    Holding,
    RiskAssetExclusion,
    SecurityPriceSeries,
    WeightTarget,
)

BLACK_LITTERMAN_TAU = 0.05
BLACK_LITTERMAN_FRONTIER_POINT_COUNT = 15
BLACK_LITTERMAN_FEASIBLE_PORTFOLIO_COUNT = 100
BLACK_LITTERMAN_METHODOLOGY = (
    "Black-Litterman absolute return views with a neutral risk-free prior, "
    "Idzorek confidence uncertainty, posterior covariance, and a capped long-only "
    "efficient frontier with named portfolio presets"
)
BLACK_LITTERMAN_RETURN_METHODOLOGY = (
    "Black-Litterman posterior expected returns from user-authored absolute views"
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


def _weight_targets(
    symbols: list[str],
    current: np.ndarray,
    target: np.ndarray,
    modeled_value: float,
) -> list[WeightTarget]:
    return sorted(
        [
            WeightTarget(
                symbol=symbol,
                current_weight=float(current[index]),
                target_weight=float(target[index]),
                change_weight=float(target[index] - current[index]),
                change_value=float((target[index] - current[index]) * modeled_value),
            )
            for index, symbol in enumerate(symbols)
        ],
        key=lambda item: abs(item.change_weight),
        reverse=True,
    )


def _frontier_portfolio(
    method: Literal["current", "minimum_variance", "maximum_sharpe", "risk_parity"],
    label: str,
    current: np.ndarray,
    target: np.ndarray,
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    symbols: list[str],
    modeled_value: float,
    success: bool,
    message: str,
) -> EfficientFrontierPortfolio:
    return EfficientFrontierPortfolio(
        method=method,
        label=label,
        modeled_volatility=portfolio_volatility(target, covariance),
        annual_return=float(target @ expected_returns),
        sharpe_ratio=portfolio_sharpe(
            target,
            expected_returns,
            covariance,
            FRONTIER_RISK_FREE_RATE,
        ),
        turnover=0.5 * float(np.abs(target - current).sum()),
        solver_success=success,
        solver_message=message,
        target_weights=_weight_targets(symbols, current, target, modeled_value),
    )


def _frontier_point(
    point_id: str,
    kind: Literal["frontier", "feasible"],
    current: np.ndarray,
    target: np.ndarray,
    expected_returns: np.ndarray,
    covariance: np.ndarray,
) -> EfficientFrontierPoint:
    return EfficientFrontierPoint(
        id=point_id,
        kind=kind,
        volatility=portfolio_volatility(target, covariance),
        annual_return=float(target @ expected_returns),
        sharpe_ratio=portfolio_sharpe(
            target,
            expected_returns,
            covariance,
            FRONTIER_RISK_FREE_RATE,
        ),
        turnover=0.5 * float(np.abs(target - current).sum()),
        weights=target.astype(float).tolist(),
    )


def _posterior_frontier(
    *,
    symbols: list[str],
    current_weights: np.ndarray,
    expected_returns: np.ndarray,
    covariance: np.ndarray,
    modeled_value: float,
    start_date: date | None,
    end_date: date | None,
    observations: int,
    sharpe_target: np.ndarray,
    sharpe_success: bool,
    sharpe_message: str,
    candidate_symbols: list[str],
    candidate_exclusions: list[RiskAssetExclusion],
) -> tuple[EfficientFrontierAnalysis | None, str]:
    frontier_points, frontier_success, frontier_message = efficient_frontier(
        expected_returns,
        covariance,
        points=BLACK_LITTERMAN_FRONTIER_POINT_COUNT,
    )
    minimum_target, minimum_success, minimum_message = minimum_variance(covariance)
    risk_parity_target, risk_parity_success, risk_parity_message = equal_risk_contribution(
        covariance
    )
    try:
        feasible_points = sample_feasible_portfolios(
            expected_returns,
            covariance,
            count=BLACK_LITTERMAN_FEASIBLE_PORTFOLIO_COUNT,
        )
        feasible_message = "Deterministic posterior feasible sample completed"
    except ValueError as exc:
        feasible_points = []
        feasible_message = str(exc)

    if not all(
        (
            frontier_success,
            minimum_success,
            sharpe_success,
            risk_parity_success,
            bool(feasible_points),
        )
    ):
        failure = next(
            message
            for success, message in (
                (frontier_success, frontier_message),
                (minimum_success, minimum_message),
                (sharpe_success, sharpe_message),
                (risk_parity_success, risk_parity_message),
                (bool(feasible_points), feasible_message),
            )
            if not success
        )
        return None, failure

    return (
        EfficientFrontierAnalysis(
            available=True,
            gate="ready",
            detail=(
                "A view-adjusted frontier from Black-Litterman posterior expected returns and "
                "covariance. User inputs are assumptions, not application forecasts."
            ),
            return_methodology=BLACK_LITTERMAN_RETURN_METHODOLOGY,
            risk_free_rate=FRONTIER_RISK_FREE_RATE,
            weight_cap=position_weight_cap(len(symbols)),
            start_date=start_date,
            end_date=end_date,
            observations=observations,
            model="black_litterman_v1",
            candidate_symbols=candidate_symbols,
            candidate_exclusions=candidate_exclusions,
            symbols=symbols,
            current_weights=current_weights.astype(float).tolist(),
            modeled_value=modeled_value,
            points=[
                _frontier_point(
                    f"bl-frontier-{index + 1}",
                    "frontier",
                    current_weights,
                    point.weights,
                    expected_returns,
                    covariance,
                )
                for index, point in enumerate(frontier_points)
            ],
            feasible_portfolios=[
                _frontier_point(
                    f"bl-feasible-{index + 1}",
                    "feasible",
                    current_weights,
                    point.weights,
                    expected_returns,
                    covariance,
                )
                for index, point in enumerate(feasible_points)
            ],
            portfolios=[
                _frontier_portfolio(
                    "current",
                    "Current modeled portfolio",
                    current_weights,
                    current_weights,
                    expected_returns,
                    covariance,
                    symbols,
                    modeled_value,
                    True,
                    "Current weights under posterior estimates",
                ),
                _frontier_portfolio(
                    "minimum_variance",
                    "Minimum variance",
                    current_weights,
                    minimum_target,
                    expected_returns,
                    covariance,
                    symbols,
                    modeled_value,
                    minimum_success,
                    minimum_message,
                ),
                _frontier_portfolio(
                    "maximum_sharpe",
                    "Maximum Sharpe",
                    current_weights,
                    sharpe_target,
                    expected_returns,
                    covariance,
                    symbols,
                    modeled_value,
                    sharpe_success,
                    sharpe_message,
                ),
                _frontier_portfolio(
                    "risk_parity",
                    "Risk parity",
                    current_weights,
                    risk_parity_target,
                    expected_returns,
                    covariance,
                    symbols,
                    modeled_value,
                    risk_parity_success,
                    risk_parity_message,
                ),
            ],
        ),
        "Black-Litterman posterior frontier completed",
    )


def analyze_black_litterman(
    holdings: list[Holding],
    security_prices: list[SecurityPriceSeries],
    as_of: date,
    request: BlackLittermanRequest,
    candidate_prices: list[SecurityPriceSeries] | None = None,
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
    candidate_symbols: list[str] = []
    candidate_exclusions: list[RiskAssetExclusion] = []
    if candidate_prices:
        extension = extend_historical_model_with_candidates(historical, candidate_prices)
        if extension is not None:
            candidate_symbols = extension.candidate_symbols
            candidate_exclusions = extension.exclusions
            if extension.candidate_symbols:
                model = extension.model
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
    posterior_frontier, frontier_message = _posterior_frontier(
        symbols=model.symbols,
        current_weights=model.weights,
        expected_returns=posterior_returns,
        covariance=posterior_covariance,
        modeled_value=modeled_value,
        start_date=historical.start_date,
        end_date=historical.end_date,
        observations=historical.observations,
        sharpe_target=target,
        sharpe_success=success,
        sharpe_message=message,
        candidate_symbols=candidate_symbols,
        candidate_exclusions=candidate_exclusions,
    )
    if posterior_frontier is None:
        return _unavailable_analysis(
            "solver_failed",
            "The posterior estimates did not produce a complete interactive frontier.",
            solver_message=frontier_message,
            request=request,
            historical=historical,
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
        solver_message=frontier_message,
        frontier=posterior_frontier,
        allocations=allocations,
        exclusions=historical.exclusions,
        history_exceptions=historical.history_exceptions,
    )
