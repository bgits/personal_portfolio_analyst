import asyncio
import hashlib
import json
import logging
import re
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, cast

import numpy as np
from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from portfolio_analyst import (
    apply_cash_flow_resolutions,
    build_dashboard,
    calculate_daily_return_series,
    cash_flow_candidate_fingerprint,
    cash_flow_candidate_id,
    parse_cash_flow_evidence_files,
    parse_factor_profiles,
    parse_fidelity_balance_history,
    parse_fidelity_position_files,
    parse_fidelity_positions,
    parse_monthly_history,
)
from portfolio_analyst.analysis.benchmark import align_benchmark_prices
from portfolio_analyst.analysis.benchmark_stress import build_benchmark_stress_analysis
from portfolio_analyst.analysis.black_litterman import analyze_black_litterman
from portfolio_analyst.analysis.constant_exposure import (
    apply_constant_exposure,
)
from portfolio_analyst.analysis.factors import analyze_factor_model, optimize_factor_transition
from portfolio_analyst.analysis.hypothetical_portfolio import (
    build_quarterly_rebalanced_hypothetical_portfolio,
)
from portfolio_analyst.analysis.optimization import portfolio_sharpe, portfolio_volatility
from portfolio_analyst.analysis.passive_leverage import (
    PassiveLeverageError,
    build_passive_leverage_analysis,
)
from portfolio_analyst.analysis.risk import (
    HISTORICAL_ANNUALIZATION_PERIODS,
    build_historical_risk_model,
    extend_historical_model_with_candidates,
)
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.analysis.ulcer_mix import (
    UlcerMixError,
    cagr_of_wealth,
    optimize_ulcer_mix,
    price_matrix,
    quarterly_rebalanced_wealth,
    return_per_ulcer,
    slice_prices,
    ulcer_index_of_wealth,
)
from portfolio_analyst.contracts.factors import FactorModelEvidence
from portfolio_analyst.ingest.fidelity_activity import CashFlowEvidence, CashFlowResolution
from portfolio_analyst.types import (
    BenchmarkSeries,
    BenchmarkStressAnalysis,
    BenchmarkStressRequest,
    BlackLittermanAnalysis,
    BlackLittermanRequest,
    DailyReturnSeries,
    DashboardData,
    FactorCompilation,
    FactorCompilationIssue,
    FactorCompilationProgress,
    FactorPolicy,
    FactorTransitionResult,
    HistoryWindow,
    Holding,
    PassiveLeverageAnalysis,
    PassiveLeverageRequest,
    PassiveReplicaCatalogItem,
    PassiveReplicaCompilation,
    PassiveReplicaCompilationIssue,
    PassiveReplicaCompilationProgress,
    PortfolioRecord,
    RiskAssetExclusion,
    RiskMatrix,
    SecurityHistoryJob,
    SecurityPriceSeries,
    TearSheetMetric,
    ValidationIssue,
    WhatIfMixFrontierPoint,
    WhatIfMixOptimizeRequest,
    WhatIfMixOptimizeResult,
    WhatIfMixOutcome,
    WhatIfMixRequest,
    WhatIfMixResult,
    WhatIfMixStability,
    WhatIfMixWeight,
)

from app.analysis_cache import FingerprintCache, input_fingerprint
from app.bundled_demo_history import BundledDemoFactorSource, BundledDemoPriceProvider
from app.demo import (
    DEMO_PORTFOLIO_NAME,
    LEGACY_DEMO_PORTFOLIO_NAME,
    demo_factor_model,
    demo_issues,
)
from app.exports import (
    build_account_balances_csv,
    build_analysis_export_zip,
    build_daily_performance_csv,
    build_holdings_csv,
    spreadsheet_safe_cell,
)
from app.factor_data.orchestration import (
    AUTOMATED_FACTOR_FORMULA_VERSION,
    AUTOMATED_FACTOR_MODEL_ID,
    block_factor_compilation,
    factor_model_readiness,
    holdings_fingerprint,
    run_factor_compilation,
    unavailable_provider_issues,
)
from app.factor_data.provider import (
    FactorEvidenceProvider,
    FactorProviderError,
    factor_provider_from_env,
)
from app.factor_data.public_sources import public_source_factor_provider_from_env
from app.historical_demo import (
    HISTORICAL_DEMO_BENCHMARK_NAME,
    HISTORICAL_DEMO_BENCHMARK_SYMBOL,
    HISTORICAL_DEMO_END,
    HISTORICAL_DEMO_PROVIDER,
    HISTORICAL_DEMO_SCENARIOS,
    HISTORICAL_DEMO_START,
    HISTORICAL_DEMO_WINDOW_MIN_OBSERVATIONS,
    HISTORICAL_DEMO_WINDOW_PROVIDER,
    HISTORICAL_DEMO_WINDOW_SOURCE_LABEL,
    HistoricalDemoEvidence,
    HistoricalDemoScenario,
    HistoricalDemoSyncResult,
    HistoricalDemoWindow,
    historical_demo_scenario_for_portfolio,
    historical_demo_seed_holdings,
    historical_demo_window_for_portfolio,
    load_historical_demo,
    stored_demo_history_window,
    sync_historical_demo_cache,
    sync_historical_demo_window,
    unavailable_historical_demo_benchmark,
)
from app.http_models import (
    CashFlowReviewCandidate,
    CashFlowReviewPreview,
    FrontierCandidateRequest,
    HistoryWindowRequest,
    PortfolioDateRange,
    PortfolioRevisionSummary,
    PortfolioUpdatePreview,
    PortfolioUpdateResult,
    ProviderReadiness,
)
from app.market_data.benchmarks import (
    BenchmarkConfig,
    BenchmarkSyncResult,
    load_cached_benchmark,
    sync_benchmark_cache,
    tiingo_provider_from_env,
)
from app.market_data.quota import ProviderQuotaDeferred, TiingoQuotaCoordinator
from app.market_data.security_history import (
    SecurityHistoryConfig,
    SecurityHistorySyncResult,
    eligible_security_holdings,
    load_cached_security_history,
    provider_symbol,
    security_history_provider_from_env,
    subtract_calendar_years,
    sync_security_history_cache,
    sync_symbol_history_cache,
)
from app.market_data.security_history_jobs import (
    initial_security_history_progress,
    project_security_history_cache_progress,
    run_security_history_job,
    security_history_input_fingerprint,
)
from app.market_data.tiingo import (
    AdjustedCloseProvider,
    BenchmarkPriceProvider,
    MarketDataProviderError,
)
from app.passive_replica.catalog import (
    PASSIVE_REPLICA_CATALOG,
    PASSIVE_REPLICA_CATALOG_VERSION,
)
from app.passive_replica.fingerprint import passive_replica_input_fingerprint
from app.passive_replica.orchestration import (
    ReplicaFactorSource,
    block_passive_replica_compilation,
    run_passive_replica_compilation,
)
from app.preparation import build_analysis_preparation
from app.repo import (
    ActiveFactorCompilationError,
    PortfolioDashboardInputs,
    PortfolioRepository,
    PortfolioRevisionConflictError,
)
from app.return_view_handoffs import (
    MAX_RETURN_VIEW_CSV_BYTES,
    HandoffAuthorizationError,
    HandoffConflictError,
    HandoffExpiredError,
    HandoffNotFoundError,
    ReturnViewHandoffCreateResult,
    ReturnViewHandoffRequest,
    ReturnViewHandoffStatus,
    ReturnViewHandoffStore,
    ReturnViewImportResult,
    parse_return_view_csv,
)

ROOT = Path(__file__).resolve().parents[3]
WEB_DIST = ROOT / "apps/web/dist"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EVIDENCE_FILES = 20
MAX_EVIDENCE_TOTAL_BYTES = 50 * 1024 * 1024
TRUSTED_HOSTS = {"localhost", "127.0.0.1", "::1", "testserver"}
TRUSTED_BROWSER_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://[::1]:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://[::1]:8000",
}


@dataclass
class AnalysisCaches:
    """Per-application memos of analysis results keyed by input fingerprints."""

    dashboard: FingerprintCache[DashboardData] = field(
        default_factory=lambda: FingerprintCache("dashboard", capacity=8)
    )
    what_if: FingerprintCache[WhatIfMixResult] = field(
        default_factory=lambda: FingerprintCache("what_if", capacity=32)
    )
    optimize: FingerprintCache[WhatIfMixOptimizeResult] = field(
        default_factory=lambda: FingerprintCache("optimize", capacity=16)
    )
    # Loaded price inputs with their content digests, keyed on the price-cache stamp.
    inputs: FingerprintCache[tuple[object, str]] = field(
        default_factory=lambda: FingerprintCache("inputs", capacity=24)
    )

    def clear(self) -> None:
        self.dashboard.clear()
        self.what_if.clear()
        self.optimize.clear()
        self.inputs.clear()


@dataclass(frozen=True)
class ApplicationDependencies:
    """Process-bound adapters and lifecycle policy for one API application."""

    repository: PortfolioRepository
    return_view_handoff_store: ReturnViewHandoffStore
    benchmark_provider: BenchmarkPriceProvider | None = None
    security_history_provider: AdjustedCloseProvider | None = None
    factor_evidence_provider: FactorEvidenceProvider | None = None
    passive_replica_price_provider: BenchmarkPriceProvider | None = None
    passive_replica_factor_source: ReplicaFactorSource | None = None
    seed_demo: bool = True
    run_startup_sync: bool = True
    run_background_jobs: bool = True
    analysis_caches: AnalysisCaches = field(default_factory=AnalysisCaches)


_default_repository = PortfolioRepository()
_default_return_view_handoff_store = ReturnViewHandoffStore()
logger = logging.getLogger(__name__)

_application_dependencies: ContextVar[ApplicationDependencies | None] = ContextVar(
    "portfolio_analyst_application_dependencies",
    default=None,
)


class _DependencyProxy:
    def __init__(self, attribute: str, fallback: object) -> None:
        self.attribute = attribute
        self.fallback = fallback

    def _target(self) -> object:
        dependencies = _application_dependencies.get()
        return getattr(dependencies, self.attribute) if dependencies else self.fallback

    def __getattr__(self, name: str):
        return getattr(self._target(), name)


repository = cast(PortfolioRepository, _DependencyProxy("repository", _default_repository))
_default_analysis_caches = AnalysisCaches()
analysis_caches = cast(
    AnalysisCaches, _DependencyProxy("analysis_caches", _default_analysis_caches)
)
benchmark_provider: BenchmarkPriceProvider | None = None
security_history_provider: AdjustedCloseProvider | None = None
factor_evidence_provider: FactorEvidenceProvider | None = None
passive_replica_price_provider: BenchmarkPriceProvider | None = None
passive_replica_factor_source: ReplicaFactorSource | None = None
return_view_handoff_store = cast(
    ReturnViewHandoffStore,
    _DependencyProxy("return_view_handoff_store", _default_return_view_handoff_store),
)


def _dependency_override(name: str, fallback):
    dependencies = _application_dependencies.get()
    return getattr(dependencies, name) if dependencies else fallback


def _tiingo_request_gate() -> TiingoQuotaCoordinator:
    return TiingoQuotaCoordinator(repository)


def _passive_replica_provider() -> BenchmarkPriceProvider | None:
    configured = _dependency_override(
        "passive_replica_price_provider",
        passive_replica_price_provider,
    )
    return configured or tiingo_provider_from_env(_tiingo_request_gate())


def _passive_replica_daily_returns(portfolio_id: str) -> DailyReturnSeries | None:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        return None
    if portfolio.is_demo:
        historical_demo = _historical_demo(portfolio)
        return historical_demo.daily_returns if historical_demo is not None else None
    return repository.get_daily_returns(portfolio_id)


def _security_history_provider(
    quota: TiingoQuotaCoordinator | None = None,
) -> AdjustedCloseProvider | None:
    configured = _dependency_override(
        "security_history_provider",
        security_history_provider,
    )
    return configured or security_history_provider_from_env(quota or _tiingo_request_gate())


def _factor_provider() -> FactorEvidenceProvider | None:
    configured = _dependency_override("factor_evidence_provider", factor_evidence_provider)
    return (
        configured
        or factor_provider_from_env()
        or public_source_factor_provider_from_env(repository, _tiingo_request_gate())
    )


async def _resume_due_factor_compilations() -> None:
    compilation_ids = repository.list_due_factor_compilation_ids()
    if not compilation_ids:
        return
    try:
        provider = _factor_provider()
    except FactorProviderError:
        return
    if provider is None:
        return
    for compilation_id in compilation_ids:
        compilation = repository.get_factor_compilation(compilation_id)
        if compilation is None or compilation.provider != provider.provider_name:
            continue
        await asyncio.to_thread(
            run_factor_compilation,
            repository,
            compilation_id,
            provider,
        )


async def _resume_due_passive_replica_compilations() -> None:
    compilation_ids = repository.list_due_passive_replica_compilation_ids()
    if not compilation_ids:
        return
    configured_provider = _passive_replica_provider()
    for compilation_id in compilation_ids:
        compilation = repository.get_passive_replica_compilation(compilation_id)
        if compilation is None:
            continue
        portfolio = repository.get_portfolio(compilation.portfolio_id)
        if portfolio is None:
            continue
        provider = BundledDemoPriceProvider() if portfolio.is_demo else configured_provider
        if provider is None:
            continue
        await asyncio.to_thread(
            run_passive_replica_compilation,
            repository,
            compilation_id,
            provider,
            (
                BundledDemoFactorSource()
                if portfolio.is_demo
                else _dependency_override(
                    "passive_replica_factor_source",
                    passive_replica_factor_source,
                )
            ),
            (
                _passive_replica_daily_returns(compilation.portfolio_id)
                if portfolio.is_demo
                else None
            ),
        )


