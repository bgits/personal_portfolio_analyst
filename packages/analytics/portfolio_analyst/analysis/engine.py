from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np

from portfolio_analyst.analysis.benchmark_stress import (
    BENCHMARK_STRESS_DEFAULT_SHOCK,
    build_benchmark_stress_analysis,
)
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
    HistoricalRiskResult,
    RiskModel,
    build_historical_risk_model,
    build_proxy_risk_model,
    build_stress_scenarios,
    extend_historical_model_with_candidates,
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
    FactorAnalysis,
    FactorModelEvidence,
    HistoryPeriod,
    Holding,
    HoldingMetric,
    OptimizationResult,
    PassiveReplicaAnalysis,
    PortfolioRecord,
    RiskAssetExclusion,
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


@dataclass(frozen=True)
class _RiskProjection:
    summary: RiskSummary
    optimizations: list[OptimizationResult]
    frontier: EfficientFrontierAnalysis
    model_name: str
    risk_by_symbol: dict[str, float]
    volatility_by_symbol: dict[str, float]
    modeled_capital_by_symbol: dict[str, float]
    risk_delta_by_symbol: dict[str, float]
    average_correlation_by_symbol: dict[str, float]


def _risk_metric_maps(
    model: RiskModel,
) -> tuple[
    dict[str, float],
    dict[str, float],
    dict[str, float],
    dict[str, float],
    dict[str, float],
]:
    risk_by_symbol = dict(zip(model.symbols, model.risk_contribution, strict=True))
    volatility_by_symbol = dict(zip(model.symbols, model.volatility, strict=True))
    modeled_capital_by_symbol = dict(zip(model.symbols, model.weights, strict=True))
    risk_delta_by_symbol = dict(
        zip(model.symbols, model.risk_contribution - model.weights, strict=True)
    )
    average_correlation_by_symbol = dict(
        zip(model.symbols, model.weighted_average_correlation, strict=True)
    )
    return (
        risk_by_symbol,
        volatility_by_symbol,
        modeled_capital_by_symbol,
        risk_delta_by_symbol,
        average_correlation_by_symbol,
    )


