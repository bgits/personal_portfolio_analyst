import re
import threading
from datetime import UTC, datetime
from typing import Protocol

from portfolio_analyst.analysis.factors import (
    analyze_factor_model,
    factor_rebalance_unknown_instrument_symbols,
)
from portfolio_analyst.ingest.factors import validate_factor_evidence
from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorAnalysis,
    FactorCompilation,
    FactorCompilationIssue,
    FactorCompilationProgress,
    FactorCoverage,
    FactorModelEvidence,
    Holding,
    PortfolioRecord,
)

from app.factor_data.fingerprint import holdings_fingerprint
from app.factor_data.provider import (
    FactorEvidenceProvider,
    FactorProviderError,
    FactorProviderProgress,
    FactorProviderRequest,
)
from app.repo import (
    FactorCompilationSnapshotChangedError,
    FactorCompilationTransitionError,
)

AUTOMATED_FACTOR_MODEL_ID = "style_factor_proxy_v3"
AUTOMATED_FACTOR_FORMULA_VERSION = "pending_provider_formula"


class FactorCompilationStore(Protocol):
    """Persistence capabilities consumed by the factor-compilation use case."""

    def claim_factor_compilation(self, compilation_id: str) -> str | None: ...

    def get_factor_compilation(self, compilation_id: str) -> FactorCompilation | None: ...

    def get_portfolio(self, portfolio_id: str) -> PortfolioRecord | None: ...

    def get_holdings(self, portfolio_id: str) -> list[Holding]: ...

    def get_factor_model(self, portfolio_id: str) -> FactorModelEvidence | None: ...

    def set_factor_compilation_state(
        self,
        compilation_id: str,
        **changes: object,
    ) -> FactorCompilation: ...

    def set_factor_compilation_progress(
        self,
        compilation_id: str,
        progress: FactorCompilationProgress,
        *,
        worker_token: str,
    ) -> FactorCompilation: ...

    def pause_factor_compilation(
        self,
        compilation_id: str,
        issue: FactorCompilationIssue,
        progress: FactorCompilationProgress,
        *,
        retry_at: datetime,
        worker_token: str,
    ) -> FactorCompilation: ...

    def complete_factor_compilation(
        self,
        compilation_id: str,
        evidence: FactorModelEvidence,
        progress: FactorCompilationProgress,
        *,
        issues: list[FactorCompilationIssue] | None = None,
        worker_token: str,
    ) -> FactorCompilation: ...


def factor_model_readiness(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
) -> tuple[bool, bool]:
    analysis = analyze_factor_model(portfolio.snapshot_date, holdings, evidence)
    analysis_ready = analysis.available
    rebalance_ready = analysis.rebalance_ready
    return analysis_ready, rebalance_ready


def unavailable_provider_issues(
    _holdings: list[Holding],
) -> tuple[str, list[FactorCompilationIssue]]:
    return (
        "not_configured",
        [
            FactorCompilationIssue(
                code="provider_not_configured",
                message=(
                    "Configure backend market data or a reviewed normalized factor "
                    "provider before generating factor evidence."
                ),
                stage="provider_preflight",
                scope="run",
            )
        ],
    )


def _compilation_progress(
    holdings: list[Holding],
    evidence: FactorModelEvidence,
    analysis: FactorAnalysis,
    price_progress: FactorCompilationProgress,
) -> FactorCompilationProgress:
    holding_profiles = {
        profile.symbol.upper(): profile
        for profile in evidence.profiles
        if profile.profile_kind == "holding"
    }
    tier_counts = {
        "direct_characteristic": 0,
        "returns_based": 0,
        "unavailable": 0,
        "provided_model": 0,
    }
    covered_symbols: set[str] = set()
    for symbol, profile in holding_profiles.items():
        if profile.factor_estimates:
            for estimate in profile.factor_estimates:
                tier_counts[estimate.tier] += 1
                if estimate.value is not None:
                    covered_symbols.add(symbol)
        elif profile.exposures is not None:
            tier_counts["provided_model"] += len(FACTOR_KEYS)
            covered_symbols.add(symbol)
    return FactorCompilationProgress(
        total_holdings=sum(holding.market_value > 0 for holding in holdings),
        completed_holdings=sum(holding.market_value > 0 for holding in holdings),
        covered_holdings=len(covered_symbols),
        coverage=analysis.coverage,
        direct_estimates=tier_counts["direct_characteristic"],
        returns_based_estimates=tier_counts["returns_based"],
        unavailable_estimates=tier_counts["unavailable"],
        provided_estimates=tier_counts["provided_model"],
        cached_holdings=price_progress.cached_holdings,
        fetched_holdings=price_progress.fetched_holdings,
        completed_symbol_ids=price_progress.completed_symbol_ids,
        factor_coverage=[
            FactorCoverage(
                key=exposure.key,
                available=exposure.available,
                gate=exposure.gate,
                coverage=exposure.coverage,
            )
            for exposure in analysis.exposures
        ],
    )