async def _ensure_demo_passive_replicas() -> None:
    background_tasks = BackgroundTasks()
    for portfolio in repository.list_portfolios():
        if not portfolio.is_demo:
            continue
        series = _passive_replica_daily_returns(portfolio.id)
        if series is None or not series.available or series.return_observations < 252:
            continue
        fingerprint = passive_replica_input_fingerprint(
            series,
            PASSIVE_REPLICA_CATALOG_VERSION,
        )
        latest = repository.get_latest_passive_replica_compilation(portfolio.id)
        if latest is not None and latest.input_fingerprint == fingerprint:
            if latest.status in {"queued", "running", "paused"}:
                continue
            if latest.status == "ready" and latest.current_result:
                continue
        create_passive_replica_compilation(portfolio.id, background_tasks)
    await background_tasks()


def _create_security_history_preparation(
    portfolio_id: str,
    background_tasks: BackgroundTasks,
) -> SecurityHistoryJob | None:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None or portfolio.is_demo:
        return None
    holdings = repository.get_holdings(portfolio_id)
    try:
        config = SecurityHistoryConfig.from_env()
        config_issue: str | None = None
    except ValueError as error:
        config = SecurityHistoryConfig()
        config_issue = str(error)
    fingerprint = security_history_input_fingerprint(portfolio, holdings, config)
    latest = repository.get_latest_security_history_job(portfolio_id)
    quota = _tiingo_request_gate()
    provider = _security_history_provider(quota)
    if latest is not None and latest.input_fingerprint == fingerprint:
        retrying_configuration = (
            latest.status == "blocked"
            and latest.issue_code in {"provider_not_configured", "provider_auth_failed"}
            and provider is not None
        )
        if not retrying_configuration:
            return latest
    progress = initial_security_history_progress(holdings)
    job, created = repository.create_or_get_security_history_job(
        portfolio_id,
        provider=provider.provider_name if provider is not None else config.provider,
        input_fingerprint=fingerprint,
        requested_start=subtract_calendar_years(portfolio.snapshot_date, config.lookback_years),
        requested_end=portfolio.snapshot_date,
        progress=progress,
    )
    if not created:
        return job
    if config_issue is not None:
        return repository.block_queued_security_history_job(
            job.id,
            issue_code="security_history_config_invalid",
            issue_detail=config_issue,
        )
    if not eligible_security_holdings(holdings):
        worker_token = repository.claim_security_history_job(job.id)
        if worker_token is None:
            return repository.get_security_history_job(job.id)
        return repository.finish_security_history_job(
            job.id,
            progress,
            status="ready",
            worker_token=worker_token,
            issue_code="no_eligible_securities",
            issue_detail="No supported positive-value non-cash securities require history.",
        )
    if provider is None:
        return repository.block_queued_security_history_job(
            job.id,
            issue_code="provider_not_configured",
            issue_detail="Configure market data to prepare historical risk inputs.",
        )
    background_tasks.add_task(
        run_security_history_job,
        repository,
        job.id,
        provider,
        config=config,
        quota=quota,
    )
    return job


async def _resume_runnable_security_history_jobs() -> None:
    job_ids = repository.list_runnable_security_history_job_ids()
    if not job_ids:
        return
    quota = _tiingo_request_gate()
    provider = _security_history_provider(quota)
    if provider is None:
        return
    try:
        config = SecurityHistoryConfig.from_env()
    except ValueError:
        # Creation persists the sanitized configuration blocker. Keep the shared resume loop
        # alive so unrelated factor and passive work can continue polling.
        return
    for job_id in job_ids:
        job = repository.get_security_history_job(job_id)
        if job is None or job.provider != provider.provider_name:
            continue
        await asyncio.to_thread(
            run_security_history_job,
            repository,
            job_id,
            provider,
            config=config,
            quota=quota,
        )


async def _restart_newly_configured_preparations() -> None:
    """Retry current-revision configuration blockers after a backend restart."""

    try:
        factor_configured = _factor_provider() is not None
    except FactorProviderError:
        factor_configured = False
    market_configured = _passive_replica_provider() is not None
    if not factor_configured and not market_configured:
        return
    background_tasks = BackgroundTasks()
    for portfolio in repository.list_portfolios():
        if portfolio.is_demo:
            continue
        latest_factor = repository.get_latest_factor_compilation(portfolio.id)
        if (
            factor_configured
            and latest_factor is not None
            and latest_factor.status == "blocked"
            and any(issue.code == "provider_not_configured" for issue in latest_factor.issues)
        ):
            create_factor_compilation(portfolio.id, background_tasks)
        latest_replica = repository.get_latest_passive_replica_compilation(portfolio.id)
        if (
            market_configured
            and latest_replica is not None
            and latest_replica.status == "blocked"
            and latest_replica.issue is not None
            and latest_replica.issue.code == "provider_not_configured"
        ):
            create_passive_replica_compilation(portfolio.id, background_tasks)
        _create_security_history_preparation(portfolio.id, background_tasks)
    await background_tasks()


async def _compilation_resume_loop() -> None:
    while True:
        return_view_handoff_store.cleanup_expired()
        await _resume_due_factor_compilations()
        await _resume_due_passive_replica_compilations()
        await _resume_runnable_security_history_jobs()
        await asyncio.sleep(5)


@dataclass(frozen=True)
class _PreparedReviewedEvidence:
    holdings: list[Holding]
    issues: list[ValidationIssue]
    daily_returns: DailyReturnSeries
    snapshot_date: date
    resolution_fingerprints: dict[str, str]
    reused_cash_flow_decisions: int
    new_cash_flow_decisions: int


def _ensure_seeded_demo_portfolios(*, create_missing: bool) -> None:
    portfolios = repository.list_portfolios()
    by_name = {portfolio.name: portfolio for portfolio in portfolios if portfolio.is_demo}
    for scenario in HISTORICAL_DEMO_SCENARIOS:
        record = by_name.get(scenario.portfolio_name)
        if record is None and create_missing:
            evidence = load_historical_demo(repository, scenario)
            record = repository.create_portfolio(
                scenario.portfolio_name,
                "Historical demo",
                HISTORICAL_DEMO_END,
                (
                    evidence.holdings
                    if evidence is not None
                    else historical_demo_seed_holdings(scenario)
                ),
                [],
                demo_issues(),
                is_demo=True,
            )
            by_name[record.name] = record
        if record is not None and repository.get_factor_model(record.id) is None:
            repository.replace_factor_model(
                record.id,
                demo_factor_model(asset.symbol for asset in scenario.assets),
            )

    for portfolio in repository.list_portfolios():
        if portfolio.is_demo and repository.get_factor_model(portfolio.id) is None:
            repository.replace_factor_model(portfolio.id, demo_factor_model())


@asynccontextmanager
async def lifespan(_: FastAPI):
    dependencies = _application_dependencies.get()
    return_view_handoff_store.cleanup_expired()
    repository.ensure_schema()
    repository.recover_stale_factor_compilations()
    repository.recover_stale_passive_replica_compilations()
    repository.recover_stale_security_history_jobs()
    repository.rename_seeded_demo(LEGACY_DEMO_PORTFOLIO_NAME, DEMO_PORTFOLIO_NAME)
    _ensure_seeded_demo_portfolios(
        create_missing=dependencies is None or dependencies.seed_demo,
    )
    if any(portfolio.is_demo for portfolio in repository.list_portfolios()):
        await asyncio.to_thread(_sync_historical_demo, False)
    if dependencies is None or dependencies.run_startup_sync:
        await _resume_due_factor_compilations()
        await _resume_runnable_security_history_jobs()
        await _restart_newly_configured_preparations()
        await asyncio.to_thread(_sync_benchmark, False)
        await _resume_due_passive_replica_compilations()
    await _ensure_demo_passive_replicas()
    if dependencies is None or dependencies.run_startup_sync:
        await asyncio.to_thread(_warm_demo_dashboards)
    resume_task = (
        asyncio.create_task(_compilation_resume_loop())
        if dependencies is None or dependencies.run_background_jobs
        else None
    )
    try:
        yield
    finally:
        if resume_task is not None:
            resume_task.cancel()
            with suppress(asyncio.CancelledError):
                await resume_task


app = FastAPI(
    title="Portfolio Analyst API",
    version="0.1.0",
    description="Typed ingestion and deterministic portfolio analytics",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(TRUSTED_BROWSER_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)
# Dashboard payloads are a few megabytes of JSON; compress anything beyond a kilobyte.
app.add_middleware(GZipMiddleware, minimum_size=1024)


def _normalized_host(host_header: str) -> str | None:
    value = host_header.strip().lower()
    if value == "::1":
        return value

    ipv6_match = re.fullmatch(r"\[::1\](?::(\d{1,5}))?", value)
    if ipv6_match:
        port = ipv6_match.group(1)
        return "::1" if port is None or int(port) <= 65535 else None

    host_match = re.fullmatch(r"(localhost|127\.0\.0\.1|testserver)(?::(\d{1,5}))?", value)
    if not host_match:
        return None
    port = host_match.group(2)
    return host_match.group(1) if port is None or int(port) <= 65535 else None


@app.middleware("http")
async def enforce_local_request_boundary(request: Request, call_next):
    if _normalized_host(request.headers.get("host", "")) not in TRUSTED_HOSTS:
        return JSONResponse(status_code=400, content={"detail": "untrusted_host"})
    origin = request.headers.get("origin")
    if (
        request.method in {"POST", "PUT", "PATCH", "DELETE"}
        and origin is not None
        and origin not in TRUSTED_BROWSER_ORIGINS
    ):
        return JSONResponse(status_code=403, content={"detail": "untrusted_origin"})
    return await call_next(request)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "storage": "sqlite", "analysis": "deterministic"}


@app.get("/api/provider-readiness", response_model=ProviderReadiness)
def provider_readiness() -> ProviderReadiness:
    market_data_configured = _passive_replica_provider() is not None
    try:
        factor_source_configured = _factor_provider() is not None
    except FactorProviderError:
        factor_source_configured = False
    unavailable: list[str] = []
    if not market_data_configured:
        unavailable.extend(["Broad benchmark", "Passive comparison", "Historical risk"])
    if not factor_source_configured:
        unavailable.append("Style exposures")
    detail = (
        "Provider-backed analysis is configured."
        if not unavailable
        else (
            "Account import remains available, but provider-backed analysis needs backend "
            "configuration."
        )
    )
    return ProviderReadiness(
        market_data_configured=market_data_configured,
        factor_source_configured=factor_source_configured,
        detail=detail,
        unavailable_capabilities=unavailable,
    )


@app.get("/api/portfolios", response_model=list[PortfolioRecord])
def list_portfolios() -> list[PortfolioRecord]:
    portfolios = repository.list_portfolios()
    projected = [
        portfolio.model_copy(
            update={
                "source_label": (
                    "Hypothetical historical demo"
                    if _historical_demo(portfolio) is not None
                    else "Illustrative demo · bundled data unavailable"
                )
            }
        )
        if historical_demo_scenario_for_portfolio(portfolio) is not None
        else portfolio
        for portfolio in portfolios
    ]
    scenario_rank = {
        scenario.key: index for index, scenario in enumerate(HISTORICAL_DEMO_SCENARIOS)
    }
    return sorted(
        projected,
        key=lambda portfolio: (
            int(portfolio.is_demo),
            (
                scenario_rank.get(scenario.key, len(scenario_rank))
                if (scenario := historical_demo_scenario_for_portfolio(portfolio)) is not None
                else 0
            ),
        ),
    )


def _sync_benchmark(force: bool) -> BenchmarkSyncResult:
    try:
        config = BenchmarkConfig.from_env()
    except ValueError as exc:
        return BenchmarkSyncResult(
            status="failed",
            symbol="",
            provider="tiingo",
            detail=str(exc),
            issue_code="benchmark_config_invalid",
        )
    return sync_benchmark_cache(
        repository,
        config,
        provider=(
            _dependency_override("benchmark_provider", benchmark_provider)
            or tiingo_provider_from_env(_tiingo_request_gate())
        ),
        force=force,
    )


def _sync_historical_demo(force: bool) -> HistoricalDemoSyncResult:
    return sync_historical_demo_cache(repository, force=force)


def _warm_demo_dashboards() -> None:
    """Build each demo dashboard once at startup so the first visit reads from memory."""

    for portfolio in repository.list_portfolios():
        if not portfolio.is_demo:
            continue
        try:
            _dashboard(portfolio.id)
        except Exception:  # noqa: BLE001 - warming must never block startup
            logger.warning("Could not pre-build the dashboard for %s", portfolio.id)


def _load_benchmark(daily_returns: DailyReturnSeries) -> BenchmarkSeries:
    try:
        config = BenchmarkConfig.from_env()
    except ValueError as exc:
        return BenchmarkSeries(
            available=False,
            symbol="",
            name="Configured benchmark",
            provider="tiingo",
            methodology="Unavailable",
            detail=str(exc),
        )
    return load_cached_benchmark(repository, config, daily_returns)


