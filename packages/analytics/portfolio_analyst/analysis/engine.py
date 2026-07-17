from datetime import UTC, datetime

import numpy as np

from portfolio_analyst.analysis.factors import analyze_factor_model
from portfolio_analyst.analysis.optimization import (
    FRONTIER_RISK_FREE_RATE,
    efficient_frontier,
    equal_risk_contribution,
    hierarchical_risk_parity,
    maximum_sharpe,
    minimum_variance,
    portfolio_sharpe,
    portfolio_volatility,
    position_weight_cap,
    sample_feasible_portfolios,
    transition_path,
)
from portfolio_analyst.analysis.passive_replica import unavailable_passive_replica
from portfolio_analyst.analysis.performance import calculate_performance
from portfolio_analyst.analysis.risk import (
    HISTORICAL_ANNUALIZATION_PERIODS,
    build_historical_risk_model,
    build_proxy_risk_model,
    build_stress_scenarios,
    project_risk_matrix,
)
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.domain.portfolio import PortfolioSnapshot
from portfolio_analyst.types import (
    AllocationSlice,
    BenchmarkSeries,
    Capability,
    ConcentrationSummary,
    DailyReturnSeries,
    DashboardData,
    EfficientFrontierAnalysis,
    EfficientFrontierPoint,
    EfficientFrontierPortfolio,
    FactorModelEvidence,
    HistoryPeriod,
    Holding,
    HoldingMetric,
    OptimizationResult,
    PassiveReplicaAnalysis,
    PortfolioRecord,
    RiskEvidence,
    RiskSummary,
    SecurityPriceSeries,
    ValidationIssue,
    WeightTarget,
)

FRONTIER_RETURN_METHODOLOGY = (
    "Same-window annualized arithmetic mean of adjusted-close simple returns"
)
SYNTHETIC_DEMO_FRONTIER_RETURN_METHODOLOGY = (
    "Same-window annualized arithmetic mean of deterministic synthetic adjusted-close "
    "simple returns"
)


def _optimization_result(
    method: str,
    label: str,
    current: np.ndarray,
    destination: np.ndarray,
    covariance: np.ndarray,
    symbols: list[str],
    total_value: float,
    success: bool,
    message: str,
) -> OptimizationResult:
    target = transition_path(current, destination)
    turnover = 0.5 * float(np.abs(target - current).sum())
    changes = [
        WeightTarget(
            symbol=symbol,
            current_weight=float(current[index]),
            target_weight=float(target[index]),
            change_weight=float(target[index] - current[index]),
            change_value=float((target[index] - current[index]) * total_value),
        )
        for index, symbol in enumerate(symbols)
    ]
    return OptimizationResult(
        method=method,
        label=label,
        modeled_volatility=portfolio_volatility(target, covariance),
        turnover=turnover,
        solver_success=success,
        solver_message=message,
        target_weights=sorted(changes, key=lambda item: abs(item.change_weight), reverse=True),
    )


def _frontier_portfolio(
    method: str,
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
    turnover = 0.5 * float(np.abs(target - current).sum())
    targets = [
        WeightTarget(
            symbol=symbol,
            current_weight=float(current[index]),
            target_weight=float(target[index]),
            change_weight=float(target[index] - current[index]),
            change_value=float((target[index] - current[index]) * modeled_value),
        )
        for index, symbol in enumerate(symbols)
    ]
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
        turnover=turnover,
        solver_success=success,
        solver_message=message,
        target_weights=sorted(targets, key=lambda item: abs(item.change_weight), reverse=True),
    )


def _frontier_point(
    point_id: str,
    kind: str,
    current: np.ndarray,
    target: np.ndarray,
    expected_returns: np.ndarray,
    covariance: np.ndarray,
) -> EfficientFrontierPoint:
    turnover = 0.5 * float(np.abs(target - current).sum())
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
        turnover=turnover,
        weights=target.astype(float).tolist(),
    )


