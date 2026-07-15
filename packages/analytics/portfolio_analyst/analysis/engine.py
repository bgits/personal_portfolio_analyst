from datetime import UTC, datetime

import numpy as np

from portfolio_analyst.analysis.optimization import (
    equal_risk_contribution,
    hierarchical_risk_parity,
    minimum_variance,
    portfolio_volatility,
    transition_path,
)
from portfolio_analyst.analysis.performance import calculate_performance
from portfolio_analyst.analysis.risk import (
    build_proxy_risk_model,
    build_stress_scenarios,
    project_risk_matrix,
)
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.types import (
    AllocationSlice,
    BenchmarkSeries,
    Capability,
    ConcentrationSummary,
    DailyReturnSeries,
    DashboardData,
    HistoryPeriod,
    Holding,
    HoldingMetric,
    OptimizationResult,
    PortfolioRecord,
    RiskEvidence,
    RiskSummary,
    ValidationIssue,
    WeightTarget,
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


def build_dashboard(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    history: list[HistoryPeriod],
    issues: list[ValidationIssue],
    daily_returns: DailyReturnSeries | None = None,
    benchmark: BenchmarkSeries | None = None,
) -> DashboardData:
    positive = [item for item in holdings if item.market_value > 0]
    total_value = sum(item.market_value for item in positive)
    weights = {item.symbol: item.market_value / total_value for item in positive}
    sorted_weights = sorted(weights.values(), reverse=True)
    effective_holdings = 1.0 / sum(value**2 for value in weights.values())
    largest = max(positive, key=lambda item: item.market_value)

    model = None
    risk_summary: RiskSummary
    optimization_results: list[OptimizationResult] = []
    risk_by_symbol: dict[str, float] = {}
    volatility_by_symbol: dict[str, float] = {}
    modeled_capital_by_symbol: dict[str, float] = {}
    risk_delta_by_symbol: dict[str, float] = {}
    average_correlation_by_symbol: dict[str, float] = {}
    modeled_value = sum(item.market_value for item in positive if item.supported)
    coverage = modeled_value / total_value
    try:
        model = build_proxy_risk_model(holdings)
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
        risk_summary = RiskSummary(
            available=True,
            model="proxy_covariance_v1",
            modeled_volatility=model.portfolio_volatility,
            effective_risk_contributors=effective_risk,
            largest_contributor_symbol=model.symbols[largest_risk_index],
            largest_contributor_share=float(model.risk_contribution[largest_risk_index]),
            largest_contributor_delta=float(risk_deltas[largest_risk_index]),
            diversification_benefit=diversification_benefit,
            coverage=coverage,
            detail=(
                "Regularized proxy using type-based volatility priors and constant correlations."
            ),
            evidence=RiskEvidence(
                status="assumption_based_proxy",
                confidence="low",
                security_return_observations=0,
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
                limitations=[
                    "No security-level return history",
                    "No issuer, sector, or factor exposures",
                    "No tail-risk probability model",
                    (
                        "Unsupported holdings, if present, are excluded from modeled "
                        "variance and left unshocked in scenarios."
                    ),
                ],
            ),
            matrix=project_risk_matrix(model),
            stress_scenarios=build_stress_scenarios(holdings, total_value),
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
    except ValueError as exc:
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
            label="Proxy risk",
            available=risk_summary.available,
            status="Modeled" if risk_summary.available else "Unavailable",
            detail=risk_summary.detail,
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
            status=(
                f"{benchmark.symbol} · {benchmark.provider}"
                if benchmark.available
                else "Unavailable"
            ),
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
        performance=performance,
        daily_returns=daily_returns,
        benchmark=benchmark,
        tear_sheet=tear_sheet,
        capabilities=capabilities,
        validation_issues=issues,
        generated_at=datetime.now(UTC),
    )