def _sync_security_history(
    portfolio_id: str,
    force: bool,
    retry_failures: bool = False,
) -> SecurityHistorySyncResult:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        return SecurityHistorySyncResult(
            status="failed",
            provider="tiingo",
            detail="Portfolio not found.",
            issue_code="portfolio_not_found",
        )
    if portfolio.is_demo:
        historical_demo = _historical_demo(portfolio)
        if historical_demo is not None:
            return SecurityHistorySyncResult(
                status="cached",
                provider=HISTORICAL_DEMO_PROVIDER,
                requested_assets=len(historical_demo.security_prices),
                cached_assets=len(historical_demo.security_prices),
                detail=(
                    "The hypothetical simulation uses the complete bundled observed-return "
                    "snapshot; no external provider request is required."
                    if historical_demo.window.is_default
                    else (
                        "The hypothetical simulation uses fund history already cached for "
                        "the selected analysis window; no new provider request is required."
                    )
                ),
            )
        result = _sync_historical_demo(force)
        return SecurityHistorySyncResult(**result.model_dump())
    try:
        config = SecurityHistoryConfig.from_env()
    except ValueError as exc:
        return SecurityHistorySyncResult(
            status="failed",
            provider="tiingo",
            detail=str(exc),
            issue_code="security_history_config_invalid",
        )
    return sync_security_history_cache(
        repository,
        config,
        repository.get_holdings(portfolio_id),
        portfolio.snapshot_date,
        provider=(
            _dependency_override("security_history_provider", security_history_provider)
            or security_history_provider_from_env(_tiingo_request_gate())
        ),
        force=force,
        retry_failures=retry_failures,
    )


def _dashboard(
    portfolio_id: str,
    *,
    include_full_risk_matrix: bool = False,
    dashboard_inputs: PortfolioDashboardInputs | None = None,
) -> DashboardData:
    return _dashboard_keyed(
        portfolio_id,
        include_full_risk_matrix=include_full_risk_matrix,
        dashboard_inputs=dashboard_inputs,
    )[0]


def _dashboard_keyed(
    portfolio_id: str,
    *,
    include_full_risk_matrix: bool = False,
    dashboard_inputs: PortfolioDashboardInputs | None = None,
) -> tuple[DashboardData, str]:
    """The dashboard plus the fingerprint of every input its analysis was built from.

    The analytical build is memoized under that fingerprint, so repeated reads of
    unchanged inputs skip the two-second rebuild. Preparation status and job progress
    are layered on afresh each call because they change without the analysis changing.
    """

    inputs = dashboard_inputs or repository.get_dashboard_inputs(portfolio_id)
    if inputs is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    historical_demo, demo_digest = (
        _historical_demo_keyed(inputs.portfolio) if inputs.portfolio.is_demo else (None, "")
    )
    portfolio = inputs.portfolio
    if inputs.portfolio.is_demo:
        portfolio = inputs.portfolio.model_copy(
            update={
                "source_label": (
                    "Hypothetical historical demo"
                    if historical_demo is not None
                    else "Illustrative demo · bundled data unavailable"
                )
            }
        )
    holdings = historical_demo.holdings if historical_demo is not None else inputs.holdings
    history = [] if inputs.portfolio.is_demo else inputs.history
    daily_returns = (
        historical_demo.daily_returns
        if historical_demo is not None
        else (None if inputs.portfolio.is_demo else inputs.daily_returns)
    )
    if historical_demo is not None:
        issues = [
            ValidationIssue(
                code="illustrative_data",
                severity="low",
                message=(
                    "This is a quarterly-rebalanced hypothetical simulation built from "
                    f"{historical_demo.scenario.source_description}. It is not an observed "
                    "investor account, a forecast, or a recommendation. "
                    f"{historical_demo.scenario.source_label}."
                    + (
                        ""
                        if historical_demo.window.is_default
                        else (
                            " The analysis window was set to "
                            f"{historical_demo.window.start_date.isoformat()} through "
                            f"{historical_demo.window.end_date.isoformat()}; "
                            f"{HISTORICAL_DEMO_WINDOW_SOURCE_LABEL}."
                        )
                    )
                ),
            )
        ]
        issues.extend(
            ValidationIssue(
                code="provider_record_corrected",
                severity="medium",
                message=(
                    "One provider distribution record was overridden with the issuer's "
                    f"published figure. {correction.disclosure()} Source: {correction.source_url}"
                ),
            )
            for correction in historical_demo.scenario.record_corrections
        )
    elif inputs.portfolio.is_demo:
        issues = [
            ValidationIssue(
                code="historical_demo_prices_unavailable",
                severity="high",
                message=(
                    "The bundled observed-return snapshot failed to load for this illustrative "
                    "portfolio. Restart the local application to restore the demo."
                ),
            )
        ]
    else:
        issues = inputs.issues
    benchmark = (
        historical_demo.benchmark
        if historical_demo is not None
        else (
            unavailable_historical_demo_benchmark()
            if inputs.portfolio.is_demo
            else (_load_benchmark(daily_returns) if daily_returns else None)
        )
    )
    security_prices, security_digest = (
        (historical_demo.security_prices, demo_digest)
        if historical_demo is not None
        else _security_prices_keyed(portfolio, holdings)
    )
    benchmark_stress_input = (
        _BenchmarkStressInput(
            symbol=historical_demo.benchmark_stress_prices.symbol,
            name="S&P 500 ETF proxy",
            provider=historical_demo.benchmark_stress_prices.provider,
            prices=historical_demo.benchmark_stress_prices,
        )
        if historical_demo is not None
        else _load_benchmark_stress_input(portfolio)
    )
    candidate_prices, missing_candidates, candidate_digest = _candidate_prices_keyed(
        portfolio,
        inputs.frontier_candidates,
    )
    # Large loaded inputs enter the key by the digest computed when they were loaded.
    analysis_key = input_fingerprint(
        portfolio,
        holdings if historical_demo is None else demo_digest,
        history,
        issues,
        daily_returns if historical_demo is None else demo_digest,
        benchmark if historical_demo is None else demo_digest,
        candidate_digest,
        missing_candidates,
        security_digest,
        benchmark_stress_input if historical_demo is None else demo_digest,
        include_full_risk_matrix,
        inputs.factor_model,
        inputs.passive_replica,
    )
    result = analysis_caches.dashboard.get_or_build(
        analysis_key,
        lambda: build_dashboard(
            portfolio,
            holdings,
            history,
            issues,
            daily_returns,
            benchmark,
            candidate_prices=candidate_prices,
            security_prices=security_prices,
            benchmark_stress_prices=benchmark_stress_input.prices,
            benchmark_stress_symbol=benchmark_stress_input.symbol,
            benchmark_stress_name=benchmark_stress_input.name,
            benchmark_stress_provider=benchmark_stress_input.provider,
            include_full_risk_matrix=include_full_risk_matrix,
            factor_model=inputs.factor_model,
            passive_replica=inputs.passive_replica,
        ),
    )
    market_data_configured = _passive_replica_provider() is not None
    try:
        factor_source_configured = _factor_provider() is not None
    except FactorProviderError:
        factor_source_configured = False
    capacity = _tiingo_request_gate().capacity_snapshot() if market_data_configured else None
    security_history_job = inputs.security_history_job
    if security_history_job is not None and security_history_job.status in {
        "queued",
        "running",
        "paused",
    }:
        try:
            projected_progress = project_security_history_cache_progress(
                repository,
                security_history_job,
                holdings,
                config=SecurityHistoryConfig.from_env(),
            )
            security_history_job = security_history_job.model_copy(
                update={"progress": projected_progress}
            )
        except ValueError:
            pass
    preparation = build_analysis_preparation(
        portfolio,
        holdings,
        result.benchmark,
        result.risk,
        inputs.factor_compilation,
        inputs.passive_replica_compilation,
        security_history_job,
        market_data_configured=market_data_configured,
        factor_source_configured=factor_source_configured,
        capacity=capacity,
    )
    frontier = result.efficient_frontier
    if missing_candidates:
        frontier = frontier.model_copy(
            update={"candidate_exclusions": [*frontier.candidate_exclusions, *missing_candidates]}
        )
    return (
        result.model_copy(
            update={
                "efficient_frontier": frontier,
                "history_window": _history_window(portfolio, historical_demo),
                "factor_compilation": inputs.factor_compilation,
                "passive_replica_compilation": inputs.passive_replica_compilation,
                "passive_replica_catalog": list(PASSIVE_REPLICA_CATALOG),
                "analysis_preparation": preparation,
            }
        ),
        analysis_key,
    )


def _history_window(
    portfolio: PortfolioRecord,
    historical_demo: HistoricalDemoEvidence | None,
) -> HistoryWindow | None:
    if not portfolio.is_demo or historical_demo_scenario_for_portfolio(portfolio) is None:
        return None
    adjustable = _security_history_provider() is not None
    if historical_demo is None:
        return HistoryWindow(
            adjustable=adjustable,
            is_default=True,
            start_date=None,
            end_date=None,
            default_start_date=HISTORICAL_DEMO_START,
            default_end_date=HISTORICAL_DEMO_END,
            detail="The hypothetical history is not loaded for this portfolio.",
        )
    window = historical_demo.window
    observations = len(historical_demo.benchmark_stress_prices.points)
    if window.is_default:
        detail = f"Fixed bundled span of {observations} trading days. " + (
            "Pick another span to fetch and cache fund history for it."
            if adjustable
            else "Configure a market-data key to analyze other spans."
        )
    else:
        snapped = (
            window.requested_start_date != window.start_date
            or window.requested_end_date != window.end_date
        )
        detail = f"{observations} shared trading days from locally cached fund history."
        if snapped:
            detail += " The span was trimmed to the first and last dates every fund and SPY share."
        if historical_demo.dropped_observations:
            detail += (
                f" {historical_demo.dropped_observations} price records that not every "
                "series shared were left out."
            )
    return HistoryWindow(
        adjustable=adjustable,
        is_default=window.is_default,
        start_date=window.start_date,
        end_date=window.end_date,
        default_start_date=HISTORICAL_DEMO_START,
        default_end_date=HISTORICAL_DEMO_END,
        requested_start_date=window.requested_start_date,
        requested_end_date=window.requested_end_date,
        observations=observations,
        detail=detail,
    )


def _candidate_price_window(portfolio: PortfolioRecord) -> tuple[date, date]:
    if portfolio.is_demo:
        window = historical_demo_window_for_portfolio(repository, portfolio)
        return window.start_date, window.end_date
    try:
        lookback_years = SecurityHistoryConfig.from_env().lookback_years
    except ValueError:
        lookback_years = SecurityHistoryConfig().lookback_years
    return subtract_calendar_years(portfolio.snapshot_date, lookback_years), portfolio.snapshot_date


def _historical_demo_keyed(
    portfolio: PortfolioRecord,
) -> tuple[HistoricalDemoEvidence | None, str]:
    """The demo's loaded evidence and a digest of it, remembered until prices change."""

    scenario = historical_demo_scenario_for_portfolio(portfolio)
    if scenario is None:
        return None, "no-demo"
    window = historical_demo_window_for_portfolio(repository, portfolio)
    key = input_fingerprint("demo", scenario, window, repository.price_cache_stamp())

    def load() -> tuple[object, str]:
        evidence = load_historical_demo(repository, scenario, window)
        return evidence, input_fingerprint(evidence)

    evidence, digest = analysis_caches.inputs.get_or_build(key, load)
    return cast(HistoricalDemoEvidence | None, evidence), digest


def _historical_demo(portfolio: PortfolioRecord) -> HistoricalDemoEvidence | None:
    return _historical_demo_keyed(portfolio)[0]


def _candidate_prices_keyed(
    portfolio: PortfolioRecord,
    symbols: list[str],
) -> tuple[list[SecurityPriceSeries], list[RiskAssetExclusion], str]:
    if not symbols:
        return [], [], "no-candidates"
    start_date, end_date = _candidate_price_window(portfolio)
    provider_name = SecurityHistoryConfig().provider
    key = input_fingerprint(
        "candidates", symbols, provider_name, start_date, end_date, repository.price_cache_stamp()
    )

    def load() -> tuple[object, str]:
        loaded = _read_candidate_prices(symbols, provider_name, start_date, end_date)
        return loaded, input_fingerprint(loaded)

    loaded, digest = analysis_caches.inputs.get_or_build(key, load)
    series, missing = cast(tuple[list[SecurityPriceSeries], list[RiskAssetExclusion]], loaded)
    return series, missing, digest


def _load_candidate_prices(
    portfolio: PortfolioRecord,
    symbols: list[str],
) -> tuple[list[SecurityPriceSeries], list[RiskAssetExclusion]]:
    """Read cached candidate price history; dashboard reads never contact a provider."""

    series, missing, _ = _candidate_prices_keyed(portfolio, symbols)
    return series, missing


