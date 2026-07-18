from __future__ import annotations

from portfolio_analyst.types import (
    AnalysisPreparation,
    AnalysisPreparationTask,
    BenchmarkSeries,
    FactorCompilation,
    Holding,
    PassiveReplicaCompilation,
    PortfolioRecord,
    RiskSummary,
    SecurityHistoryJob,
)

from app.market_data.quota import ProviderCapacitySnapshot, estimate_provider_ready_at

ACTIVE_STATUSES = {"queued", "running", "paused"}


def _factor_task(
    compilation: FactorCompilation | None,
    *,
    factor_source_configured: bool,
) -> AnalysisPreparationTask:
    if compilation is None:
        return AnalysisPreparationTask(
            key="style_factors",
            label="Style exposures",
            status="queued" if factor_source_configured else "action_required",
            detail=(
                "Style analysis is waiting to be queued."
                if factor_source_configured
                else "Configure market data or a reviewed factor source to prepare style exposures."
            ),
        )
    progress = compilation.progress
    issue = compilation.issues[0] if compilation.issues else None
    status = {
        "queued": "queued",
        "running": "running",
        "paused": "paused",
        "ready": "ready",
        "blocked": "action_required",
        "failed": "failed",
    }[compilation.status]
    if compilation.status == "ready":
        detail = "Current style exposures are ready to review."
    elif compilation.status == "paused":
        detail = (
            "Market-data capacity is temporarily unavailable; preparation resumes automatically."
        )
    elif issue is not None:
        detail = issue.message
    elif compilation.status == "queued":
        detail = "Style evidence is queued for this portfolio snapshot."
    else:
        detail = "Collecting and validating style evidence for the current holdings."
    return AnalysisPreparationTask(
        key="style_factors",
        label="Style exposures",
        status=status,
        detail=detail,
        completed_units=progress.completed_holdings,
        total_units=progress.total_holdings,
        cached_units=progress.cached_holdings,
        fetched_units=progress.fetched_holdings,
        next_retry_at=compilation.next_retry_at,
    )


def _passive_task(
    compilation: PassiveReplicaCompilation | None,
    *,
    market_data_configured: bool,
) -> AnalysisPreparationTask:
    if compilation is None:
        return AnalysisPreparationTask(
            key="passive_replica",
            label="Passive comparison",
            status="queued" if market_data_configured else "action_required",
            detail=(
                "Passive comparison is waiting to be queued."
                if market_data_configured
                else "Configure market data to prepare a passive comparison."
            ),
        )
    progress = compilation.progress
    if (
        compilation.status == "blocked"
        and compilation.issue
        and compilation.issue.code
        in {
            "daily_returns_unavailable",
            "insufficient_history",
        }
    ):
        status = "not_eligible"
    else:
        status = {
            "queued": "queued",
            "running": "running",
            "paused": "paused",
            "ready": "ready",
            "blocked": "action_required",
            "failed": "failed",
        }[compilation.status]
    if compilation.status == "ready":
        detail = "The fitted passive comparison is ready to review."
    elif compilation.status == "paused":
        detail = (
            "Market-data capacity is temporarily unavailable; preparation resumes automatically."
        )
    elif compilation.issue is not None:
        detail = compilation.issue.message
    elif compilation.status == "queued":
        detail = "Passive comparison is queued for the reviewed return history."
    else:
        detail = "Preparing proxy prices, factor alignment, and held-out validation."
    return AnalysisPreparationTask(
        key="passive_replica",
        label="Passive comparison",
        status=status,
        detail=detail,
        completed_units=progress.completed_symbols,
        total_units=progress.total_symbols,
        cached_units=progress.cached_symbols,
        fetched_units=progress.fetched_symbols,
        next_retry_at=compilation.next_retry_at,
    )