def _ready_issues(
    analysis: FactorAnalysis,
    evidence: FactorModelEvidence,
    holdings: list[Holding],
) -> list[FactorCompilationIssue]:
    weights = {
        holding.symbol.upper(): holding.market_value
        for holding in holdings
        if holding.market_value > 0
    }
    issues: list[FactorCompilationIssue] = []
    profiles = {
        profile.symbol.upper(): profile
        for profile in evidence.profiles
        if profile.profile_kind == "holding"
    }
    for exposure in analysis.exposures:
        if exposure.coverage.unavailable_weight <= 1e-12:
            continue
        reasons: dict[str, tuple[str, float]] = {}
        for symbol, profile in profiles.items():
            estimate = next(
                (item for item in profile.factor_estimates if item.key == exposure.key),
                None,
            )
            if estimate is None or estimate.value is not None:
                continue
            reason_code = estimate.reason_code or "source_evidence_unavailable"
            reason = estimate.reason or "No qualifying evidence is available."
            current_reason, current_value = reasons.get(reason_code, (reason, 0.0))
            reasons[reason_code] = (current_reason, current_value + weights.get(symbol, 0.0))
        reason = (
            max(reasons.values(), key=lambda item: item[1])[0]
            if reasons
            else ("No qualifying evidence is available for the missing portfolio weight.")
        )
        issues.append(
            FactorCompilationIssue(
                code=f"factor_{exposure.key}_{exposure.gate}",
                message=(
                    f"{exposure.label} covers {exposure.coverage.covered_weight:.1%} of "
                    f"portfolio value; {exposure.coverage.unavailable_weight:.1%} remains "
                    f"unavailable. {reason}"
                )[:500],
                stage="complete",
                scope="analysis",
            )
        )
    if analysis.gate != "ready" and not analysis.scenario_configurable:
        issues.append(
            FactorCompilationIssue(
                code="scoped_factor_scenario_unavailable",
                message=analysis.scenario_detail,
                stage="complete",
                scope="rebalance",
            )
        )
    unknown_instruments = factor_rebalance_unknown_instrument_symbols(holdings, evidence)
    if unknown_instruments:
        issues.append(
            FactorCompilationIssue(
                code="instrument_kind_unavailable",
                message=(
                    f"{len(unknown_instruments)} supported holding"
                    f"{'s' if len(unknown_instruments) != 1 else ''} lack a governed instrument "
                    "kind, so factor-rebalance constraints cannot route them safely."
                ),
                stage="complete",
                scope="rebalance",
            )
        )
    if not analysis.completion_candidates:
        issues.append(
            FactorCompilationIssue(
                code="completion_destinations_unavailable",
                message=(
                    "No eligible current fund or cash holding and no reviewed completion "
                    "profile is available as a user-approved scenario destination."
                ),
                stage="complete",
                scope="rebalance",
            )
        )
    return issues


def block_factor_compilation(
    repository: FactorCompilationStore,
    compilation: FactorCompilation,
    issues: list[FactorCompilationIssue],
) -> FactorCompilation:
    portfolio = repository.get_portfolio(compilation.portfolio_id)
    holdings = repository.get_holdings(compilation.portfolio_id) if portfolio else []
    evidence = repository.get_factor_model(compilation.portfolio_id) if portfolio else None
    analysis_ready, rebalance_ready = (
        factor_model_readiness(portfolio, holdings, evidence) if portfolio else (False, False)
    )
    return repository.set_factor_compilation_state(
        compilation.id,
        status="blocked",
        stage="provider_preflight",
        issues=issues,
        analysis_ready=analysis_ready,
        rebalance_ready=rebalance_ready,
        previous_model_preserved=evidence is not None,
    )