def _unavailable_frontier(
    gate: str,
    detail: str,
    *,
    historical_observations: int = 0,
    return_methodology: str = FRONTIER_RETURN_METHODOLOGY,
) -> EfficientFrontierAnalysis:
    return EfficientFrontierAnalysis(
        available=False,
        gate=gate,
        detail=detail,
        return_methodology=return_methodology,
        risk_free_rate=FRONTIER_RISK_FREE_RATE,
        observations=historical_observations,
    )


def build_dashboard(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    history: list[HistoryPeriod],
    issues: list[ValidationIssue],
    daily_returns: DailyReturnSeries | None = None,
    benchmark: BenchmarkSeries | None = None,
    security_prices: list[SecurityPriceSeries] | None = None,
    include_full_risk_matrix: bool = False,
    factor_model: FactorModelEvidence | None = None,
    passive_replica: PassiveReplicaAnalysis | None = None,
) -> DashboardData:
    snapshot = PortfolioSnapshot.from_holdings(holdings)
    positive = list(snapshot.positive_holdings)
    total_value = snapshot.total_value
    weights = snapshot.weights
    sorted_weights = sorted(weights.values(), reverse=True)
    effective_holdings = 1.0 / sum(value**2 for value in weights.values())
    largest = max(positive, key=lambda item: item.market_value)

    model = None
    risk_summary: RiskSummary
    optimization_results: list[OptimizationResult] = []
    frontier_analysis = _unavailable_frontier(
        "risk_unavailable",
        "Efficient-frontier analysis requires an available security risk model.",
    )
    risk_by_symbol: dict[str, float] = {}
    volatility_by_symbol: dict[str, float] = {}
    modeled_capital_by_symbol: dict[str, float] = {}
    risk_delta_by_symbol: dict[str, float] = {}
    average_correlation_by_symbol: dict[str, float] = {}
    historical = build_historical_risk_model(
        holdings,
        security_prices or [],
        portfolio.snapshot_date,
    )
    security_price_providers = {
        series.provider for series in security_prices or [] if series.points
    }
    synthetic_demo_history = portfolio.is_demo and security_price_providers == {"synthetic_demo"}
    frontier_return_methodology = (
        SYNTHETIC_DEMO_FRONTIER_RETURN_METHODOLOGY
        if synthetic_demo_history
        else FRONTIER_RETURN_METHODOLOGY
    )
    model_name = (
        "historical_shrinkage_v1" if historical.model is not None else "proxy_covariance_v1"
    )
    model = historical.model
    try:
        if model is None:
            model = build_proxy_risk_model(holdings)
        modeled_symbols = set(model.symbols)
        modeled_value = sum(
            item.market_value for item in positive if item.symbol in modeled_symbols
        )
        coverage = modeled_value / total_value
        risk_by_symbol = dict(zip(model.symbols, model.risk_contribution, strict=True))
        volatility_by_symbol = dict(zip(model.symbols, model.volatility, strict=True))
        modeled_capital_by_symbol = dict(zip(model.symbols, model.weights, strict=True))
        risk_deltas = model.risk_contribution - model.weights
        risk_delta_by_symbol = dict(zip(model.symbols, risk_deltas, strict=True))
        average_correlation_by_symbol = dict(
            zip(model.symbols, model.weighted_average_correlation, strict=True)
        )
        effective_risk = 1.0 / float(np.square(model.risk_contribution).sum())
        largest_risk_index = int(np.argmax(model.risk_contribution))
        weighted_input_volatility = float(model.weights @ model.volatility)
        diversification_benefit = (
            1.0 - model.portfolio_volatility / weighted_input_volatility
            if weighted_input_volatility > 0
            else None
        )
        if historical.model is not None:
            evidence = RiskEvidence(
                status="historical_adjusted_returns",
                confidence="medium",
                security_return_observations=historical.observations,
                provider="synthetic_demo" if synthetic_demo_history else "tiingo",
                estimator="Ledoit-Wolf shrinkage",
                start_date=historical.start_date,
                end_date=historical.end_date,
                annualization_periods=HISTORICAL_ANNUALIZATION_PERIODS,
                shrinkage=historical.shrinkage,
                observed_inputs=[
                    (
                        "Deterministic synthetic adjusted daily closes for the "
                        "illustrative portfolio"
                        if synthetic_demo_history
                        else "Split- and dividend-adjusted daily closes"
                    ),
                    "Exact shared price dates ending at the portfolio snapshot",
                    "Current snapshot market values for eligible-universe weights",
                    *(
                        [
                            "Material near-history exceptions that pass explicit weight, "
                            "coverage, and shared-window retention gates"
                        ]
                        if historical.history_exceptions
                        else []
                    ),
                ],
                assumed_inputs=[
                    "Simple adjusted-close returns",
                    "252 return periods per annualized covariance year",
                ],
                limitations=[
                    (
                        "Synthetic security paths are illustrative inputs, not observed "
                        "market returns, forecasts, or provider research."
                        if synthetic_demo_history
                        else "Security price returns are not broker-verified account returns."
                    ),
                    *(
                        ["Synthetic paths are not broker-verified account returns."]
                        if synthetic_demo_history
                        else []
                    ),
                    "No issuer, sector, factor, intraday, or tail-risk probability model.",
                    (
                        "Historically ineligible holdings are excluded from covariance, "
                        "optimizer, and modeled-shock calculations rather than assigned "
                        "proxy rows."
                    ),
                    *(
                        [
                            "A material holding may use less than the standard three-year "
                            "history only when the typed near-history exception is disclosed."
                        ]
                        if historical.history_exceptions
                        else []
                    ),
                ],
                exclusions=historical.exclusions,
                history_exceptions=historical.history_exceptions,
            )
            detail = (
                "Illustrative Ledoit-Wolf covariance from exact-calendar deterministic "
                "synthetic adjusted daily returns, annualized over 252 return periods."
                if synthetic_demo_history
                else "Ledoit-Wolf covariance from exact-calendar adjusted daily "
                "returns, annualized over 252 return periods."
            ) + (
                " Material near-history exception: "
                + ", ".join(item.symbol for item in historical.history_exceptions)
                + "."
                if historical.history_exceptions
                else ""
            )
        else:
            fallback_limitations = [
                "No security-level return history passed the historical model gates.",
                "No issuer, sector, or factor exposures",
                "No tail-risk probability model",
                (
                    "Unsupported holdings, if present, are excluded from modeled "
                    "variance and left unshocked in scenarios."
                ),
            ]
            if historical.failure_reason:
                fallback_limitations.insert(0, historical.failure_reason)
            evidence = RiskEvidence(
                status="assumption_based_proxy",
                confidence="low",
                security_return_observations=0,
                estimator="proxy_covariance_v1",
                observed_inputs=[
                    "Current snapshot market values",
                    "Normalized security-type classifications",
                    "Supported-holding flags",
                ],
                assumed_inputs=[
                    (
                        "Annual volatility priors: stocks and other holdings 40%, ETFs 22%, "
                        "mutual funds 18%, bonds 8%, and cash 1%."
                    ),
                    (
                        "Constant correlations: same non-cash type 35%, different non-cash "
                        "types 25%, and cash 0%."
                    ),
                ],
                limitations=fallback_limitations,
                exclusions=historical.exclusions,
            )
            detail = (
                "Historical common-return gates were not met; using type-based volatility "
                "priors and constant proxy correlations."
            )
        risk_summary = RiskSummary(
            available=True,
            model=model_name,
            modeled_volatility=model.portfolio_volatility,
            effective_risk_contributors=effective_risk,
            largest_contributor_symbol=model.symbols[largest_risk_index],
            largest_contributor_share=float(model.risk_contribution[largest_risk_index]),
            largest_contributor_delta=float(risk_deltas[largest_risk_index]),
            diversification_benefit=diversification_benefit,
            coverage=coverage,
            detail=detail,
            evidence=evidence,
            matrix=project_risk_matrix(model, include_all=include_full_risk_matrix),
            stress_scenarios=build_stress_scenarios(
                [item for item in holdings if item.symbol in modeled_symbols],
                total_value,
            ),
        )
        optimizers = [
            ("gmv", "Minimum variance · 27% path", minimum_variance),
            ("erc", "Equal risk contribution · 27% path", equal_risk_contribution),
            ("hrp", "Hierarchical risk parity · 27% path", hierarchical_risk_parity),
        ]
        for key, label, optimizer in optimizers:
            destination, success, message = optimizer(model.covariance)
            optimization_results.append(
                _optimization_result(
                    key,
                    label,
                    model.weights,
                    destination,
                    model.covariance,
                    model.symbols,
                    modeled_value,
                    success,
                    message,
                )
            )
        if historical.model is not None and historical.return_observations is not None:
            expected_returns = (
                historical.return_observations.mean(axis=0) * HISTORICAL_ANNUALIZATION_PERIODS
            )
            frontier_points, frontier_success, frontier_message = efficient_frontier(
                expected_returns,
                model.covariance,
            )
            minimum_target, minimum_success, minimum_message = minimum_variance(model.covariance)
            sharpe_target, sharpe_success, sharpe_message = maximum_sharpe(
                expected_returns,
                model.covariance,
            )
            risk_parity_target, risk_parity_success, risk_parity_message = equal_risk_contribution(
                model.covariance
            )
            try:
                feasible_points = sample_feasible_portfolios(
                    expected_returns,
                    model.covariance,
                )
                feasible_message = "Deterministic feasible portfolio sample completed"
            except ValueError as exc:
                feasible_points = []
                feasible_message = str(exc)
            if (
                frontier_success
                and minimum_success
                and sharpe_success
                and risk_parity_success
                and feasible_points
            ):
                frontier_analysis = EfficientFrontierAnalysis(
                    available=True,
                    gate="ready",
                    detail=(
                        "An illustrative ex-post constrained frontier from the same "
                        "deterministic synthetic adjusted-return window as the covariance "
                        "model; synthetic arithmetic returns are not observations or "
                        "forecasts."
                        if synthetic_demo_history
                        else "An ex-post constrained frontier from the same adjusted-return "
                        "window as the historical covariance model; historical arithmetic "
                        "returns are not forecasts."
                    ),
                    return_methodology=frontier_return_methodology,
                    risk_free_rate=FRONTIER_RISK_FREE_RATE,
                    weight_cap=position_weight_cap(len(model.symbols)),
                    start_date=historical.start_date,
                    end_date=historical.end_date,
                    observations=historical.observations,
                    model=model_name,
                    symbols=model.symbols,
                    current_weights=model.weights.astype(float).tolist(),
                    modeled_value=modeled_value,
                    points=[
                        _frontier_point(
                            f"frontier-{index + 1}",
                            "frontier",
                            model.weights,
                            point.weights,
                            expected_returns,
                            model.covariance,
                        )
                        for index, point in enumerate(frontier_points)
                    ],
                    feasible_portfolios=[
                        _frontier_point(
                            f"feasible-{index + 1}",
                            "feasible",
                            model.weights,
                            point.weights,
                            expected_returns,
                            model.covariance,
                        )
                        for index, point in enumerate(feasible_points)
                    ],
                    portfolios=[
                        _frontier_portfolio(
                            "current",
                            "Current modeled portfolio",
                            model.weights,
                            model.weights,
                            expected_returns,
                            model.covariance,
                            model.symbols,
                            modeled_value,
                            True,
                            "Current modeled-universe allocation",
                        ),
                        _frontier_portfolio(
                            "minimum_variance",
                            "Minimum variance",
                            model.weights,
                            minimum_target,
                            expected_returns,
                            model.covariance,
                            model.symbols,
                            modeled_value,
                            minimum_success,
                            minimum_message,
                        ),
                        _frontier_portfolio(
                            "maximum_sharpe",
                            "Maximum Sharpe",
                            model.weights,
                            sharpe_target,
                            expected_returns,
                            model.covariance,
                            model.symbols,
                            modeled_value,
                            sharpe_success,
                            sharpe_message,
                        ),
                        _frontier_portfolio(
                            "risk_parity",
                            "Risk parity",
                            model.weights,
                            risk_parity_target,
                            expected_returns,
                            model.covariance,
                            model.symbols,
                            modeled_value,
                            risk_parity_success,
                            risk_parity_message,
                        ),
                    ],
                )
            else:
                frontier_failure = next(
                    (
                        message
                        for success, message in [
                            (frontier_success, frontier_message),
                            (minimum_success, minimum_message),
                            (sharpe_success, sharpe_message),
                            (risk_parity_success, risk_parity_message),
                            (bool(feasible_points), feasible_message),
                        ]
                        if not success
                    ),
                    "The efficient-frontier workspace could not be established.",
                )
                frontier_analysis = _unavailable_frontier(
                    (
                        "insufficient_return_dispersion"
                        if "do not span" in frontier_failure
                        else "solver_failed"
                    ),
                    frontier_failure,
                    historical_observations=historical.observations,
                    return_methodology=frontier_return_methodology,
                )
        else:
            frontier_analysis = _unavailable_frontier(
                "missing_historical_returns",
                (
                    "A return frontier and maximum-Sharpe scenario require at least two "
                    "holdings that pass the shared historical adjusted-close gates. The "
                    "existing risk-only paths remain available from the proxy covariance model."
                ),
                return_methodology=frontier_return_methodology,
            )
    except ValueError as exc:
        modeled_value = sum(item.market_value for item in positive if item.supported)
        coverage = modeled_value / total_value
        risk_summary = RiskSummary(
            available=False,
            model="Unavailable",
            coverage=coverage,
            detail=str(exc),
            evidence=RiskEvidence(
                status="unavailable",
                confidence=None,
                security_return_observations=0,
                observed_inputs=[],
                assumed_inputs=[],
                limitations=[str(exc)],
            ),
            matrix=None,
            stress_scenarios=[],
        )
        frontier_analysis = _unavailable_frontier("risk_unavailable", str(exc))

    holding_metrics = [
        HoldingMetric(
            **item.model_dump(),
            weight=weights.get(item.symbol, 0.0),
            volatility=volatility_by_symbol.get(item.symbol),
            risk_contribution=risk_by_symbol.get(item.symbol),
            modeled_capital_share=modeled_capital_by_symbol.get(item.symbol),
            risk_share_delta=risk_delta_by_symbol.get(item.symbol),
            weighted_average_correlation=average_correlation_by_symbol.get(item.symbol),
        )
        for item in holdings
    ]
    grouped: dict[str, float] = {}
    for item in positive:
        grouped[item.security_type] = grouped.get(item.security_type, 0.0) + item.market_value
    allocation = [
        AllocationSlice(label=label, value=value, weight=value / total_value)
        for label, value in sorted(grouped.items(), key=lambda pair: pair[1], reverse=True)
    ]

    blocking_history = any(
        issue.severity in {"critical", "high"} for issue in issues if "history" in issue.code
    )
    performance = calculate_performance(history, blocking_history)
    daily_returns = daily_returns or DailyReturnSeries(
        available=False,
        evidence_status="unavailable",
        methodology="Unavailable",
        detail="No validated daily return history is attached to this account.",
    )
    benchmark = benchmark or BenchmarkSeries(
        available=False,
        symbol="",
        name="Configured benchmark",
        provider="tiingo",
        methodology="Unavailable",
        detail="No aligned daily total-return benchmark is attached.",
    )
    tear_sheet = calculate_strategy_tear_sheet(daily_returns, benchmark)
    passive_replica = passive_replica or unavailable_passive_replica(
        (
            "Build a historical factor-loading replica from the reviewed daily return series."
            if daily_returns.available
            else "A complete cash-flow-reviewed daily return series is required."
        ),
        gate="not_generated" if daily_returns.available else "missing_daily_returns",
    )
    factor_analysis = analyze_factor_model(portfolio.snapshot_date, holdings, factor_model)
    if factor_analysis.available:
        factor_status = f"{factor_analysis.coverage:.0%} covered"
    elif factor_analysis.gate == "long_only_scope":
        factor_status = "Long-only scope"
    elif factor_analysis.gate == "missing_evidence":
        factor_status = "Needs factor profile"
    elif factor_analysis.gate == "incomplete_coverage":
        factor_status = "Incomplete coverage"
    elif factor_analysis.gate == "stale_evidence":
        factor_status = "Evidence stale"
    else:
        factor_status = "Unavailable"
    capabilities = [
        Capability(
            key="snapshot",
            label="Snapshot analysis",
            available=True,
            status="Ready",
            detail="Allocation and concentration use the normalized positions snapshot.",
        ),
        Capability(
            key="risk",
            label="Historical risk" if model_name == "historical_shrinkage_v1" else "Proxy risk",
            available=risk_summary.available,
            status="Modeled" if risk_summary.available else "Unavailable",
            detail=risk_summary.detail,
        ),
        Capability(
            key="factors",
            label="Style factors",
            available=factor_analysis.available,
            status=factor_status,
            detail=factor_analysis.detail,
        ),
        Capability(
            key="performance",
            label="Performance estimate",
            available=performance.available,
            status=performance.methodology,
            detail=performance.detail,
        ),
        Capability(
            key="daily_returns",
            label="Daily returns",
            available=daily_returns.available,
            status=(
                "Modified Dietz estimate"
                if daily_returns.evidence_status == "modified_dietz_estimate"
                else "Cash-flow reviewed"
                if daily_returns.available
                else "Needs Codex ETL"
            ),
            detail=daily_returns.detail,
        ),
        Capability(
            key="tear_sheet",
            label="Strategy tear sheet",
            available=tear_sheet.available,
            status=tear_sheet.methodology if tear_sheet.available else "Needs daily returns",
            detail=tear_sheet.detail,
        ),
        Capability(
            key="benchmark",
            label="Daily benchmark",
            available=benchmark.available,
            status=(benchmark.symbol if benchmark.available else "Unavailable"),
            detail=benchmark.detail,
        ),
        Capability(
            key="tax",
            label="Tax-aware transition",
            available=False,
            status="Needs tax lots",
            detail="Aggregate cost basis is insufficient for lot-aware trade analysis.",
        ),
    ]
    return DashboardData(
        portfolio=portfolio,
        concentration=ConcentrationSummary(
            total_value=total_value,
            holding_count=len(holdings),
            largest_symbol=largest.symbol,
            largest_weight=weights[largest.symbol],
            top_five_weight=sum(sorted_weights[:5]),
            effective_holdings=effective_holdings,
        ),
        risk=risk_summary,
        holdings=sorted(holding_metrics, key=lambda item: item.market_value, reverse=True),
        allocation=allocation,
        optimizations=optimization_results,
        efficient_frontier=frontier_analysis,
        factor_analysis=factor_analysis,
        performance=performance,
        daily_returns=daily_returns,
        benchmark=benchmark,
        passive_replica=passive_replica,
        tear_sheet=tear_sheet,
        capabilities=capabilities,
        validation_issues=issues,
        generated_at=datetime.now(UTC),
    )