def _historical_risk_evidence(
    historical: HistoricalRiskResult,
    provider: str,
    synthetic_demo_history: bool,
    hypothetical_demo_history: bool,
) -> tuple[RiskEvidence, str]:
    evidence = RiskEvidence(
        status="historical_adjusted_returns",
        confidence="medium",
        security_return_observations=historical.observations,
        provider=provider,
        estimator="Ledoit-Wolf shrinkage",
        start_date=historical.start_date,
        end_date=historical.end_date,
        annualization_periods=HISTORICAL_ANNUALIZATION_PERIODS,
        shrinkage=historical.shrinkage,
        observed_inputs=[
            (
                "Deterministic synthetic adjusted daily closes for the illustrative portfolio"
                if synthetic_demo_history
                else "Split- and dividend-adjusted daily closes"
            ),
            "Exact shared price dates ending at the portfolio snapshot",
            "Current snapshot market values for eligible-universe weights",
            *(
                [
                    "Material near-history exceptions that pass explicit weight, coverage, "
                    "and shared-window retention gates"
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
                "Synthetic security paths are illustrative inputs, not observed market "
                "returns, forecasts, or provider research."
                if synthetic_demo_history
                else (
                    "Observed security prices support a hypothetical model portfolio, not an "
                    "investor account record."
                    if hypothetical_demo_history
                    else "Security price returns are not broker-verified account returns."
                )
            ),
            *(
                ["Synthetic paths are not broker-verified account returns."]
                if synthetic_demo_history
                else []
            ),
            "No issuer, sector, factor, intraday, or tail-risk probability model.",
            (
                "Historically ineligible holdings are excluded from covariance, optimizer, "
                "and modeled-shock calculations rather than assigned proxy rows."
            ),
            *(
                [
                    "A material holding may use less than the standard three-year history "
                    "only when the typed near-history exception is disclosed."
                ]
                if historical.history_exceptions
                else []
            ),
        ],
        exclusions=historical.exclusions,
        history_exceptions=historical.history_exceptions,
    )
    detail = (
        (
            "Illustrative Ledoit-Wolf covariance from exact-calendar deterministic synthetic "
            "adjusted daily returns, annualized over 252 return periods."
        )
        if synthetic_demo_history
        else (
            "Illustrative Ledoit-Wolf covariance from exact-calendar observed adjusted daily "
            "returns, annualized over 252 return periods."
            if hypothetical_demo_history
            else (
                "Ledoit-Wolf covariance from exact-calendar adjusted daily returns, annualized "
                "over 252 return periods."
            )
        )
    )
    if historical.history_exceptions:
        detail += (
            " Material near-history exception: "
            + ", ".join(item.symbol for item in historical.history_exceptions)
            + "."
        )
    return evidence, detail


def _proxy_risk_evidence(historical: HistoricalRiskResult) -> tuple[RiskEvidence, str]:
    limitations = [
        "No security-level return history passed the historical model gates.",
        "No issuer, sector, or factor exposures",
        "No tail-risk probability model",
        (
            "Unsupported holdings, if present, are excluded from modeled variance and left "
            "unshocked in scenarios."
        ),
    ]
    if historical.failure_reason:
        limitations.insert(0, historical.failure_reason)
    return (
        RiskEvidence(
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
            limitations=limitations,
            exclusions=historical.exclusions,
        ),
        (
            "Historical common-return gates were not met; using type-based volatility priors "
            "and constant proxy correlations."
        ),
    )


def _risk_summary(
    model: RiskModel,
    model_name: str,
    holdings: list[Holding],
    positive: list[Holding],
    total_value: float,
    historical: HistoricalRiskResult,
    historical_provider: str,
    synthetic_demo_history: bool,
    hypothetical_demo_history: bool,
    include_full_risk_matrix: bool,
) -> tuple[RiskSummary, float]:
    modeled_symbols = set(model.symbols)
    modeled_value = sum(item.market_value for item in positive if item.symbol in modeled_symbols)
    risk_deltas = model.risk_contribution - model.weights
    effective_risk = 1.0 / float(np.square(model.risk_contribution).sum())
    largest_risk_index = int(np.argmax(model.risk_contribution))
    weighted_input_volatility = float(model.weights @ model.volatility)
    diversification_benefit = (
        1.0 - model.portfolio_volatility / weighted_input_volatility
        if weighted_input_volatility > 0
        else None
    )
    evidence, detail = (
        _historical_risk_evidence(
            historical,
            historical_provider,
            synthetic_demo_history,
            hypothetical_demo_history,
        )
        if historical.model is not None
        else _proxy_risk_evidence(historical)
    )
    return (
        RiskSummary(
            available=True,
            model=model_name,
            modeled_volatility=model.portfolio_volatility,
            effective_risk_contributors=effective_risk,
            largest_contributor_symbol=model.symbols[largest_risk_index],
            largest_contributor_share=float(model.risk_contribution[largest_risk_index]),
            largest_contributor_delta=float(risk_deltas[largest_risk_index]),
            diversification_benefit=diversification_benefit,
            coverage=modeled_value / total_value,
            detail=detail,
            evidence=evidence,
            matrix=project_risk_matrix(model, include_all=include_full_risk_matrix),
            stress_scenarios=build_stress_scenarios(
                [item for item in holdings if item.symbol in modeled_symbols],
                total_value,
            ),
        ),
        modeled_value,
    )


def _risk_optimizations(model: RiskModel, modeled_value: float) -> list[OptimizationResult]:
    results: list[OptimizationResult] = []
    optimizers = [
        ("gmv", "Minimum variance · 27% path", minimum_variance),
        ("erc", "Equal risk contribution · 27% path", equal_risk_contribution),
        ("hrp", "Hierarchical risk parity · 27% path", hierarchical_risk_parity),
    ]
    for key, label, optimizer in optimizers:
        destination, success, message = optimizer(model.covariance)
        results.append(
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
    return results


def _ready_frontier(
    historical: HistoricalRiskResult,
    model: RiskModel,
    model_name: str,
    modeled_value: float,
    expected_returns: np.ndarray,
    frontier_points: list,
    feasible_points: list,
    minimum_result: tuple[np.ndarray, bool, str],
    sharpe_result: tuple[np.ndarray, bool, str],
    risk_parity_result: tuple[np.ndarray, bool, str],
    return_methodology: str,
    synthetic_demo_history: bool,
    hypothetical_demo_history: bool,
    candidate_symbols: list[str],
    candidate_exclusions: list[RiskAssetExclusion],
) -> EfficientFrontierAnalysis:
    minimum_target, minimum_success, minimum_message = minimum_result
    sharpe_target, sharpe_success, sharpe_message = sharpe_result
    risk_parity_target, risk_parity_success, risk_parity_message = risk_parity_result
    candidate_detail = (
        (
            f" {len(candidate_symbols)} candidate "
            f"{'asset' if len(candidate_symbols) == 1 else 'assets'} "
            f"({', '.join(candidate_symbols)}) "
            "enter the frontier universe at zero current weight; the covariance is refit over "
            "the same shared dates, so the current portfolio's modeled volatility can differ "
            "slightly from the Risk page."
        )
        if candidate_symbols
        else ""
    )
    return EfficientFrontierAnalysis(
        available=True,
        gate="ready",
        candidate_symbols=candidate_symbols,
        candidate_exclusions=candidate_exclusions,
        detail=(
            (
                "An illustrative ex-post constrained frontier from the same deterministic "
                "synthetic adjusted-return window as the covariance model; synthetic "
                "arithmetic returns are not observations or forecasts."
            )
            if synthetic_demo_history
            else (
                "An illustrative ex-post constrained frontier from the same observed "
                "adjusted-return window as the hypothetical model portfolio; historical "
                "arithmetic returns are not account returns or forecasts."
                if hypothetical_demo_history
                else (
                    "An ex-post constrained frontier from the same adjusted-return window as "
                    "the historical covariance model; historical arithmetic returns are not "
                    "forecasts."
                )
            )
        )
        + candidate_detail,
        return_methodology=return_methodology,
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


def _frontier_analysis(
    historical: HistoricalRiskResult,
    model: RiskModel,
    model_name: str,
    modeled_value: float,
    return_methodology: str,
    synthetic_demo_history: bool,
    hypothetical_demo_history: bool,
    candidate_prices: list[SecurityPriceSeries] | None = None,
) -> EfficientFrontierAnalysis:
    if historical.model is None or historical.return_observations is None:
        return _unavailable_frontier(
            "missing_historical_returns",
            (
                "A return frontier and maximum-Sharpe scenario require at least two holdings "
                "that pass the shared historical adjusted-close gates. The existing risk-only "
                "paths remain available from the proxy covariance model."
            ),
            return_methodology=return_methodology,
        )
    candidate_symbols: list[str] = []
    candidate_exclusions: list[RiskAssetExclusion] = []
    if candidate_prices:
        extension = extend_historical_model_with_candidates(historical, candidate_prices)
        if extension is not None:
            candidate_symbols = extension.candidate_symbols
            candidate_exclusions = extension.exclusions
            if extension.candidate_symbols:
                widened = _solve_frontier(
                    historical,
                    extension.model,
                    extension.return_observations,
                    model_name,
                    modeled_value,
                    return_methodology,
                    synthetic_demo_history,
                    hypothetical_demo_history,
                    candidate_symbols,
                    candidate_exclusions,
                )
                if widened.available:
                    return widened
                candidate_symbols = []
                candidate_exclusions = [
                    *candidate_exclusions,
                    *(
                        RiskAssetExclusion(
                            symbol=symbol,
                            reason=(
                                "The frontier solver could not establish a stable boundary "
                                f"with this candidate included: {widened.detail}"
                            ),
                        )
                        for symbol in extension.candidate_symbols
                    ),
                ]
    return _solve_frontier(
        historical,
        model,
        historical.return_observations,
        model_name,
        modeled_value,
        return_methodology,
        synthetic_demo_history,
        hypothetical_demo_history,
        candidate_symbols,
        candidate_exclusions,
    )


def _solve_frontier(
    historical: HistoricalRiskResult,
    model: RiskModel,
    return_observations: np.ndarray,
    model_name: str,
    modeled_value: float,
    return_methodology: str,
    synthetic_demo_history: bool,
    hypothetical_demo_history: bool,
    candidate_symbols: list[str],
    candidate_exclusions: list[RiskAssetExclusion],
) -> EfficientFrontierAnalysis:
    expected_returns = return_observations.mean(axis=0) * HISTORICAL_ANNUALIZATION_PERIODS
    frontier_points, frontier_success, frontier_message = efficient_frontier(
        expected_returns,
        model.covariance,
    )
    minimum_result = minimum_variance(model.covariance)
    sharpe_result = maximum_sharpe(expected_returns, model.covariance)
    risk_parity_result = equal_risk_contribution(model.covariance)
    try:
        feasible_points = sample_feasible_portfolios(expected_returns, model.covariance)
        feasible_message = "Deterministic feasible portfolio sample completed"
    except ValueError as exc:
        feasible_points = []
        feasible_message = str(exc)
    readiness = [
        (frontier_success, frontier_message),
        (minimum_result[1], minimum_result[2]),
        (sharpe_result[1], sharpe_result[2]),
        (risk_parity_result[1], risk_parity_result[2]),
        (bool(feasible_points), feasible_message),
    ]
    if all(success for success, _ in readiness):
        return _ready_frontier(
            historical,
            model,
            model_name,
            modeled_value,
            expected_returns,
            frontier_points,
            feasible_points,
            minimum_result,
            sharpe_result,
            risk_parity_result,
            return_methodology,
            synthetic_demo_history,
            hypothetical_demo_history,
            candidate_symbols,
            candidate_exclusions,
        )
    failure = next(
        (message for success, message in readiness if not success),
        "The efficient-frontier workspace could not be established.",
    )
    return _unavailable_frontier(
        "insufficient_return_dispersion" if "do not span" in failure else "solver_failed",
        failure,
        historical_observations=historical.observations,
        return_methodology=return_methodology,
    ).model_copy(update={"candidate_exclusions": candidate_exclusions})


def _unavailable_risk_projection(
    positive: list[Holding],
    total_value: float,
    detail: str,
    model_name: str,
) -> _RiskProjection:
    modeled_value = sum(item.market_value for item in positive if item.supported)
    summary = RiskSummary(
        available=False,
        model="Unavailable",
        coverage=modeled_value / total_value,
        detail=detail,
        evidence=RiskEvidence(
            status="unavailable",
            confidence=None,
            security_return_observations=0,
            observed_inputs=[],
            assumed_inputs=[],
            limitations=[detail],
        ),
        matrix=None,
        stress_scenarios=[],
    )
    return _RiskProjection(
        summary=summary,
        optimizations=[],
        frontier=_unavailable_frontier("risk_unavailable", detail),
        model_name=model_name,
        risk_by_symbol={},
        volatility_by_symbol={},
        modeled_capital_by_symbol={},
        risk_delta_by_symbol={},
        average_correlation_by_symbol={},
    )


def _build_risk_projection(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    positive: list[Holding],
    total_value: float,
    security_prices: list[SecurityPriceSeries],
    include_full_risk_matrix: bool,
    candidate_prices: list[SecurityPriceSeries] | None = None,
) -> _RiskProjection:
    historical = build_historical_risk_model(
        holdings,
        security_prices,
        portfolio.snapshot_date,
    )
    providers = {series.provider for series in security_prices if series.points}
    historical_provider = next(iter(providers)) if len(providers) == 1 else "mixed"
    synthetic_demo_history = portfolio.is_demo and providers == {"synthetic_demo"}
    hypothetical_demo_history = portfolio.is_demo and bool(providers) and not synthetic_demo_history
    return_methodology = (
        SYNTHETIC_DEMO_FRONTIER_RETURN_METHODOLOGY
        if synthetic_demo_history
        else FRONTIER_RETURN_METHODOLOGY
    )
    model_name = (
        "historical_shrinkage_v1" if historical.model is not None else "proxy_covariance_v1"
    )
    try:
        model = historical.model or build_proxy_risk_model(holdings)
        summary, modeled_value = _risk_summary(
            model,
            model_name,
            holdings,
            positive,
            total_value,
            historical,
            historical_provider,
            synthetic_demo_history,
            hypothetical_demo_history,
            include_full_risk_matrix,
        )
        metric_maps = _risk_metric_maps(model)
        return _RiskProjection(
            summary=summary,
            optimizations=_risk_optimizations(model, modeled_value),
            frontier=_frontier_analysis(
                historical,
                model,
                model_name,
                modeled_value,
                return_methodology,
                synthetic_demo_history,
                hypothetical_demo_history,
                candidate_prices,
            ),
            model_name=model_name,
            risk_by_symbol=metric_maps[0],
            volatility_by_symbol=metric_maps[1],
            modeled_capital_by_symbol=metric_maps[2],
            risk_delta_by_symbol=metric_maps[3],
            average_correlation_by_symbol=metric_maps[4],
        )
    except ValueError as exc:
        return _unavailable_risk_projection(positive, total_value, str(exc), model_name)


def _factor_capability_status(analysis: FactorAnalysis) -> str:
    if analysis.available:
        return f"{analysis.coverage:.0%} covered"
    statuses = {
        "long_only_scope": "Long-only scope",
        "missing_evidence": "Needs factor profile",
        "incomplete_coverage": "Incomplete coverage",
        "stale_evidence": "Evidence stale",
    }
    return statuses.get(analysis.gate, "Unavailable")


def _daily_return_capability_status(daily_returns: DailyReturnSeries) -> str:
    if daily_returns.evidence_status == "modified_dietz_estimate":
        return "Modified Dietz estimate"
    if daily_returns.evidence_status == "hypothetical_historical":
        return "Hypothetical historical simulation"
    if daily_returns.available:
        return "Cash-flow reviewed"
    return "Needs daily return files"


def _default_passive_replica(daily_returns: DailyReturnSeries) -> PassiveReplicaAnalysis:
    if daily_returns.evidence_status == "hypothetical_historical":
        return unavailable_passive_replica(
            "The historical demo's passive factor replica has not finished preparing yet.",
            gate="not_generated",
        )
    if daily_returns.available:
        return unavailable_passive_replica(
            "Build a historical factor-loading replica from the reviewed daily return series.",
            gate="not_generated",
        )
    return unavailable_passive_replica(
        "A complete cash-flow-reviewed daily return series is required.",
        gate="missing_daily_returns",
    )


def build_dashboard(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    history: list[HistoryPeriod],
    issues: list[ValidationIssue],
    daily_returns: DailyReturnSeries | None = None,
    benchmark: BenchmarkSeries | None = None,
    security_prices: list[SecurityPriceSeries] | None = None,
    benchmark_stress_prices: SecurityPriceSeries | None = None,
    benchmark_stress_symbol: str = "SPY",
    benchmark_stress_name: str = "S&P 500 ETF proxy",
    benchmark_stress_provider: str = "tiingo",
    include_full_risk_matrix: bool = False,
    factor_model: FactorModelEvidence | None = None,
    passive_replica: PassiveReplicaAnalysis | None = None,
    candidate_prices: list[SecurityPriceSeries] | None = None,
) -> DashboardData:
    snapshot = PortfolioSnapshot.from_holdings(holdings)
    positive = list(snapshot.positive_holdings)
    total_value = snapshot.total_value
    weights = snapshot.weights
    sorted_weights = sorted(weights.values(), reverse=True)
    effective_holdings = 1.0 / sum(value**2 for value in weights.values())
    largest = max(positive, key=lambda item: item.market_value)

    risk = _build_risk_projection(
        portfolio,
        holdings,
        positive,
        total_value,
        security_prices or [],
        include_full_risk_matrix,
        candidate_prices,
    )
    benchmark_stress = build_benchmark_stress_analysis(
        holdings,
        security_prices or [],
        benchmark_stress_prices,
        portfolio.snapshot_date,
        benchmark_symbol=benchmark_stress_symbol,
        benchmark_name=benchmark_stress_name,
        benchmark_provider=benchmark_stress_provider,
        shock=BENCHMARK_STRESS_DEFAULT_SHOCK,
    )
    risk_summary = risk.summary.model_copy(update={"benchmark_stress": benchmark_stress})
    optimization_results = risk.optimizations
    frontier_analysis = risk.frontier
    model_name = risk.model_name
    risk_by_symbol = risk.risk_by_symbol
    volatility_by_symbol = risk.volatility_by_symbol
    modeled_capital_by_symbol = risk.modeled_capital_by_symbol
    risk_delta_by_symbol = risk.risk_delta_by_symbol
    average_correlation_by_symbol = risk.average_correlation_by_symbol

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
    passive_replica = passive_replica or _default_passive_replica(daily_returns)
    factor_analysis = analyze_factor_model(portfolio.snapshot_date, holdings, factor_model)
    factor_status = _factor_capability_status(factor_analysis)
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
            status=_daily_return_capability_status(daily_returns),
            detail=daily_returns.detail,
        ),
        Capability(
            key="tear_sheet",
            label="Detailed performance",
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
