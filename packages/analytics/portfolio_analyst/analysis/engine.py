from datetime import UTC, datetime

import numpy as np

from portfolio_analyst.analysis.factors import analyze_factor_model
from portfolio_analyst.analysis.optimization import (
    equal_risk_contribution,
    hierarchical_risk_parity,
    minimum_variance,
    portfolio_volatility,
    transition_path,
)
from portfolio_analyst.analysis.passive_replica import unavailable_passive_replica
from portfolio_analyst.analysis.performance import calculate_performance
from portfolio_analyst.analysis.risk import build_proxy_risk_model
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.types import (
    AllocationSlice,
    BenchmarkSeries,
    Capability,
    ConcentrationSummary,
    DailyReturnSeries,
    DashboardData,
    FactorModelEvidence,
    HistoryPeriod,
    Holding,
    HoldingMetric,
    OptimizationResult,
    PassiveReplicaAnalysis,
    PortfolioRecord,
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
    factor_model: FactorModelEvidence | None = None,
    passive_replica: PassiveReplicaAnalysis | None = None,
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
    modeled_value = sum(item.market_value for item in positive if item.supported)
    coverage = modeled_value / total_value
    try:
        model = build_proxy_risk_model(holdings)
        risk_by_symbol = dict(zip(model.symbols, model.risk_contribution, strict=True))
        volatility_by_symbol = dict(zip(model.symbols, model.volatility, strict=True))
        effective_risk = 1.0 / float(np.square(model.risk_contribution).sum())
        risk_summary = RiskSummary(
            available=True,
            model="proxy_covariance_v1",
            modeled_volatility=model.portfolio_volatility,
            effective_risk_contributors=effective_risk,
            coverage=coverage,
            detail=(
                "Regularized proxy using type-based volatility priors and constant correlations."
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
    except ValueError as exc:
        risk_summary = RiskSummary(
            available=False,
            model="Unavailable",
            coverage=coverage,
            detail=str(exc),
        )

    holding_metrics = [
        HoldingMetric(
            **item.model_dump(),
            weight=weights.get(item.symbol, 0.0),
            volatility=volatility_by_symbol.get(item.symbol),
            risk_contribution=risk_by_symbol.get(item.symbol),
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
            label="Proxy risk",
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