def _read_candidate_prices(
    symbols: list[str],
    provider_name: str,
    start_date: date,
    end_date: date,
) -> tuple[list[SecurityPriceSeries], list[RiskAssetExclusion]]:
    series = repository.get_security_price_series(symbols, provider_name, start_date, end_date)
    cached = {item.symbol for item in series}
    missing: list[RiskAssetExclusion] = []
    for symbol in symbols:
        if symbol in cached:
            continue
        metadata = repository.get_security_price_sync_metadata(symbol, provider_name)
        if metadata is None:
            reason = "Price history has not been fetched for this candidate yet."
        elif metadata["status"] == "failed":
            reason = "The market-data source could not supply price history for this symbol" + (
                f" ({metadata['issue_code']})." if metadata["issue_code"] else "."
            )
        else:
            reason = "No cached price history covers the frontier window for this candidate."
        missing.append(RiskAssetExclusion(symbol=symbol, reason=reason))
    return series, missing


def _security_prices_keyed(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
) -> tuple[list[SecurityPriceSeries], str]:
    if portfolio.is_demo:
        historical_demo, digest = _historical_demo_keyed(portfolio)
        return (historical_demo.security_prices if historical_demo is not None else []), digest
    try:
        security_config = SecurityHistoryConfig.from_env()
    except ValueError:
        return [], "no-security-config"
    key = input_fingerprint(
        "held",
        [holding.symbol for holding in holdings],
        security_config,
        portfolio.snapshot_date,
        repository.price_cache_stamp(),
    )

    def load() -> tuple[object, str]:
        loaded = load_cached_security_history(
            repository, security_config, holdings, portfolio.snapshot_date
        )
        return loaded, input_fingerprint(loaded)

    loaded, digest = analysis_caches.inputs.get_or_build(key, load)
    return cast(list[SecurityPriceSeries], loaded), digest


def _load_security_prices(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
) -> list[SecurityPriceSeries]:
    return _security_prices_keyed(portfolio, holdings)[0]


@dataclass(frozen=True)
class _BenchmarkStressInput:
    symbol: str
    name: str
    provider: str
    prices: SecurityPriceSeries | None


def _load_benchmark_stress_input(portfolio: PortfolioRecord) -> _BenchmarkStressInput:
    if portfolio.is_demo:
        historical_demo = _historical_demo(portfolio)
        if historical_demo is not None:
            return _BenchmarkStressInput(
                symbol=historical_demo.benchmark_stress_prices.symbol,
                name=HISTORICAL_DEMO_BENCHMARK_NAME,
                provider=historical_demo.benchmark_stress_prices.provider,
                prices=historical_demo.benchmark_stress_prices,
            )
        return _BenchmarkStressInput(
            symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
            name=HISTORICAL_DEMO_BENCHMARK_NAME,
            provider=HISTORICAL_DEMO_PROVIDER,
            prices=None,
        )
    try:
        config = BenchmarkConfig.from_env()
    except ValueError:
        return _BenchmarkStressInput(
            symbol="",
            name="Configured benchmark ETF proxy",
            provider="tiingo",
            prices=None,
        )
    points = repository.get_market_prices(
        config.symbol,
        config.provider,
        subtract_calendar_years(portfolio.snapshot_date, 5),
        portfolio.snapshot_date,
    )
    return _BenchmarkStressInput(
        symbol=config.symbol,
        name=config.name,
        provider=config.provider,
        prices=(
            SecurityPriceSeries(
                symbol=config.symbol,
                provider_symbol=config.symbol,
                provider=config.provider,
                points=points,
            )
            if points
            else None
        ),
    )


@app.get("/api/portfolios/{portfolio_id}/dashboard", response_model=DashboardData)
def dashboard(portfolio_id: str) -> DashboardData:
    return _dashboard(portfolio_id)


@app.post(
    "/api/portfolios/{portfolio_id}/passive-leverage",
    response_model=PassiveLeverageAnalysis,
)
def passive_leverage(
    portfolio_id: str,
    request: PassiveLeverageRequest,
) -> PassiveLeverageAnalysis:
    projection = _dashboard(portfolio_id)
    try:
        return build_passive_leverage_analysis(
            projection.passive_replica,
            request,
            benchmark_symbol=projection.benchmark.symbol,
            benchmark_name=projection.benchmark.name,
        )
    except PassiveLeverageError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/portfolios/{portfolio_id}/risk-matrix", response_model=RiskMatrix)
def full_risk_matrix(portfolio_id: str) -> RiskMatrix:
    matrix = _dashboard(portfolio_id, include_full_risk_matrix=True).risk.matrix
    if matrix is None:
        raise HTTPException(status_code=409, detail="Risk matrix is unavailable for this portfolio")
    return matrix


@app.post(
    "/api/portfolios/{portfolio_id}/benchmark-stress",
    response_model=BenchmarkStressAnalysis,
)
def benchmark_stress(
    portfolio_id: str,
    request: BenchmarkStressRequest,
) -> BenchmarkStressAnalysis:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    historical_demo = _historical_demo(portfolio) if portfolio.is_demo else None
    holdings = (
        historical_demo.holdings
        if historical_demo is not None
        else repository.get_holdings(portfolio_id)
    )
    benchmark_input = _load_benchmark_stress_input(portfolio)
    return build_benchmark_stress_analysis(
        holdings,
        _load_security_prices(portfolio, holdings),
        benchmark_input.prices,
        portfolio.snapshot_date,
        benchmark_symbol=benchmark_input.symbol,
        benchmark_name=benchmark_input.name,
        benchmark_provider=benchmark_input.provider,
        shock=request.shock,
    )


@app.post("/api/benchmarks/refresh", response_model=BenchmarkSyncResult)
async def refresh_benchmark() -> BenchmarkSyncResult:
    return await asyncio.to_thread(_sync_benchmark, True)


@app.post(
    "/api/portfolios/{portfolio_id}/security-history/refresh",
    response_model=SecurityHistorySyncResult,
)
async def refresh_security_history(portfolio_id: str) -> SecurityHistorySyncResult:
    return await asyncio.to_thread(_sync_security_history, portfolio_id, False, True)


@app.get(
    "/api/passive-replica-catalog",
    response_model=list[PassiveReplicaCatalogItem],
)
def passive_replica_catalog() -> list[PassiveReplicaCatalogItem]:
    return list(PASSIVE_REPLICA_CATALOG)


@app.post(
    "/api/portfolios/{portfolio_id}/passive-replica-compilations",
    response_model=PassiveReplicaCompilation,
    status_code=202,
)
def create_passive_replica_compilation(
    portfolio_id: str,
    background_tasks: BackgroundTasks,
) -> PassiveReplicaCompilation:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    series = _passive_replica_daily_returns(portfolio_id) or DailyReturnSeries(
        available=False,
        evidence_status="unavailable",
        methodology="Unavailable",
        detail="No complete daily return history is attached.",
    )
    provider = (
        BundledDemoPriceProvider()
        if portfolio.is_demo
        and historical_demo_window_for_portfolio(repository, portfolio).is_default
        else _passive_replica_provider()
    )
    factor_source = (
        BundledDemoFactorSource()
        if portfolio.is_demo
        else _dependency_override(
            "passive_replica_factor_source",
            passive_replica_factor_source,
        )
    )
    compilation, created = repository.create_or_get_passive_replica_compilation(
        portfolio_id,
        provider=(provider.provider_name if provider else "not_configured"),
        catalog_version=PASSIVE_REPLICA_CATALOG_VERSION,
        input_fingerprint=passive_replica_input_fingerprint(
            series,
            PASSIVE_REPLICA_CATALOG_VERSION,
        ),
        progress=PassiveReplicaCompilationProgress(total_symbols=len(PASSIVE_REPLICA_CATALOG)),
    )
    if not created:
        return compilation
    if not series.available:
        block_passive_replica_compilation(
            repository,
            compilation.id,
            PassiveReplicaCompilationIssue(
                code="daily_returns_unavailable",
                message=(
                    "A complete daily return series from reviewed account evidence or an "
                    "explicitly labeled historical simulation is required."
                ),
                stage="market_data",
            ),
        )
        return repository.get_passive_replica_compilation(compilation.id) or compilation
    if series.return_observations < 252:
        block_passive_replica_compilation(
            repository,
            compilation.id,
            PassiveReplicaCompilationIssue(
                code="insufficient_history",
                message=(
                    "At least 252 reviewed return intervals are required before a passive "
                    "replica can be prepared."
                ),
                stage="factor_alignment",
            ),
        )
        return repository.get_passive_replica_compilation(compilation.id) or compilation
    if provider is None and not portfolio.is_demo:
        block_passive_replica_compilation(
            repository,
            compilation.id,
            PassiveReplicaCompilationIssue(
                code="provider_not_configured",
                message="Market data must be configured before building a replica.",
                stage="market_data",
            ),
        )
        return repository.get_passive_replica_compilation(compilation.id) or compilation
    background_tasks.add_task(
        run_passive_replica_compilation,
        repository,
        compilation.id,
        provider,
        factor_source,
        series if portfolio.is_demo else None,
    )
    return compilation


@app.get(
    "/api/portfolios/{portfolio_id}/passive-replica-compilations/latest",
    response_model=PassiveReplicaCompilation | None,
)
def latest_passive_replica_compilation(
    portfolio_id: str,
) -> PassiveReplicaCompilation | None:
    if repository.get_portfolio(portfolio_id) is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return repository.get_latest_passive_replica_compilation(portfolio_id)


@app.get(
    "/api/passive-replica-compilations/{compilation_id}",
    response_model=PassiveReplicaCompilation,
)
def passive_replica_compilation(compilation_id: str) -> PassiveReplicaCompilation:
    compilation = repository.get_passive_replica_compilation(compilation_id)
    if compilation is None:
        raise HTTPException(status_code=404, detail="Passive-replica compilation not found")
    return compilation


@app.post(
    "/api/portfolios/{portfolio_id}/factor-compilations",
    response_model=FactorCompilation,
    status_code=202,
)
def create_factor_compilation(
    portfolio_id: str,
    background_tasks: BackgroundTasks,
) -> FactorCompilation:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")

    holdings = repository.get_holdings(portfolio_id)
    existing_evidence = repository.get_factor_model(portfolio_id)
    analysis_ready, rebalance_ready = factor_model_readiness(portfolio, holdings, existing_evidence)
    provider: FactorEvidenceProvider | None
    configuration_issues: list[FactorCompilationIssue] = []
    try:
        provider = _factor_provider()
    except FactorProviderError as exc:
        provider = None
        provider_name = "invalid_configuration"
        configuration_issues = [
            FactorCompilationIssue(
                code=exc.code,
                message=exc.message,
                stage="provider_preflight",
                retryable=exc.retryable,
            )
        ]
    else:
        if provider is None:
            provider_name, configuration_issues = unavailable_provider_issues(holdings)
        else:
            provider_name = provider.provider_name

    positive_count = sum(holding.market_value > 0 for holding in holdings)
    compilation, created = repository.create_or_get_factor_compilation(
        portfolio_id,
        provider=provider_name,
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(portfolio, holdings),
        progress=FactorCompilationProgress(total_holdings=positive_count),
        analysis_ready=analysis_ready,
        rebalance_ready=rebalance_ready,
    )
    if not created:
        return compilation
    if provider is None:
        return block_factor_compilation(repository, compilation, configuration_issues)
    background_tasks.add_task(
        run_factor_compilation,
        repository,
        compilation.id,
        provider,
    )
    return compilation


@app.get(
    "/api/portfolios/{portfolio_id}/factor-compilations/latest",
    response_model=FactorCompilation | None,
)
def latest_factor_compilation(portfolio_id: str) -> FactorCompilation | None:
    if repository.get_portfolio(portfolio_id) is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    return repository.get_latest_factor_compilation(portfolio_id)


@app.get(
    "/api/factor-compilations/{compilation_id}",
    response_model=FactorCompilation,
)
def get_factor_compilation(compilation_id: str) -> FactorCompilation:
    compilation = repository.get_factor_compilation(compilation_id)
    if compilation is None:
        raise HTTPException(status_code=404, detail="Factor compilation not found")
    return compilation


def _queue_automatic_preparation(
    portfolio_id: str,
    background_tasks: BackgroundTasks,
) -> None:
    """Create durable child jobs and order provider work after the response is sent."""

    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None or portfolio.is_demo:
        return
    background_tasks.add_task(_sync_benchmark, False)
    create_passive_replica_compilation(portfolio_id, background_tasks)
    create_factor_compilation(portfolio_id, background_tasks)
    _create_security_history_preparation(portfolio_id, background_tasks)


@app.post("/api/portfolios/{portfolio_id}/factor-model", response_model=DashboardData)
async def import_factor_model(
    portfolio_id: str,
    profile_file: Annotated[UploadFile, File()],
    source_label: Annotated[str, Form(min_length=1, max_length=200)],
    as_of_date: Annotated[date, Form()],
    benchmark: Annotated[str, Form(min_length=1, max_length=200)],
    centering: Annotated[str, Form(min_length=1, max_length=300)],
    model_id: Annotated[str, Form(min_length=1, max_length=100)] = "style_factor_proxy_v1",
) -> DashboardData:
    if repository.get_portfolio(portfolio_id) is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    content = await _read_csv(profile_file, "Factor profile")
    try:
        evidence = parse_factor_profiles(
            content,
            model_id=model_id,
            source_label=source_label,
            as_of_date=as_of_date,
            benchmark=benchmark,
            centering=centering,
        )
        portfolio = repository.get_portfolio(portfolio_id)
        if portfolio is None:
            raise HTTPException(status_code=404, detail="Portfolio not found")
        validation = analyze_factor_model(
            portfolio.snapshot_date,
            repository.get_holdings(portfolio_id),
            evidence,
        )
        if not validation.available:
            missing = ", ".join(item.symbol for item in validation.exclusions)
            suffix = f" Missing profiles: {missing}." if missing else ""
            raise HTTPException(status_code=422, detail=validation.detail + suffix)
        repository.replace_factor_model(portfolio_id, evidence)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ActiveFactorCompilationError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "factor_compilation_active", "message": str(exc)},
        ) from exc
    return _dashboard(portfolio_id)