def _terminal_failure(
    repository: FactorCompilationStore,
    compilation: FactorCompilation,
    issue: FactorCompilationIssue,
    *,
    blocked: bool,
    worker_token: str,
    progress: FactorCompilationProgress | None = None,
) -> FactorCompilation | None:
    portfolio = repository.get_portfolio(compilation.portfolio_id)
    holdings = repository.get_holdings(compilation.portfolio_id) if portfolio else []
    evidence = repository.get_factor_model(compilation.portfolio_id) if portfolio else None
    analysis_ready, rebalance_ready = (
        factor_model_readiness(portfolio, holdings, evidence) if portfolio else (False, False)
    )
    try:
        return repository.set_factor_compilation_state(
            compilation.id,
            status="blocked" if blocked else "failed",
            stage=issue.stage,
            progress=progress,
            issues=[issue],
            analysis_ready=analysis_ready,
            rebalance_ready=rebalance_ready,
            previous_model_preserved=evidence is not None,
            worker_token=worker_token,
        )
    except FactorCompilationTransitionError:
        # Another API process recovered or terminalized this lease; stale work is discarded.
        return None


def run_factor_compilation(
    repository: FactorCompilationStore,
    compilation_id: str,
    provider: FactorEvidenceProvider,
) -> None:
    worker_token = repository.claim_factor_compilation(compilation_id)
    if worker_token is None:
        return
    compilation = repository.get_factor_compilation(compilation_id)
    if compilation is None:
        return
    progress = compilation.progress
    progress_lock = threading.Lock()
    current_stage = compilation.stage if compilation.stage != "queued" else "provider_preflight"
    try:
        if compilation.stage == "queued":
            repository.set_factor_compilation_state(
                compilation_id,
                status="running",
                stage="provider_preflight",
                issues=[],
                worker_token=worker_token,
            )
        portfolio = repository.get_portfolio(compilation.portfolio_id)
        if portfolio is None:
            raise ValueError("The portfolio was removed before compilation started")
        holdings = repository.get_holdings(compilation.portfolio_id)
        positive = [holding for holding in holdings if holding.market_value > 0]
        positive_symbols = [holding.symbol.upper() for holding in positive]
        if len(positive_symbols) != len(set(positive_symbols)):
            raise ValueError(
                "Automated factor compilation requires unique positive holding symbols"
            )
        if any(holding.market_value < 0 for holding in holdings):
            raise ValueError(
                "Automated style-factor compilation currently requires long-only holdings"
            )
        if holdings_fingerprint(portfolio, holdings) != compilation.snapshot_fingerprint:
            issue = FactorCompilationIssue(
                code="portfolio_changed",
                message=(
                    "The portfolio changed before factor evidence could resume; retry against "
                    "the current snapshot."
                ),
                stage=current_stage,
                retryable=True,
            )
            _terminal_failure(
                repository,
                compilation,
                issue,
                blocked=True,
                worker_token=worker_token,
                progress=progress,
            )
            return
        request = FactorProviderRequest.from_holdings(portfolio.snapshot_date, holdings)
        current_stage = "provider_request"
        repository.set_factor_compilation_state(
            compilation_id,
            status="running",
            stage="provider_request",
            worker_token=worker_token,
        )

        def checkpoint_price(symbol: str, cached: bool) -> None:
            nonlocal progress
            normalized = symbol.upper()
            if normalized not in positive_symbols:
                return
            with progress_lock:
                if normalized in progress.completed_symbol_ids:
                    return
                completed_symbols = [*progress.completed_symbol_ids, normalized]
                next_progress = progress.model_copy(
                    update={
                        "completed_holdings": len(completed_symbols),
                        "cached_holdings": progress.cached_holdings + int(cached),
                        "fetched_holdings": progress.fetched_holdings + int(not cached),
                        "completed_symbol_ids": completed_symbols,
                    }
                )
                try:
                    repository.set_factor_compilation_progress(
                        compilation_id,
                        next_progress,
                        worker_token=worker_token,
                    )
                except FactorCompilationTransitionError:
                    return
                progress = next_progress

        evidence = provider.fetch_factor_model(
            request,
            FactorProviderProgress(
                completed_symbols=frozenset(progress.completed_symbol_ids),
                on_price_ready=checkpoint_price,
            ),
        )

        current_stage = "validation"
        repository.set_factor_compilation_state(
            compilation_id,
            status="running",
            stage="validation",
            worker_token=worker_token,
        )
        provider_formula_version = (evidence.formula_version or "").strip()
        invalid_formula_claim = any(
            term in provider_formula_version
            for term in ("barra", "msci", "licensed", "official", "historical")
        )
        if (
            re.fullmatch(r"[a-z][a-z0-9._-]{0,99}", provider_formula_version) is None
            or invalid_formula_claim
        ):
            raise ValueError(
                "Generated factor evidence formula_version requires a lowercase version "
                "identifier and must not imply licensed, official, historical, MSCI, or "
                "Barra output"
            )
        evidence = evidence.model_copy(
            update={
                "model_id": AUTOMATED_FACTOR_MODEL_ID,
                "origin": "compiled_provider",
                "compilation_id": compilation_id,
                "formula_version": provider_formula_version,
                "generated_at": datetime.now(UTC),
                "provider": provider.provider_name,
            }
        )
        complete_factor_values = all(
            profile.exposures is not None
            or (
                profile.factor_estimates
                and all(estimate.value is not None for estimate in profile.factor_estimates)
            )
            for profile in evidence.profiles
        )
        validate_factor_evidence(
            evidence,
            require_instrument_kind=complete_factor_values,
        )
        if evidence.as_of_date > portfolio.snapshot_date:
            raise ValueError(
                "Generated factor evidence cannot be dated after the portfolio snapshot"
            )
        expected_symbols = set(positive_symbols)
        generated_symbols = {
            profile.symbol for profile in evidence.profiles if profile.profile_kind == "holding"
        }
        if generated_symbols != expected_symbols:
            missing = sorted(expected_symbols - generated_symbols)
            extra = sorted(generated_symbols - expected_symbols)
            parts = []
            if missing:
                parts.append(f"missing {', '.join(missing)}")
            if extra:
                parts.append(f"unexpected {', '.join(extra)}")
            raise ValueError(
                "Generated holding profiles must exactly match the positive portfolio: "
                + "; ".join(parts)
            )

        analysis = analyze_factor_model(portfolio.snapshot_date, holdings, evidence)
        progress = _compilation_progress(holdings, evidence, analysis, progress)
        if not analysis.available:
            raise ValueError(analysis.detail)

        latest_portfolio = repository.get_portfolio(compilation.portfolio_id)
        latest_holdings = repository.get_holdings(compilation.portfolio_id)
        if (
            latest_portfolio is None
            or holdings_fingerprint(latest_portfolio, latest_holdings)
            != compilation.snapshot_fingerprint
        ):
            issue = FactorCompilationIssue(
                code="portfolio_changed",
                message=(
                    "The portfolio changed while factor evidence was being generated; retry "
                    "against the current snapshot."
                ),
                stage="validation",
                retryable=True,
            )
            _terminal_failure(
                repository,
                compilation,
                issue,
                blocked=True,
                worker_token=worker_token,
                progress=progress,
            )
            return

        current_stage = "persistence"
        repository.set_factor_compilation_state(
            compilation_id,
            status="running",
            stage="persistence",
            progress=progress,
            worker_token=worker_token,
        )
        repository.complete_factor_compilation(
            compilation_id,
            evidence,
            progress,
            worker_token=worker_token,
            issues=_ready_issues(analysis, evidence, holdings),
        )
    except FactorCompilationSnapshotChangedError:
        issue = FactorCompilationIssue(
            code="portfolio_changed",
            message=(
                "The portfolio changed before generated factor evidence could be committed; "
                "retry against the current snapshot."
            ),
            stage=current_stage,
            retryable=True,
        )
        _terminal_failure(
            repository,
            compilation,
            issue,
            blocked=True,
            worker_token=worker_token,
            progress=progress,
        )
    except FactorCompilationTransitionError:
        return
    except FactorProviderError as exc:
        if exc.code == "provider_rate_limited" and exc.retry_at is not None:
            issue = FactorCompilationIssue(
                code=exc.code,
                message=(
                    "Tiingo request capacity is paused. This run will resume automatically "
                    "after the next quota window."
                ),
                stage=current_stage,
                retryable=True,
            )
            try:
                with progress_lock:
                    repository.pause_factor_compilation(
                        compilation_id,
                        issue,
                        progress,
                        retry_at=exc.retry_at,
                        worker_token=worker_token,
                    )
            except FactorCompilationTransitionError:
                return
            return
        issue = FactorCompilationIssue(
            code=exc.code,
            message=exc.message,
            stage=current_stage,
            retryable=exc.retryable,
        )
        _terminal_failure(
            repository,
            compilation,
            issue,
            blocked=exc.blocked,
            worker_token=worker_token,
            progress=progress,
        )
    except ValueError as exc:
        issue = FactorCompilationIssue(
            code="generated_evidence_invalid",
            message=str(exc)[:500],
            stage=current_stage,
        )
        _terminal_failure(
            repository,
            compilation,
            issue,
            blocked=True,
            worker_token=worker_token,
            progress=progress,
        )
    except Exception:
        issue = FactorCompilationIssue(
            code="factor_compilation_failed",
            message="The factor compilation failed before validated evidence could be attached.",
            stage=current_stage,
            retryable=True,
        )
        _terminal_failure(
            repository,
            compilation,
            issue,
            blocked=False,
            worker_token=worker_token,
            progress=progress,
        )