def _benchmark_task(
    benchmark: BenchmarkSeries,
    *,
    market_data_configured: bool,
    work_active: bool,
) -> AnalysisPreparationTask:
    if benchmark.available:
        return AnalysisPreparationTask(
            key="benchmark",
            label="Broad benchmark",
            status="ready",
            detail="The configured broad-market comparison is ready.",
            completed_units=1,
            total_units=1,
            cached_units=1,
        )
    if not market_data_configured:
        return AnalysisPreparationTask(
            key="benchmark",
            label="Broad benchmark",
            status="action_required",
            detail="Configure market data to enable the broad-market comparison.",
            total_units=1,
        )
    return AnalysisPreparationTask(
        key="benchmark",
        label="Broad benchmark",
        status="running" if work_active else "failed",
        detail=(
            "Preparing the configured broad-market return history."
            if work_active
            else benchmark.detail
        ),
        total_units=1,
    )


def _security_task(
    risk: RiskSummary,
    holdings: list[Holding],
    job: SecurityHistoryJob | None,
    *,
    market_data_configured: bool,
) -> AnalysisPreparationTask:
    eligible = {
        holding.symbol.upper()
        for holding in holdings
        if holding.supported
        and holding.market_value > 0
        and holding.security_type.strip().casefold() != "cash"
    }
    total = len(eligible)
    if job is None:
        return AnalysisPreparationTask(
            key="security_history",
            label="Historical risk inputs",
            status="queued" if market_data_configured else "action_required",
            detail=(
                "Historical risk inputs are waiting to be queued."
                if market_data_configured
                else "Configure market data to prepare eligible security histories."
            ),
            total_units=total,
        )
    progress = job.progress
    processed = progress.completed_symbols + progress.failed_symbols
    if job.status in {"queued", "running", "paused"}:
        detail = {
            "queued": "Eligible security histories are queued for this portfolio revision.",
            "running": "Collecting adjusted-close histories for eligible securities.",
            "paused": (
                job.issue_detail
                or (
                    "Market-data capacity is temporarily unavailable; preparation resumes "
                    "automatically."
                )
            ),
        }[job.status]
        return AnalysisPreparationTask(
            key="security_history",
            label="Historical risk inputs",
            status=job.status,
            detail=detail,
            completed_units=processed,
            total_units=total,
            cached_units=progress.cached_symbols,
            fetched_units=progress.fetched_symbols,
            next_retry_at=job.next_retry_at,
        )
    if job.status == "blocked":
        return AnalysisPreparationTask(
            key="security_history",
            label="Historical risk inputs",
            status="action_required",
            detail=job.issue_detail or "Market-data setup needs attention.",
            completed_units=processed,
            total_units=total,
            cached_units=progress.cached_symbols,
            fetched_units=progress.fetched_symbols,
        )
    if job.status == "failed":
        return AnalysisPreparationTask(
            key="security_history",
            label="Historical risk inputs",
            status="failed",
            detail=job.issue_detail or "Historical risk input preparation stopped.",
            completed_units=processed,
            total_units=total,
            cached_units=progress.cached_symbols,
            fetched_units=progress.fetched_symbols,
        )
    status = "ready" if risk.evidence.status == "historical_adjusted_returns" else "not_eligible"
    gate_detail = next(
        (
            limitation
            for limitation in risk.evidence.limitations
            if "required" in limitation.casefold()
        ),
        risk.detail,
    )
    detail = (
        "Eligible security histories passed the historical-risk model gates."
        if status == "ready"
        else gate_detail
    )
    return AnalysisPreparationTask(
        key="security_history",
        label="Historical risk inputs",
        status=status,
        detail=detail,
        completed_units=processed,
        total_units=total,
        cached_units=progress.cached_symbols,
        fetched_units=progress.fetched_symbols,
    )


def _tiingo_request_units(
    task: AnalysisPreparationTask,
    *,
    child_provider: str | None = None,
) -> int:
    if task.status not in {"queued", "running", "paused"}:
        return 0
    if child_provider is not None and not child_provider.startswith("tiingo"):
        return 0
    return max(0, task.total_units - task.completed_units)