@app.post(
    "/api/portfolios/{portfolio_id}/factor-rebalance",
    response_model=FactorTransitionResult,
)
def factor_rebalance(portfolio_id: str, policy: FactorPolicy) -> FactorTransitionResult:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    historical_demo = _historical_demo(portfolio) if portfolio.is_demo else None
    return optimize_factor_transition(
        portfolio.snapshot_date,
        (
            historical_demo.holdings
            if historical_demo is not None
            else repository.get_holdings(portfolio_id)
        ),
        repository.get_factor_model(portfolio_id),
        policy,
    )


def _what_if_universe(
    dashboard: DashboardData,
    portfolio: PortfolioRecord,
    evidence: HistoricalDemoEvidence,
) -> tuple[dict[str, SecurityPriceSeries], list[RiskAssetExclusion]]:
    """Scenario assets plus admitted candidates that share the demo's exact date axis."""

    universe = {series.symbol: series for series in evidence.security_prices}
    date_axis = [point.price_date for point in evidence.benchmark_stress_prices.points]
    left_out: list[RiskAssetExclusion] = []
    admitted = dashboard.efficient_frontier.candidate_symbols
    if admitted:
        candidate_series, _ = _load_candidate_prices(portfolio, admitted)
        wanted = set(date_axis)
        found = {series.symbol for series in candidate_series}
        for series in candidate_series:
            points = [point for point in series.points if point.price_date in wanted]
            if [point.price_date for point in points] == date_axis:
                universe[series.symbol] = series.model_copy(update={"points": points})
            else:
                left_out.append(
                    RiskAssetExclusion(
                        symbol=series.symbol,
                        reason=(
                            f"Cached history covers {len(points)} of the {len(date_axis)} "
                            "trading days in this window."
                        ),
                    )
                )
        for symbol in admitted:
            if symbol not in found:
                left_out.append(
                    RiskAssetExclusion(
                        symbol=symbol, reason="No cached history for this window yet."
                    )
                )
    return universe, left_out


def _simulate_what_if(
    scenario: HistoricalDemoScenario,
    evidence: HistoricalDemoEvidence,
    universe: dict[str, SecurityPriceSeries],
    request: WhatIfMixRequest,
) -> WhatIfMixResult:
    unknown = [item.symbol for item in request.weights if item.symbol not in universe]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=(
                "These symbols are not part of the simulated universe: "
                + ", ".join(unknown)
                + ". Add them as candidate assets on the Rebalance page first."
            ),
        )
    weights = {item.symbol: item.weight for item in request.weights}
    try:
        path = build_quarterly_rebalanced_hypothetical_portfolio(
            [universe[symbol] for symbol in weights],
            weights,
            initial_value=scenario.initial_value,
        )
        levered = apply_constant_exposure(
            path.daily_returns,
            exposure=request.exposure,
            annual_margin_rate=request.annual_margin_rate,
            initial_value=scenario.initial_value,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    benchmark = align_benchmark_prices(
        levered.daily_returns,
        evidence.benchmark_stress_prices.points,
        symbol=evidence.benchmark.symbol,
        name=evidence.benchmark.name,
        provider=evidence.benchmark.provider,
        max_asof_gap_days=0,
    )
    tear_sheet = calculate_strategy_tear_sheet(levered.daily_returns, benchmark)
    benchmark_outcome = None
    benchmark_wealth = [
        point.benchmark_cumulative_return
        for point in tear_sheet.daily_points
        if point.benchmark_cumulative_return is not None
    ]
    if tear_sheet.comparison_available and len(benchmark_wealth) == len(tear_sheet.daily_points):
        wealth = 1.0 + np.array(benchmark_wealth, dtype=float)
        dates = [point.valuation_date for point in tear_sheet.daily_points]
        ulcer = ulcer_index_of_wealth(wealth)
        cagr = cagr_of_wealth(wealth, dates)
        benchmark_values = {m.key: m.value for m in tear_sheet.benchmark_metrics}
        benchmark_outcome = WhatIfMixOutcome(
            ulcer_index=ulcer,
            return_per_ulcer=return_per_ulcer(cagr, ulcer),
            cagr=cagr,
            max_drawdown=benchmark_values.get("max_drawdown"),
            annualized_volatility=benchmark_values.get("annualized_volatility"),
        )
    return WhatIfMixResult(
        available=tear_sheet.available,
        detail=(
            "Hypothetical quarterly-rebalanced simulation of the chosen starting weights over "
            "the same observed window as the stored demo "
            f"({evidence.window.start_date.isoformat()} through "
            f"{evidence.window.end_date.isoformat()}). "
            + (
                f"Exposure is reset to {request.exposure:.0%} at every close; the "
                f"{levered.borrowed_share:.0%} borrowed is charged "
                f"{request.annual_margin_rate:.2%} a year, an editable assumption, not a live "
                "rate. Margin calls, changing rates, and liquidation are not modeled. "
                if levered.borrowed_share > 0
                else (
                    f"Exposure is reset to {request.exposure:.0%} at every close and the "
                    "uninvested cash earns nothing. "
                    if request.exposure < 1
                    else ""
                )
            )
            + "It is not an account record, a forecast, or a recommendation, and it is not saved."
        ),
        start_date=levered.daily_returns.start_date,
        end_date=levered.daily_returns.end_date,
        observations=levered.daily_returns.return_observations,
        initial_value=scenario.initial_value,
        weights=request.weights,
        exposure=request.exposure,
        annual_margin_rate=request.annual_margin_rate,
        borrowed_share=levered.borrowed_share,
        effective_weights=[
            item.model_copy(update={"weight": item.weight * request.exposure})
            for item in request.weights
        ],
        unfinanced_cumulative_return=levered.unfinanced_cumulative_return,
        financing_drag=levered.financing_drag,
        benchmark_outcome=benchmark_outcome,
        tear_sheet=tear_sheet,
    )


def _loaded_demo(
    portfolio_id: str,
) -> tuple[PortfolioRecord, HistoricalDemoScenario, HistoricalDemoEvidence]:
    portfolio, scenario = _adjustable_demo(portfolio_id)
    evidence = _historical_demo(portfolio)
    if evidence is None:
        raise HTTPException(
            status_code=422,
            detail="The hypothetical history is not loaded, so a what-if mix cannot be simulated.",
        )
    return portfolio, scenario, evidence


@app.post(
    "/api/portfolios/{portfolio_id}/what-if-mix",
    response_model=WhatIfMixResult,
)
def what_if_mix(portfolio_id: str, request: WhatIfMixRequest) -> WhatIfMixResult:
    """Re-simulate a hypothetical demo with the posted starting weights; nothing is stored."""

    dashboard, analysis_key = _dashboard_keyed(portfolio_id)
    cached = analysis_caches.what_if.peek(input_fingerprint(analysis_key, request))
    if cached is not None:
        return cached
    portfolio, scenario, evidence = _loaded_demo(portfolio_id)
    universe, _ = _what_if_universe(dashboard, portfolio, evidence)
    return analysis_caches.what_if.get_or_build(
        input_fingerprint(analysis_key, request),
        lambda: _simulate_what_if(scenario, evidence, universe, request),
    )


def _outcome_from_metrics(metrics: list[TearSheetMetric]) -> WhatIfMixOutcome:
    values = {metric.key: metric.value for metric in metrics}
    ulcer = values.get("ulcer_index")
    cagr = values.get("cagr")
    return WhatIfMixOutcome(
        ulcer_index=ulcer,
        return_per_ulcer=return_per_ulcer(cagr, ulcer) if ulcer is not None else None,
        cagr=cagr,
        max_drawdown=values.get("max_drawdown"),
        annualized_volatility=values.get("annualized_volatility"),
    )


def _frontier_model(
    portfolio: PortfolioRecord,
    evidence: HistoricalDemoEvidence,
    admitted_candidates: list[str],
) -> tuple[list[str], np.ndarray, np.ndarray] | None:
    """The Rebalance frontier's own symbol axis, expected returns, and covariance."""

    holdings = evidence.holdings
    historical = build_historical_risk_model(
        holdings, _load_security_prices(portfolio, holdings), portfolio.snapshot_date
    )
    if historical.model is None or historical.return_observations is None:
        return None
    model = historical.model
    returns = historical.return_observations
    if admitted_candidates:
        candidate_prices, _ = _load_candidate_prices(portfolio, admitted_candidates)
        extension = extend_historical_model_with_candidates(historical, candidate_prices)
        if extension is not None and extension.candidate_symbols:
            model = extension.model
            returns = extension.return_observations
    expected = returns.mean(axis=0) * HISTORICAL_ANNUALIZATION_PERIODS
    return list(model.symbols), expected, model.covariance


def _frontier_point_for_weights(
    dashboard: DashboardData,
    portfolio: PortfolioRecord,
    evidence: HistoricalDemoEvidence,
    universe: dict[str, SecurityPriceSeries],
    weights: dict[str, float],
) -> WhatIfMixFrontierPoint | None:
    frontier = dashboard.efficient_frontier
    model = _frontier_model(portfolio, evidence, frontier.candidate_symbols)
    if model is None or not frontier.available:
        return None
    symbols, expected, covariance = model
    if set(frontier.symbols) != set(symbols) or any(s not in symbols for s in weights):
        return None
    target = np.array([weights.get(symbol, 0.0) for symbol in symbols], dtype=float)
    current_by_symbol = dict(zip(frontier.symbols, frontier.current_weights, strict=True))
    current = np.array([current_by_symbol[symbol] for symbol in symbols], dtype=float)
    volatility = portfolio_volatility(target, covariance)
    nearest = min(
        frontier.points, key=lambda point: abs(point.volatility - volatility), default=None
    )
    frontier_return = None
    frontier_ulcer = None
    if nearest is not None:
        frontier_return = nearest.annual_return
        nearest_weights = {
            symbol: weight
            for symbol, weight in zip(frontier.symbols, nearest.weights, strict=True)
            if weight > 1e-9
        }
        if all(symbol in universe for symbol in nearest_weights):
            matrix = price_matrix([universe[symbol] for symbol in nearest_weights])
            frontier_ulcer = ulcer_index_of_wealth(
                quarterly_rebalanced_wealth(
                    matrix, np.array(list(nearest_weights.values()), dtype=float)
                )
            )
    return WhatIfMixFrontierPoint(
        symbols=symbols,
        weights=target.tolist(),
        modeled_volatility=volatility,
        annual_return=float(target @ expected),
        sharpe_ratio=portfolio_sharpe(target, expected, covariance, frontier.risk_free_rate),
        turnover=0.5 * float(np.abs(target - current).sum()),
        frontier_annual_return_at_volatility=frontier_return,
        frontier_ulcer_index_at_volatility=frontier_ulcer,
    )


@app.post(
    "/api/portfolios/{portfolio_id}/what-if-mix/optimize",
    response_model=WhatIfMixOptimizeResult,
)
def optimize_what_if_mix(
    portfolio_id: str, request: WhatIfMixOptimizeRequest
) -> WhatIfMixOptimizeResult:
    """Search the what-if universe for the lowest-ulcer-index mix; nothing is stored.

    The answer is remembered for the same inputs, objective, and cap so that switching
    objectives back and forth returns at once instead of re-running the search.
    """

    dashboard, analysis_key = _dashboard_keyed(portfolio_id)
    search_key = input_fingerprint(analysis_key, request)
    cached = analysis_caches.optimize.peek(search_key)
    if cached is not None:
        return cached
    portfolio, scenario, evidence = _loaded_demo(portfolio_id)
    return analysis_caches.optimize.get_or_build(
        search_key,
        lambda: _optimize_what_if_mix(dashboard, portfolio, scenario, evidence, request),
    )


def _optimize_what_if_mix(
    dashboard: DashboardData,
    portfolio: PortfolioRecord,
    scenario: HistoricalDemoScenario,
    evidence: HistoricalDemoEvidence,
    request: WhatIfMixOptimizeRequest,
) -> WhatIfMixOptimizeResult:
    universe, left_out = _what_if_universe(dashboard, portfolio, evidence)
    current = {holding.symbol: holding.weight for holding in dashboard.holdings}
    prices = list(universe.values())
    try:
        solution = optimize_ulcer_mix(
            prices,
            objective=request.objective,
            weight_cap=request.weight_cap,
            current_weights=current,
        )
    except UlcerMixError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    weights = [WhatIfMixWeight(symbol=s, weight=w) for s, w in solution.weights.items()]
    mix = _simulate_what_if(
        scenario,
        evidence,
        universe,
        WhatIfMixRequest(weights=weights, exposure=1.0, annual_margin_rate=0.0),
    )
    dates = [point.price_date for point in evidence.benchmark_stress_prices.points]
    stability = None
    midpoint = dates[len(dates) // 2]
    recent = slice_prices(prices, midpoint, dates[-1])
    try:
        half = optimize_ulcer_mix(
            recent,
            objective=request.objective,
            weight_cap=request.weight_cap,
            current_weights=current,
        )
        stability = WhatIfMixStability(
            start_date=midpoint,
            end_date=dates[-1],
            weights=[WhatIfMixWeight(symbol=s, weight=w) for s, w in half.weights.items()],
            ulcer_index=half.ulcer_index,
            largest_weight_shift=max(
                abs(solution.weights.get(s, 0.0) - half.weights.get(s, 0.0))
                for s in solution.symbols
            ),
        )
    except UlcerMixError:
        stability = None
    label = (
        "lowest ulcer index"
        if request.objective == "minimum_ulcer"
        else "best return per unit of ulcer index"
    )
    return WhatIfMixOptimizeResult(
        available=True,
        detail=(
            f"Searched {len(solution.symbols)} assets from {solution.starts} starting mixes "
            f"({solution.evaluations} simulated paths) for the {label} found over "
            f"{evidence.window.start_date.isoformat()} through "
            f"{evidence.window.end_date.isoformat()}, with no asset above "
            f"{request.weight_cap:.0%}. Fitted to this window in hindsight; a different window "
            "gives a different answer. It is not a forecast or a recommendation, and it is not "
            "saved."
        ),
        objective=request.objective,
        weight_cap=request.weight_cap,
        searched_symbols=solution.symbols,
        left_out=left_out,
        starts=solution.starts,
        evaluations=solution.evaluations,
        converged=solution.converged,
        weights=weights,
        found=_outcome_from_metrics(mix.tear_sheet.metrics),
        stored=_outcome_from_metrics(dashboard.tear_sheet.metrics),
        stability=stability,
        frontier=_frontier_point_for_weights(
            dashboard, portfolio, evidence, universe, solution.weights
        ),
        mix=mix,
    )


@app.post(
    "/api/portfolios/{portfolio_id}/black-litterman",
    response_model=BlackLittermanAnalysis,
)
def black_litterman_rebalance(
    portfolio_id: str,
    request: BlackLittermanRequest,
) -> BlackLittermanAnalysis:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    historical_demo = _historical_demo(portfolio) if portfolio.is_demo else None
    holdings = (
        historical_demo.holdings
        if historical_demo is not None
        else repository.get_holdings(portfolio_id)
    )
    candidate_prices: list[SecurityPriceSeries] = []
    if repository.list_frontier_candidates(portfolio_id):
        # Share the dashboard's admitted set so both frontiers use one symbol axis.
        admitted = _dashboard(portfolio_id).efficient_frontier.candidate_symbols
        candidate_prices, _ = _load_candidate_prices(portfolio, admitted)
    try:
        return analyze_black_litterman(
            holdings,
            _load_security_prices(portfolio, holdings),
            portfolio.snapshot_date,
            request,
            candidate_prices=candidate_prices,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _adjustable_demo(portfolio_id: str) -> tuple[PortfolioRecord, HistoricalDemoScenario]:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    scenario = historical_demo_scenario_for_portfolio(portfolio)
    if scenario is None:
        raise HTTPException(
            status_code=422,
            detail="Only hypothetical demo portfolios can change their analysis window.",
        )
    return portfolio, scenario


def _after_history_window_change(
    portfolio: PortfolioRecord,
    background_tasks: BackgroundTasks,
) -> None:
    """Refetch stored frontier candidates over the new window and refresh the replica."""

    candidates = repository.list_frontier_candidates(portfolio.id)
    if candidates:
        _sync_frontier_candidate_history(portfolio, candidates)
    series = _passive_replica_daily_returns(portfolio.id)
    if series is not None and series.available:
        fingerprint = passive_replica_input_fingerprint(series, PASSIVE_REPLICA_CATALOG_VERSION)
        latest = repository.get_latest_passive_replica_compilation(portfolio.id)
        if latest is None or latest.input_fingerprint != fingerprint:
            create_passive_replica_compilation(portfolio.id, background_tasks)


@app.put(
    "/api/portfolios/{portfolio_id}/history-window",
    response_model=DashboardData,
)
def replace_history_window(
    portfolio_id: str,
    request: HistoryWindowRequest,
    background_tasks: BackgroundTasks,
) -> DashboardData:
    """Fetch fund history for a chosen span and re-simulate the hypothetical demo over it."""

    portfolio, scenario = _adjustable_demo(portfolio_id)
    end_date = min(request.end_date, date.today())
    if end_date <= request.start_date:
        raise HTTPException(status_code=422, detail="The end date must come after the start date.")
    provider = _security_history_provider(_tiingo_request_gate())
    if provider is None:
        raise HTTPException(
            status_code=422,
            detail="A market-data key is required to analyze a different span.",
        )
    try:
        sync_historical_demo_window(repository, scenario, provider, request.start_date, end_date)
    except MarketDataProviderError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Fund history could not be fetched for that span: {exc}",
        ) from exc
    except ProviderQuotaDeferred as exc:
        raise HTTPException(
            status_code=422,
            detail=(
                "The market-data request budget is temporarily used up; try again after "
                f"{exc.retry_at.isoformat()}."
            ),
        ) from exc
    requested = HistoricalDemoWindow(
        start_date=request.start_date,
        end_date=end_date,
        provider=HISTORICAL_DEMO_WINDOW_PROVIDER,
        is_default=False,
        requested_start_date=request.start_date,
        requested_end_date=end_date,
    )
    evidence = load_historical_demo(repository, scenario, requested)
    if evidence is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "That span has fewer than "
                f"{HISTORICAL_DEMO_WINDOW_MIN_OBSERVATIONS} trading days shared by every fund "
                "and SPY. The previous window is unchanged."
            ),
        )
    repository.set_demo_history_window(
        portfolio_id,
        stored_demo_history_window(evidence.window),
        snapshot_date=evidence.window.end_date,
    )
    refreshed = repository.get_portfolio(portfolio_id)
    if refreshed is not None:
        _after_history_window_change(refreshed, background_tasks)
    return _dashboard(portfolio_id)


