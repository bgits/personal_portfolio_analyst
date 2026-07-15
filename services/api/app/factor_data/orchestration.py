import os
import re
from datetime import UTC, datetime

from portfolio_analyst.analysis.factors import analyze_factor_model
from portfolio_analyst.ingest.factors import validate_factor_evidence
from portfolio_analyst.types import (
    FactorCompilation,
    FactorCompilationIssue,
    FactorCompilationProgress,
    FactorModelEvidence,
    Holding,
    PortfolioRecord,
)

from app.factor_data.fingerprint import holdings_fingerprint
from app.factor_data.provider import (
    FactorEvidenceProvider,
    FactorProviderError,
    FactorProviderRequest,
)
from app.repo import (
    FactorCompilationSnapshotChangedError,
    FactorCompilationTransitionError,
    PortfolioRepository,
)

AUTOMATED_FACTOR_MODEL_ID = "style_factor_proxy_v2"
AUTOMATED_FACTOR_FORMULA_VERSION = "pending_provider_formula"


def factor_model_readiness(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
) -> tuple[bool, bool]:
    analysis = analyze_factor_model(portfolio.snapshot_date, holdings, evidence)
    analysis_ready = analysis.available
    rebalance_ready = bool(
        analysis_ready
        and evidence
        and any(profile.profile_kind == "completion_sleeve" for profile in evidence.profiles)
    )
    return analysis_ready, rebalance_ready


def unavailable_provider_issues(
    holdings: list[Holding],
) -> tuple[str, list[FactorCompilationIssue]]:
    if not os.environ.get("TIINGO_API_KEY", "").strip():
        return (
            "not_configured",
            [
                FactorCompilationIssue(
                    code="provider_not_configured",
                    message=(
                        "Configure a governed factor provider before generating normalized "
                        "style-factor evidence."
                    ),
                    stage="provider_preflight",
                )
            ],
        )

    issues = [
        FactorCompilationIssue(
            code="tiingo_eod_only",
            message=(
                "TIINGO_API_KEY currently enables end-of-day market data, not the complete "
                "ten-factor evidence contract."
            ),
            stage="provider_preflight",
        ),
        FactorCompilationIssue(
            code="fundamentals_source_unavailable",
            message=(
                "A governed fundamentals and classification source is required for size, "
                "value, growth, quality, and leverage."
            ),
            stage="provider_preflight",
        ),
        FactorCompilationIssue(
            code="reference_universe_unavailable",
            message=(
                "A versioned reference-universe calibration is required before exposures "
                "can be benchmark-centered."
            ),
            stage="provider_preflight",
        ),
        FactorCompilationIssue(
            code="completion_sleeves_unavailable",
            message=(
                "A governed completion-sleeve catalog is required before factor-rebalance "
                "scenarios can be enabled."
            ),
            stage="provider_preflight",
        ),
    ]
    fund_symbols = [
        holding.symbol
        for holding in holdings
        if holding.market_value > 0
        and holding.security_type.casefold() in {"etf", "mutual fund", "fund"}
    ]
    issues.append(
        FactorCompilationIssue(
            code="fund_lookthrough_unavailable",
            message=(
                "A governed fund look-through or fund-exposure source is required"
                + (f" for {len(fund_symbols)} fund holdings." if fund_symbols else ".")
            ),
            stage="provider_preflight",
        )
    )
    return "tiingo_eod_only", issues


def block_factor_compilation(
    repository: PortfolioRepository,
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
    repository: PortfolioRepository,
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
    repository: PortfolioRepository,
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
    current_stage = "provider_preflight"
    try:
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
        request = FactorProviderRequest.from_holdings(portfolio.snapshot_date, holdings)
        current_stage = "provider_request"
        repository.set_factor_compilation_state(
            compilation_id,
            status="running",
            stage="provider_request",
            worker_token=worker_token,
        )
        evidence = provider.fetch_factor_model(request)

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
        validate_factor_evidence(evidence, require_instrument_kind=True)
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
        excluded_symbols = {item.symbol.upper() for item in analysis.exclusions}
        covered_holdings = len(expected_symbols - excluded_symbols)
        progress = FactorCompilationProgress(
            total_holdings=len(positive),
            completed_holdings=len(positive),
            covered_holdings=covered_holdings,
            coverage=analysis.coverage,
        )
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