def build_analysis_preparation(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    benchmark: BenchmarkSeries,
    risk: RiskSummary,
    factor_compilation: FactorCompilation | None,
    passive_compilation: PassiveReplicaCompilation | None,
    security_history_job: SecurityHistoryJob | None,
    *,
    market_data_configured: bool,
    factor_source_configured: bool,
    capacity: ProviderCapacitySnapshot | None,
) -> AnalysisPreparation | None:
    if portfolio.is_demo:
        return None

    work_active = any(
        compilation is not None and compilation.status in ACTIVE_STATUSES
        for compilation in (factor_compilation, passive_compilation)
    )
    tasks = [
        _benchmark_task(
            benchmark,
            market_data_configured=market_data_configured,
            work_active=work_active,
        ),
        _passive_task(
            passive_compilation,
            market_data_configured=market_data_configured,
        ),
        _factor_task(
            factor_compilation,
            factor_source_configured=factor_source_configured,
        ),
        _security_task(
            risk,
            holdings,
            security_history_job,
            market_data_configured=market_data_configured,
        ),
    ]

    if capacity is not None and market_data_configured:
        cumulative_requests = 0
        estimated: list[AnalysisPreparationTask] = []
        for task in tasks:
            provider = None
            if task.key == "style_factors" and factor_compilation is not None:
                provider = factor_compilation.provider
            if task.key == "passive_replica" and passive_compilation is not None:
                provider = passive_compilation.provider
            if task.key == "security_history" and security_history_job is not None:
                provider = security_history_job.provider
            cumulative_requests += _tiingo_request_units(task, child_provider=provider)
            ready_at = None
            if task.status in {"queued", "running", "paused"}:
                ready_at = estimate_provider_ready_at(cumulative_requests, capacity)
                if task.next_retry_at is not None:
                    ready_at = max(ready_at, task.next_retry_at)
            estimated.append(task.model_copy(update={"estimated_ready_at": ready_at}))
        tasks = estimated

    statuses = {task.status for task in tasks}
    if "running" in statuses or "queued" in statuses:
        status = "running"
    elif "paused" in statuses:
        status = "paused"
    elif statuses == {"ready"}:
        status = "ready"
    elif "action_required" in statuses:
        status = "action_required" if statuses <= {"action_required", "not_eligible"} else "partial"
    elif "failed" in statuses:
        status = "failed" if statuses <= {"failed", "not_eligible"} else "partial"
    elif "ready" in statuses:
        status = "partial"
    else:
        status = "not_started"

    requested = [
        compilation.requested_at
        for compilation in (factor_compilation, passive_compilation, security_history_job)
        if compilation is not None
    ]
    estimates = [task.estimated_ready_at for task in tasks if task.estimated_ready_at]
    retry_times = [task.next_retry_at for task in tasks if task.next_retry_at]
    if status in {"running", "paused"}:
        detail = "Your account is ready while its supporting analysis finishes in the background."
    elif status == "ready":
        detail = "Provider-backed analysis is ready for this portfolio revision."
    elif status in {"action_required", "partial"}:
        detail = "Some analysis is available; review the items that need attention."
    elif status == "failed":
        detail = "Preparation stopped before all eligible analysis became available."
    else:
        detail = "No automatic analysis preparation has started for this portfolio revision."

    if not market_data_configured:
        estimate_detail = (
            "Market data is not configured, so benchmark, passive comparison, and historical "
            "risk preparation cannot be estimated."
        )
    elif retry_times:
        estimate_detail = "Waiting work resumes automatically after the displayed provider reset."
    elif estimates:
        estimate_detail = "Conservative estimate based on remaining work and local provider limits."
    else:
        estimate_detail = "No provider wait is currently estimated."

    return AnalysisPreparation(
        status=status,
        detail=detail,
        market_data_configured=market_data_configured,
        factor_source_configured=factor_source_configured,
        requested_at=min(requested) if requested else None,
        estimated_ready_at=max(estimates) if estimates else None,
        estimate_detail=estimate_detail,
        tasks=tasks,
    )