@app.delete(
    "/api/portfolios/{portfolio_id}/history-window",
    response_model=DashboardData,
)
def reset_history_window(
    portfolio_id: str,
    background_tasks: BackgroundTasks,
) -> DashboardData:
    """Return a hypothetical demo to its fixed bundled span."""

    _adjustable_demo(portfolio_id)
    repository.clear_demo_history_window(portfolio_id, snapshot_date=HISTORICAL_DEMO_END)
    refreshed = repository.get_portfolio(portfolio_id)
    if refreshed is not None:
        _after_history_window_change(refreshed, background_tasks)
    return _dashboard(portfolio_id)


def _sync_frontier_candidate_history(portfolio: PortfolioRecord, symbols: list[str]) -> None:
    provider = _security_history_provider(_tiingo_request_gate())
    if provider is None:
        return
    start_date, end_date = _candidate_price_window(portfolio)
    try:
        config = SecurityHistoryConfig.from_env()
    except ValueError:
        config = SecurityHistoryConfig()
    # On a quota deferral the candidates stay stored and are shown as not fetched yet.
    with suppress(ProviderQuotaDeferred):
        sync_symbol_history_cache(
            repository,
            config,
            symbols,
            start_date,
            end_date,
            provider=provider,
            retry_failures=True,
        )


@app.put(
    "/api/portfolios/{portfolio_id}/frontier-candidates",
    response_model=DashboardData,
)
def replace_frontier_candidates(
    portfolio_id: str,
    request: FrontierCandidateRequest,
) -> DashboardData:
    """Store candidate assets for the frontier and fetch their history once."""

    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    historical_demo = _historical_demo(portfolio) if portfolio.is_demo else None
    holdings = (
        historical_demo.holdings
        if historical_demo is not None
        else repository.get_holdings(portfolio_id)
    )
    held = {holding.symbol.upper() for holding in holdings}
    already_held = [symbol for symbol in request.symbols if symbol in held]
    if already_held:
        raise HTTPException(
            status_code=422,
            detail="Candidate assets must not already be holdings: " + ", ".join(already_held),
        )
    try:
        provider_symbols = {symbol: provider_symbol(symbol) for symbol in request.symbols}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    repository.replace_frontier_candidates(portfolio_id, request.symbols)
    if request.symbols:
        _sync_frontier_candidate_history(portfolio, list(provider_symbols))
    return _dashboard(portfolio_id)


def _return_view_universe(portfolio_id: str) -> tuple[DashboardData, dict[str, str]]:
    dashboard_data = _dashboard(portfolio_id)
    frontier = dashboard_data.efficient_frontier
    if not frontier.available:
        raise HTTPException(
            status_code=409,
            detail="Return-view files require an available historical efficient frontier",
        )
    names = {holding.symbol: holding.name for holding in dashboard_data.holdings}
    return dashboard_data, names


async def _read_return_view_csv(upload: UploadFile) -> str:
    if not upload.filename or not upload.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Return views must be a CSV file")
    content = await upload.read(MAX_RETURN_VIEW_CSV_BYTES + 1)
    if len(content) > MAX_RETURN_VIEW_CSV_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Return-view CSV exceeds the 1 MB limit",
        )
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=422,
            detail="Return-view CSV must be UTF-8 text",
        ) from exc


@app.post(
    "/api/portfolios/{portfolio_id}/black-litterman/views/import",
    response_model=ReturnViewImportResult,
)
async def import_black_litterman_views(
    portfolio_id: str,
    file: Annotated[UploadFile, File()],
) -> ReturnViewImportResult:
    dashboard_data, _ = _return_view_universe(portfolio_id)
    content = await _read_return_view_csv(file)
    try:
        return parse_return_view_csv(
            content,
            allowed_symbols=dashboard_data.efficient_frontier.symbols,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/api/portfolios/{portfolio_id}/black-litterman/handoffs",
    response_model=ReturnViewHandoffCreateResult,
)
def create_black_litterman_handoff(
    portfolio_id: str,
    request: ReturnViewHandoffRequest,
) -> ReturnViewHandoffCreateResult:
    dashboard_data, names = _return_view_universe(portfolio_id)
    frontier = dashboard_data.efficient_frontier
    try:
        return return_view_handoff_store.create(
            portfolio_id=portfolio_id,
            browser_origin=request.browser_origin,
            symbols=frontier.symbols,
            names=names,
            current_weights=frontier.current_weights,
            views=request.views,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get(
    "/api/portfolios/{portfolio_id}/black-litterman/handoffs/{handoff_id}",
    response_model=ReturnViewHandoffStatus,
)
def black_litterman_handoff_status(
    portfolio_id: str,
    handoff_id: str,
) -> ReturnViewHandoffStatus:
    try:
        return return_view_handoff_store.status(
            portfolio_id=portfolio_id,
            handoff_id=handoff_id,
        )
    except HandoffExpiredError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except HandoffNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post(
    "/api/portfolios/{portfolio_id}/black-litterman/handoffs/{handoff_id}/complete",
    response_model=ReturnViewHandoffStatus,
)
async def complete_black_litterman_handoff(
    portfolio_id: str,
    handoff_id: str,
    file: Annotated[UploadFile, File()],
    handoff_token: Annotated[
        str,
        Header(
            alias="X-Return-View-Handoff-Token",
            min_length=20,
            max_length=200,
        ),
    ],
) -> ReturnViewHandoffStatus:
    content = await _read_return_view_csv(file)
    try:
        return return_view_handoff_store.complete(
            portfolio_id=portfolio_id,
            handoff_id=handoff_id,
            token=handoff_token,
            content=content,
        )
    except HandoffAuthorizationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except HandoffConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except HandoffExpiredError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except HandoffNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/portfolios/import", response_model=DashboardData)
async def import_portfolio(
    background_tasks: BackgroundTasks,
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_file: Annotated[UploadFile, File()],
    history_file: Annotated[UploadFile | None, File()] = None,
) -> DashboardData:
    if not positions_file.filename or not positions_file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Positions must be a CSV file")
    if (
        history_file
        and history_file.filename
        and not history_file.filename.lower().endswith(".csv")
    ):
        raise HTTPException(status_code=400, detail="History must be a CSV file")
    try:
        positions_bytes = await positions_file.read(MAX_UPLOAD_BYTES + 1)
        if len(positions_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Positions file exceeds the 10 MB limit")
        positions_content = positions_bytes.decode("utf-8-sig")
        holdings, issues = parse_fidelity_positions(positions_content)
        history = []
        if history_file and history_file.filename:
            history_bytes = await history_file.read(MAX_UPLOAD_BYTES + 1)
            if len(history_bytes) > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="History file exceeds the 10 MB limit")
            history_content = history_bytes.decode("utf-8-sig")
            history, history_issues = parse_monthly_history(history_content)
            issues.extend(history_issues)
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    dated_prices = [item.price_as_of for item in holdings if item.price_as_of]
    record = repository.create_portfolio(
        name=name,
        source_label="Fidelity CSV",
        snapshot_date=max(dated_prices, default=date.today()),
        holdings=holdings,
        history=history,
        issues=issues,
    )
    # The legacy positions/monthly-history boundary remains snapshot-only. Automatic factor and
    # passive work begins from the reviewed three-part onboarding and update paths.
    background_tasks.add_task(_sync_security_history, record.id, False)
    return _dashboard(record.id)


async def _read_csv(upload: UploadFile, label: str) -> str:
    if not upload.filename or not upload.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail=f"{label} must be a CSV file")
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"{label} exceeds the 10 MB limit")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=422, detail=f"{label} must be UTF-8 text") from exc


async def _read_csv_files(uploads: list[UploadFile], label: str) -> list[str]:
    if not uploads:
        raise HTTPException(status_code=400, detail=f"At least one {label} CSV is required")
    if len(uploads) > MAX_EVIDENCE_FILES:
        raise HTTPException(
            status_code=400,
            detail=f"{label} accepts at most {MAX_EVIDENCE_FILES} CSV files",
        )

    contents: list[str] = []
    total_bytes = 0
    for file_number, upload in enumerate(uploads, start=1):
        if not upload.filename or not upload.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400, detail=f"{label} file {file_number} must be a CSV file"
            )
        content = await upload.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"{label} file {file_number} exceeds the 10 MB limit",
            )
        total_bytes += len(content)
        if total_bytes > MAX_EVIDENCE_TOTAL_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Combined {label} files exceed the 50 MB limit",
            )
        try:
            contents.append(content.decode("utf-8-sig"))
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=422, detail=f"{label} file {file_number} must be UTF-8 text"
            ) from exc
    return contents


def _flow_weight(raw: str) -> Decimal:
    try:
        weight = Decimal(raw)
    except InvalidOperation as exc:
        raise HTTPException(status_code=422, detail="Default flow weight must be numeric") from exc
    if not weight.is_finite() or not Decimal(0) <= weight <= Decimal(1):
        raise HTTPException(
            status_code=422, detail="Default flow weight must be between zero and one"
        )
    return weight


def _blocked_daily_import(series: DailyReturnSeries) -> dict[str, object]:
    issue_counts: dict[str, int] = {}
    for issue in series.issues:
        issue_counts[issue.code] = issue_counts.get(issue.code, 0) + 1
    return {
        "code": "daily_return_import_blocked",
        "message": series.detail,
        "issue_counts": dict(sorted(issue_counts.items())),
    }


def _parse_cash_flow_resolutions(raw: str | None) -> dict[str, CashFlowResolution]:
    if raw is None or not raw.strip():
        return {}
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Cash-flow resolutions must be valid JSON") from exc
    allowed = {"deposit", "withdrawal", "non_external"}
    if not isinstance(payload, dict) or any(
        not isinstance(key, str) or value not in allowed for key, value in payload.items()
    ):
        raise ValueError(
            "Cash-flow resolutions must map candidate IDs to deposit, withdrawal, or non_external"
        )
    return payload


def _resolved_cash_flow_map(
    portfolio_id: str | None,
    evidence: CashFlowEvidence,
    submitted: dict[str, CashFlowResolution],
) -> tuple[dict[str, CashFlowResolution], int]:
    stored = repository.get_cash_flow_resolutions(portfolio_id) if portfolio_id else {}
    resolved = dict(submitted)
    reused = 0
    for index, candidate in enumerate(evidence.candidates):
        candidate_id = cash_flow_candidate_id(index)
        if candidate.status != "needs_review" or candidate_id in resolved:
            continue
        prior = stored.get(cash_flow_candidate_fingerprint(candidate))
        if prior in {"deposit", "withdrawal", "non_external"}:
            resolved[candidate_id] = prior
            reused += 1
    return resolved, reused


def _cash_flow_preview(
    contents: list[str], portfolio_id: str | None = None
) -> CashFlowReviewPreview:
    evidence = parse_cash_flow_evidence_files(contents)
    resolutions, _ = _resolved_cash_flow_map(portfolio_id, evidence, {})
    resolved_evidence = apply_cash_flow_resolutions(evidence, resolutions)
    review_candidates = [
        CashFlowReviewCandidate(
            id=cash_flow_candidate_id(index),
            date=candidate.flow_date,
            amount=(
                format(candidate.flow_amount, "f") if candidate.flow_amount is not None else None
            ),
            direction=candidate.direction,
            rule=candidate.rule,
            reused_resolution=resolutions.get(cash_flow_candidate_id(index)),
        )
        for index, candidate in enumerate(evidence.candidates)
        if candidate.status == "needs_review"
    ]
    return CashFlowReviewPreview(
        input_kind=evidence.input_kind,
        total_candidates=len(evidence.candidates),
        accepted_external_flows=sum(
            candidate.status in {"explicit_external_flow", "resolved_external_flow"}
            for candidate in resolved_evidence.candidates
        ),
        resolved_non_external=sum(
            candidate.status == "resolved_non_external"
            for candidate in resolved_evidence.candidates
        ),
        review_candidates=review_candidates,
    )


@app.post(
    "/api/portfolios/import/fidelity-evidence/preview-cash-flows",
    response_model=CashFlowReviewPreview,
    response_model_exclude_none=True,
)
async def preview_manual_cash_flows(
    cash_flows_files: Annotated[list[UploadFile], File()],
) -> CashFlowReviewPreview:
    contents = await _read_csv_files(cash_flows_files, "Cash flows")
    try:
        return _cash_flow_preview(contents)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/api/portfolios/{portfolio_id}/updates/fidelity-evidence/preview-cash-flows",
    response_model=CashFlowReviewPreview,
    response_model_exclude_none=True,
)
async def preview_update_cash_flows(
    portfolio_id: str,
    cash_flows_files: Annotated[list[UploadFile], File()],
) -> CashFlowReviewPreview:
    if repository.get_portfolio(portfolio_id) is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    contents = await _read_csv_files(cash_flows_files, "Cash flows")
    try:
        return _cash_flow_preview(contents, portfolio_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _prepare_reviewed_fidelity_evidence(
    *,
    positions_files: list[UploadFile],
    cash_flows_files: list[UploadFile],
    balance_history_payload: str,
    flow_review_complete: bool,
    default_flow_weight: str,
    max_calendar_gap_days: int,
    cash_flow_resolutions: str | None = None,
    portfolio_id: str | None = None,
) -> _PreparedReviewedEvidence:
    positions_contents = await _read_csv_files(positions_files, "Positions")
    cash_flows_contents = await _read_csv_files(cash_flows_files, "Cash flows")
    try:
        holdings, positions_issues = parse_fidelity_position_files(positions_contents)
        if len(balance_history_payload.encode("utf-8")) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413, detail="BalanceHistory response exceeds the 10 MB limit"
            )
        values, value_issues = parse_fidelity_balance_history(
            balance_history_payload, max_calendar_gap_days=max_calendar_gap_days
        )
        raw_evidence = parse_cash_flow_evidence_files(cash_flows_contents)
        submitted = _parse_cash_flow_resolutions(cash_flow_resolutions)
        resolved, reused = _resolved_cash_flow_map(portfolio_id, raw_evidence, submitted)
        cash_flow_evidence = apply_cash_flow_resolutions(raw_evidence, resolved)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    daily_returns = calculate_daily_return_series(
        values,
        cash_flow_evidence.candidates,
        flow_review_complete=flow_review_complete,
        default_flow_weight=_flow_weight(default_flow_weight),
        input_issues=[*value_issues, *cash_flow_evidence.issues],
    )
    if not daily_returns.available:
        raise HTTPException(status_code=422, detail=_blocked_daily_import(daily_returns))

    resolution_fingerprints = {
        cash_flow_candidate_fingerprint(candidate): resolved[cash_flow_candidate_id(index)]
        for index, candidate in enumerate(raw_evidence.candidates)
        if candidate.status == "needs_review" and cash_flow_candidate_id(index) in resolved
    }
    dated_prices = [item.price_as_of for item in holdings if item.price_as_of]
    return _PreparedReviewedEvidence(
        holdings=holdings,
        issues=[*positions_issues, *daily_returns.issues],
        daily_returns=daily_returns,
        snapshot_date=max(dated_prices, default=date.today()),
        resolution_fingerprints=resolution_fingerprints,
        reused_cash_flow_decisions=reused,
        new_cash_flow_decisions=len(resolution_fingerprints) - reused,
    )


async def _import_reviewed_fidelity_evidence(
    *,
    background_tasks: BackgroundTasks,
    name: str,
    positions_files: list[UploadFile],
    cash_flows_files: list[UploadFile],
    balance_history_payload: str,
    flow_review_complete: bool,
    default_flow_weight: str,
    max_calendar_gap_days: int,
    source_label: str,
    cash_flow_resolutions: str | None = None,
) -> DashboardData:
    prepared = await _prepare_reviewed_fidelity_evidence(
        positions_files=positions_files,
        cash_flows_files=cash_flows_files,
        balance_history_payload=balance_history_payload,
        flow_review_complete=flow_review_complete,
        default_flow_weight=default_flow_weight,
        max_calendar_gap_days=max_calendar_gap_days,
        cash_flow_resolutions=cash_flow_resolutions,
    )
    record = repository.create_portfolio(
        name=name,
        source_label=source_label,
        snapshot_date=prepared.snapshot_date,
        holdings=prepared.holdings,
        history=[],
        issues=prepared.issues,
        daily_returns=prepared.daily_returns,
        cash_flow_resolutions=prepared.resolution_fingerprints,
    )
    _queue_automatic_preparation(record.id, background_tasks)
    return _dashboard(record.id)


@app.post("/api/portfolios/import/fidelity-evidence", response_model=DashboardData)
async def import_portfolio_from_manual_evidence(
    background_tasks: BackgroundTasks,
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_files: Annotated[list[UploadFile], File()],
    cash_flows_files: Annotated[list[UploadFile], File()],
    balance_history_payload: Annotated[str, Form(min_length=2)],
    flow_review_complete: Annotated[bool, Form()] = False,
    default_flow_weight: Annotated[str, Form()] = "0.5",
    max_calendar_gap_days: Annotated[int, Form(ge=1, le=31)] = 4,
    cash_flow_resolutions: Annotated[str | None, Form()] = None,
) -> DashboardData:
    return await _import_reviewed_fidelity_evidence(
        background_tasks=background_tasks,
        name=name,
        positions_files=positions_files,
        cash_flows_files=cash_flows_files,
        balance_history_payload=balance_history_payload,
        flow_review_complete=flow_review_complete,
        default_flow_weight=default_flow_weight,
        max_calendar_gap_days=max_calendar_gap_days,
        source_label="Fidelity manual paste · reviewed daily evidence",
        cash_flow_resolutions=cash_flow_resolutions,
    )


def _prepared_evidence_fingerprint(name: str, prepared: _PreparedReviewedEvidence) -> str:
    payload = {
        "name": name.strip(),
        "snapshot_date": prepared.snapshot_date.isoformat(),
        "holdings": [item.model_dump(mode="json") for item in prepared.holdings],
        "issues": [item.model_dump(mode="json") for item in prepared.issues],
        "daily_returns": prepared.daily_returns.model_dump(mode="json"),
        "cash_flow_resolutions": prepared.resolution_fingerprints,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _portfolio_update_preview(
    portfolio_id: str,
    name: str,
    prepared: _PreparedReviewedEvidence,
) -> PortfolioUpdatePreview:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    current_holdings = {item.symbol: item for item in repository.get_holdings(portfolio_id)}
    proposed_holdings = {item.symbol: item for item in prepared.holdings}
    current_symbols = set(current_holdings)
    proposed_symbols = set(proposed_holdings)
    shared_symbols = current_symbols & proposed_symbols
    changed = sorted(
        symbol
        for symbol in shared_symbols
        if current_holdings[symbol].model_dump(mode="json")
        != proposed_holdings[symbol].model_dump(mode="json")
    )
    current_returns = repository.get_daily_returns(portfolio_id)
    current_dates = (
        {point.valuation_date for point in current_returns.points} if current_returns else set()
    )
    proposed_dates = {point.valuation_date for point in prepared.daily_returns.points}
    return PortfolioUpdatePreview(
        portfolio_id=portfolio_id,
        portfolio_name=name.strip() or portfolio.name,
        current_revision_number=portfolio.revision_number,
        next_revision_number=portfolio.revision_number + 1,
        preview_fingerprint=_prepared_evidence_fingerprint(name, prepared),
        current_date_range=PortfolioDateRange(
            start_date=current_returns.start_date if current_returns else None,
            end_date=current_returns.end_date if current_returns else None,
        ),
        proposed_date_range=PortfolioDateRange(
            start_date=prepared.daily_returns.start_date,
            end_date=prepared.daily_returns.end_date,
        ),
        overlapping_valuation_dates=len(current_dates & proposed_dates),
        added_valuation_dates=len(proposed_dates - current_dates),
        holdings_added=sorted(proposed_symbols - current_symbols),
        holdings_removed=sorted(current_symbols - proposed_symbols),
        holdings_changed=changed,
        reused_cash_flow_decisions=prepared.reused_cash_flow_decisions,
        new_cash_flow_decisions=prepared.new_cash_flow_decisions,
        factor_analysis_invalidated=repository.get_factor_model(portfolio_id) is not None,
        passive_replica_invalidated=repository.get_passive_replica(portfolio_id) is not None,
    )


@app.post(
    "/api/portfolios/{portfolio_id}/updates/fidelity-evidence/preview",
    response_model=PortfolioUpdatePreview,
)
async def preview_portfolio_update(
    portfolio_id: str,
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_files: Annotated[list[UploadFile], File()],
    cash_flows_files: Annotated[list[UploadFile], File()],
    balance_history_payload: Annotated[str, Form(min_length=2)],
    flow_review_complete: Annotated[bool, Form()] = False,
    default_flow_weight: Annotated[str, Form()] = "0.5",
    max_calendar_gap_days: Annotated[int, Form(ge=1, le=31)] = 4,
    cash_flow_resolutions: Annotated[str | None, Form()] = None,
) -> PortfolioUpdatePreview:
    if repository.get_portfolio(portfolio_id) is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    prepared = await _prepare_reviewed_fidelity_evidence(
        positions_files=positions_files,
        cash_flows_files=cash_flows_files,
        balance_history_payload=balance_history_payload,
        flow_review_complete=flow_review_complete,
        default_flow_weight=default_flow_weight,
        max_calendar_gap_days=max_calendar_gap_days,
        cash_flow_resolutions=cash_flow_resolutions,
        portfolio_id=portfolio_id,
    )
    return _portfolio_update_preview(portfolio_id, name, prepared)


@app.post(
    "/api/portfolios/{portfolio_id}/updates/fidelity-evidence",
    response_model=PortfolioUpdateResult,
)
async def apply_portfolio_update(
    portfolio_id: str,
    background_tasks: BackgroundTasks,
    name: Annotated[str, Form(min_length=1, max_length=100)],
    positions_files: Annotated[list[UploadFile], File()],
    cash_flows_files: Annotated[list[UploadFile], File()],
    balance_history_payload: Annotated[str, Form(min_length=2)],
    expected_revision_number: Annotated[int, Form(ge=1)],
    preview_fingerprint: Annotated[str, Form(min_length=64, max_length=64)],
    flow_review_complete: Annotated[bool, Form()] = False,
    default_flow_weight: Annotated[str, Form()] = "0.5",
    max_calendar_gap_days: Annotated[int, Form(ge=1, le=31)] = 4,
    cash_flow_resolutions: Annotated[str | None, Form()] = None,
) -> PortfolioUpdateResult:
    prepared = await _prepare_reviewed_fidelity_evidence(
        positions_files=positions_files,
        cash_flows_files=cash_flows_files,
        balance_history_payload=balance_history_payload,
        flow_review_complete=flow_review_complete,
        default_flow_weight=default_flow_weight,
        max_calendar_gap_days=max_calendar_gap_days,
        cash_flow_resolutions=cash_flow_resolutions,
        portfolio_id=portfolio_id,
    )
    changes = _portfolio_update_preview(portfolio_id, name, prepared)
    if changes.current_revision_number != expected_revision_number:
        raise HTTPException(
            status_code=409,
            detail="Portfolio changed after preview. Review the latest data before applying again.",
        )
    if changes.preview_fingerprint != preview_fingerprint:
        raise HTTPException(
            status_code=409,
            detail="Evidence changed after preview. Review the proposed changes before applying.",
        )
    prior_dashboard = _dashboard(portfolio_id)
    try:
        repository.update_portfolio(
            portfolio_id,
            expected_revision_number=expected_revision_number,
            name=name,
            source_label="Fidelity manual paste · reviewed daily evidence",
            snapshot_date=prepared.snapshot_date,
            holdings=prepared.holdings,
            history=[],
            issues=prepared.issues,
            daily_returns=prepared.daily_returns,
            prior_dashboard=prior_dashboard,
            cash_flow_resolutions=prepared.resolution_fingerprints,
        )
    except PortfolioRevisionConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    _queue_automatic_preparation(portfolio_id, background_tasks)
    return PortfolioUpdateResult(dashboard=_dashboard(portfolio_id), changes=changes)


@app.get(
    "/api/portfolios/{portfolio_id}/revisions",
    response_model=list[PortfolioRevisionSummary],
)
def list_portfolio_revisions(portfolio_id: str) -> list[PortfolioRevisionSummary]:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    archived = [
        PortfolioRevisionSummary(
            revision_number=row["revision_number"],
            snapshot_date=date.fromisoformat(row["snapshot_date"]),
            accepted_at=datetime.fromisoformat(row["accepted_at"]),
            current=False,
        )
        for row in repository.list_portfolio_revision_rows(portfolio_id)
    ]
    return [
        PortfolioRevisionSummary(
            revision_number=portfolio.revision_number,
            snapshot_date=portfolio.snapshot_date,
            accepted_at=portfolio.updated_at or portfolio.created_at,
            current=True,
        ),
        *archived,
    ]


@app.get(
    "/api/portfolios/{portfolio_id}/revisions/{revision_number}",
    response_model=DashboardData,
)
def portfolio_revision(portfolio_id: str, revision_number: int) -> DashboardData:
    dashboard_data, _ = _export_revision_data(portfolio_id, revision_number)
    return dashboard_data


@app.get("/api/portfolios/{portfolio_id}/holdings.csv")
def export_holdings(portfolio_id: str) -> StreamingResponse:
    dashboard_data = _dashboard(portfolio_id)
    return StreamingResponse(
        iter([build_holdings_csv(dashboard_data)]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{portfolio_id}-holdings.csv"'},
    )


@app.get("/api/portfolios/{portfolio_id}/account-balances.csv")
def export_account_balances(portfolio_id: str) -> StreamingResponse:
    inputs = repository.get_dashboard_inputs(portfolio_id)
    if inputs is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    if inputs.portfolio.is_demo:
        raise HTTPException(
            status_code=409,
            detail="Account balance export is available only for imported daily account history.",
        )
    daily_returns = inputs.daily_returns
    if daily_returns is None or not daily_returns.available or not daily_returns.points:
        raise HTTPException(
            status_code=409,
            detail="Daily account balance history is not attached to this portfolio.",
        )

    return StreamingResponse(
        iter([build_account_balances_csv(daily_returns)]),
        media_type="text/csv",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{portfolio_id}-account-balance-history.csv"'
            )
        },
    )


@app.get("/api/portfolios/{portfolio_id}/daily-performance.csv")
def export_daily_performance(portfolio_id: str) -> StreamingResponse:
    dashboard_data = _dashboard(portfolio_id)
    if not dashboard_data.daily_returns.available or not dashboard_data.daily_returns.points:
        raise HTTPException(
            status_code=409,
            detail="Daily performance history is not available for this portfolio.",
        )
    return StreamingResponse(
        iter([build_daily_performance_csv(dashboard_data)]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{portfolio_id}-daily-performance.csv"'
        },
    )


def _export_revision_data(
    portfolio_id: str,
    revision_number: int | None = None,
    *,
    include_full_risk_matrix: bool = False,
) -> tuple[DashboardData, FactorModelEvidence | None]:
    portfolio = repository.get_portfolio(portfolio_id)
    if portfolio is None:
        raise HTTPException(status_code=404, detail="Portfolio not found")
    requested_revision = (
        revision_number if revision_number is not None else portfolio.revision_number
    )
    if requested_revision == portfolio.revision_number:
        inputs = repository.get_dashboard_inputs(portfolio_id)
        if inputs is None:
            raise HTTPException(status_code=404, detail="Portfolio not found")
        return (
            _dashboard(
                portfolio_id,
                dashboard_inputs=inputs,
                include_full_risk_matrix=include_full_risk_matrix,
            ),
            inputs.factor_model,
        )
    archived = repository.get_portfolio_revision_dashboard(portfolio_id, requested_revision)
    if archived is None:
        raise HTTPException(status_code=404, detail="Portfolio revision not found")
    return archived, None


def _analysis_export_response(
    portfolio_id: str,
    revision_number: int | None = None,
) -> StreamingResponse:
    dashboard_data, factor_model = _export_revision_data(
        portfolio_id,
        revision_number,
        include_full_risk_matrix=True,
    )
    payload = build_analysis_export_zip(dashboard_data, factor_model)
    return StreamingResponse(
        iter([payload]),
        media_type="application/zip",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{portfolio_id}-revision-'
                f'{dashboard_data.portfolio.revision_number}-analysis-export.zip"'
            )
        },
    )


@app.get("/api/portfolios/{portfolio_id}/analysis-export.zip")
def export_analysis_package(portfolio_id: str) -> StreamingResponse:
    return _analysis_export_response(portfolio_id)


@app.get("/api/portfolios/{portfolio_id}/revisions/{revision_number}/analysis-export.zip")
def export_revision_analysis_package(
    portfolio_id: str,
    revision_number: int,
) -> StreamingResponse:
    return _analysis_export_response(portfolio_id, revision_number)


@app.get("/api/methodology")
def methodology() -> dict[str, object]:
    return {
        "risk_model": "historical_shrinkage_v1 with proxy_covariance_v1 fallback",
        "risk_detail": (
            "Up to five calendar years of adjusted closes, a 757-price exact-shared "
            "core, disclosed 10%-weight/90%-history/85%-date-retention material exceptions, "
            "simple daily returns, Ledoit-Wolf covariance, and 252-period annualization."
        ),
        "risk_matrix": (
            "The exact historical or proxy correlation and annual decimal-return covariance "
            "inputs used by Risk and every optimizer, with a 20-asset default display and "
            "an on-demand complete-universe inspector that do not change calculations."
        ),
        "risk_stress_scenarios": (
            "Three fixed deterministic current-position shocks; not forecasts, probabilities, "
            "or trade instructions."
        ),
        "benchmark_stress": (
            "A request-scoped current-holdings linear sensitivity estimate using the latest "
            "126 to 252 exact aligned adjusted-close return intervals per holding and the "
            "configured ETF proxy. At least 90% of positive non-cash value must qualify. "
            "It is not a forecast, probability, historical replay, or worst-case bound."
        ),
        "efficient_frontier": (
            "Longest exact common window from a three-year core and five-year adjusted-close "
            "cache, including only disclosed material near-history exceptions that pass the "
            "10% weight, 90% observation, and 85% core-date-retention gates. The "
            "model uses annualized arithmetic mean returns and Ledoit-Wolf covariance. The "
            "long-only capped map includes minimum-variance, ex-post maximum-Sharpe, "
            "equal-risk-contribution risk parity, 41 frontier targets, and 160 deterministic "
            "feasible mixes using a fixed 4.00% annual risk-free assumption. "
            "Historical fits are not expected-return forecasts or recommendations."
        ),
        "black_litterman": (
            "User-authored absolute annual return views are combined with a neutral 4.00% "
            "prior through the same historical Ledoit-Wolf covariance. Per-view Idzorek "
            "confidence uses tau 0.05; posterior return and covariance feed a governed "
            "long-only capped frontier, deterministic feasible cloud, and named portfolio "
            "presets. A validated CSV or expiring loopback-only Codex handoff may prepare the "
            "same typed views, but a completed handoff remains a draft until the investor "
            "applies it. Views and results are ephemeral, and the scenario is not an "
            "application forecast or recommendation."
        ),
        "performance": "Modified Dietz estimate when validated monthly history is supplied.",
        "daily_performance": (
            "Cash-flow-reviewed daily valuation returns with date-level Modified Dietz "
            "estimates on external-flow intervals. The illustrative demo may instead use a "
            "separately typed quarterly-rebalanced path reconstructed from one exact bundled "
            "matrix of observed adjusted returns."
        ),
        "benchmark": (
            "Configured adjusted-close ETF proxy, aligned backward to reviewed "
            "portfolio valuation dates from a normalized local cache."
        ),
        "passive_leverage": (
            "A request-scoped historical what-if over the stored complete passive-comparison "
            "path. The selected ETF proxy or frozen replica return is reset to 25% through "
            "300% exposure on each aligned observation. Borrowing above 100% is charged at "
            "the user-supplied 0% through 30% annual-effective margin rate, converted to 252 "
            "return periods. Results are not persisted, forecasts, recommendations, or alpha."
        ),
        "factor_model": (
            "Versioned security-level style-factor proxy exposures. Weighted scores are not "
            "licensed MSCI Barra output, official z-scores, expected returns, or risk attribution."
        ),
        "excluded": [
            "forward-looking return forecasts",
            "trade execution",
            "tax-lot optimization",
            "verified TWR",
        ],
    }


def _spreadsheet_safe_cell(value: str) -> str:
    return spreadsheet_safe_cell(value)


def _web_file_path(path: str) -> Path:
    dist = WEB_DIST.resolve()
    candidate = (dist / path).resolve()
    if candidate.is_relative_to(dist) and candidate.is_file():
        return candidate
    return dist / "index.html"


if WEB_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def web_app(path: str) -> FileResponse:
        return FileResponse(_web_file_path(path))


_route_template = app


def create_app(dependencies: ApplicationDependencies) -> FastAPI:
    """Build an isolated API instance around explicit process dependencies."""

    @asynccontextmanager
    async def scoped_lifespan(application: FastAPI):
        token = _application_dependencies.set(dependencies)
        try:
            async with lifespan(application):
                yield
        finally:
            _application_dependencies.reset(token)

    created = FastAPI(
        title=_route_template.title,
        version=_route_template.version,
        description=_route_template.description,
        lifespan=scoped_lifespan,
    )
    framework_paths = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    created.router.routes.extend(
        route
        for route in _route_template.router.routes
        if getattr(route, "path", None) not in framework_paths
    )
    created.user_middleware = list(_route_template.user_middleware)

    @created.middleware("http")
    async def bind_dependencies(request: Request, call_next):
        token = _application_dependencies.set(dependencies)
        try:
            return await call_next(request)
        finally:
            _application_dependencies.reset(token)

    return created
