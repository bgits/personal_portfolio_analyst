from __future__ import annotations

import os
from datetime import timedelta
from typing import Protocol

import httpx
from portfolio_analyst.analysis.passive_replica import (
    PassiveReplicaError,
    build_passive_replica,
)
from portfolio_analyst.types import (
    DailyReturnSeries,
    PassiveReplicaAnalysis,
    PassiveReplicaCompilation,
    PassiveReplicaCompilationIssue,
    PassiveReplicaCompilationProgress,
)

from app.bundled_demo_history import (
    BUNDLED_DEMO_FACTOR_SOURCE_LABEL,
    BUNDLED_DEMO_PROVIDER,
    BUNDLED_DEMO_SOURCE_LABEL,
)
from app.factor_data.provider import FactorProviderError
from app.factor_data.public_sources import (
    FrenchFactorReturnSource,
    PublicFactorDataset,
)
from app.market_data.cache import (
    AdjustedCloseCachePolicy,
    adjusted_close_cache_state,
    load_adjusted_close_cache,
    sync_adjusted_close_cache,
)
from app.market_data.quota import next_hourly_retry_at
from app.market_data.tiingo import BenchmarkPriceProvider, BenchmarkProviderError
from app.passive_replica.catalog import (
    PASSIVE_REPLICA_CATALOG,
    PASSIVE_REPLICA_CATALOG_VERSION,
)
from app.passive_replica.fingerprint import passive_replica_input_fingerprint
from app.repo import (
    PassiveReplicaCompilationTransitionError,
)

REPLICA_PRICE_LOOKBACK_DAYS = 10


class ReplicaFactorSource(Protocol):
    def fetch_daily_factors(self) -> PublicFactorDataset: ...


class PassiveReplicaCompilationStore(Protocol):
    """Persistence capabilities consumed by passive-replica orchestration."""

    def claim_passive_replica_compilation(self, compilation_id: str) -> str | None: ...

    def get_passive_replica_compilation(
        self,
        compilation_id: str,
    ) -> PassiveReplicaCompilation | None: ...

    def get_daily_returns(self, portfolio_id: str) -> DailyReturnSeries | None: ...

    def set_passive_replica_compilation_stage(
        self,
        compilation_id: str,
        stage: str,
        *,
        worker_token: str,
    ) -> PassiveReplicaCompilation: ...

    def set_passive_replica_compilation_progress(
        self,
        compilation_id: str,
        progress: PassiveReplicaCompilationProgress,
        *,
        worker_token: str,
    ) -> PassiveReplicaCompilation: ...

    def pause_passive_replica_compilation(
        self,
        compilation_id: str,
        issue: PassiveReplicaCompilationIssue,
        progress: PassiveReplicaCompilationProgress,
        *,
        retry_at: object,
        worker_token: str,
    ) -> PassiveReplicaCompilation: ...

    def fail_passive_replica_compilation(
        self,
        compilation_id: str,
        issue: PassiveReplicaCompilationIssue,
        *,
        blocked: bool,
        worker_token: str,
    ) -> PassiveReplicaCompilation: ...

    def complete_passive_replica_compilation(
        self,
        compilation_id: str,
        analysis: PassiveReplicaAnalysis,
        *,
        worker_token: str,
    ) -> PassiveReplicaCompilation: ...


def replica_cache_ttl_hours() -> int:
    raw = os.environ.get("PORTFOLIO_REPLICA_CACHE_TTL_HOURS", "12")
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("PORTFOLIO_REPLICA_CACHE_TTL_HOURS must be an integer") from exc
    if not 1 <= value <= 168:
        raise ValueError("PORTFOLIO_REPLICA_CACHE_TTL_HOURS must be between 1 and 168")
    return value


def block_passive_replica_compilation(
    repository: PassiveReplicaCompilationStore,
    compilation_id: str,
    issue: PassiveReplicaCompilationIssue,
) -> None:
    worker_token = repository.claim_passive_replica_compilation(compilation_id)
    if worker_token is None:
        return
    repository.fail_passive_replica_compilation(
        compilation_id,
        issue,
        blocked=True,
        worker_token=worker_token,
    )


def _fail(
    repository: PassiveReplicaCompilationStore,
    compilation_id: str,
    issue: PassiveReplicaCompilationIssue,
    *,
    blocked: bool,
    worker_token: str,
) -> None:
    try:
        repository.fail_passive_replica_compilation(
            compilation_id,
            issue,
            blocked=blocked,
            worker_token=worker_token,
        )
    except PassiveReplicaCompilationTransitionError:
        return


def _factor_dataset(source: ReplicaFactorSource | None) -> PublicFactorDataset:
    if source is not None:
        return source.fetch_daily_factors()
    with httpx.Client(follow_redirects=False) as client:
        return FrenchFactorReturnSource(client=client).fetch_daily_factors()


def _checkpoint(
    progress: PassiveReplicaCompilationProgress,
    symbol: str,
    *,
    cached: bool,
) -> PassiveReplicaCompilationProgress:
    if symbol in progress.completed_symbol_ids:
        return progress.model_copy(update={"active_symbol": None})
    completed = [*progress.completed_symbol_ids, symbol]
    return progress.model_copy(
        update={
            "completed_symbols": len(completed),
            "cached_symbols": progress.cached_symbols + int(cached),
            "fetched_symbols": progress.fetched_symbols + int(not cached),
            "active_symbol": None,
            "completed_symbol_ids": completed,
        }
    )


def run_passive_replica_compilation(
    repository: PassiveReplicaCompilationStore,
    compilation_id: str,
    price_provider: BenchmarkPriceProvider | None,
    factor_source: ReplicaFactorSource | None = None,
    series_override: DailyReturnSeries | None = None,
) -> None:
    worker_token = repository.claim_passive_replica_compilation(compilation_id)
    if worker_token is None:
        return
    compilation = repository.get_passive_replica_compilation(compilation_id)
    if compilation is None:
        return
    progress = compilation.progress
    current_stage = "market_data"
    try:
        series = series_override or repository.get_daily_returns(compilation.portfolio_id)
        if series is None or not series.available or not series.start_date or not series.end_date:
            raise PassiveReplicaError(
                "daily_returns_unavailable",
                (
                    "A complete daily return series from reviewed account evidence or an "
                    "explicitly labeled historical simulation is required."
                ),
                gate="missing_daily_returns",
            )
        if (
            passive_replica_input_fingerprint(series, PASSIVE_REPLICA_CATALOG_VERSION)
            != compilation.input_fingerprint
        ):
            raise PassiveReplicaError(
                "replica_input_changed",
                "The reviewed daily return evidence changed before generation started; retry.",
                gate="source_unavailable",
                retryable=True,
            )

        repository.set_passive_replica_compilation_stage(
            compilation_id,
            "market_data",
            worker_token=worker_token,
        )
        fetch_start = (
            series.start_date
            if series.evidence_status == "hypothetical_historical"
            else series.start_date - timedelta(days=REPLICA_PRICE_LOOKBACK_DAYS)
        )
        provider_name = price_provider.provider_name if price_provider is not None else "tiingo"
        cache_policy = AdjustedCloseCachePolicy(
            provider=provider_name,
            ttl_hours=replica_cache_ttl_hours(),
            correction_window_days=REPLICA_PRICE_LOOKBACK_DAYS,
            end_tolerance_days=4,
        )
        completed = set(progress.completed_symbol_ids)
        pending = [
            candidate for candidate in PASSIVE_REPLICA_CATALOG if candidate.symbol not in completed
        ]
        states = {
            candidate.symbol: adjusted_close_cache_state(
                repository,
                candidate.symbol,
                start_date=fetch_start,
                end_date=series.end_date,
                policy=cache_policy,
            )
            for candidate in pending
        }

        for candidate in pending:
            state = states[candidate.symbol]
            if not (state.covers and (state.fresh or price_provider is None)):
                continue
            progress = _checkpoint(progress, candidate.symbol, cached=True)
            repository.set_passive_replica_compilation_progress(
                compilation_id,
                progress,
                worker_token=worker_token,
            )

        missing = [candidate for candidate in pending if not states[candidate.symbol].covers]
        stale = [
            candidate
            for candidate in pending
            if (
                price_provider is not None
                and states[candidate.symbol].covers
                and not states[candidate.symbol].fresh
            )
        ]
        if missing and price_provider is None:
            missing_symbols = ", ".join(candidate.symbol for candidate in missing)
            raise PassiveReplicaError(
                "candidate_price_history_missing",
                (f"The passive replica needs adjusted-price history for: {missing_symbols}."),
                gate="source_unavailable",
            )
        for candidate in [*missing, *stale]:
            if candidate.symbol in progress.completed_symbol_ids:
                continue
            if price_provider is None:
                raise RuntimeError("Missing proxy history cannot refresh without a provider")
            progress = progress.model_copy(update={"active_symbol": candidate.symbol})
            repository.set_passive_replica_compilation_progress(
                compilation_id,
                progress,
                worker_token=worker_token,
            )
            result = sync_adjusted_close_cache(
                repository,
                price_provider,
                candidate.symbol,
                fetch_start,
                series.end_date,
                policy=cache_policy,
            )
            progress = _checkpoint(
                progress,
                candidate.symbol,
                cached=result.status == "cached",
            )
            repository.set_passive_replica_compilation_progress(
                compilation_id,
                progress,
                worker_token=worker_token,
            )

        if progress.completed_symbols != len(PASSIVE_REPLICA_CATALOG):
            raise RuntimeError("Passive-replica market-data checkpoint is incomplete")
        candidate_prices = {
            candidate.symbol: load_adjusted_close_cache(
                repository,
                candidate.symbol,
                provider_name,
                fetch_start,
                series.end_date,
            )
            for candidate in PASSIVE_REPLICA_CATALOG
        }

        current_stage = "factor_alignment"
        repository.set_passive_replica_compilation_stage(
            compilation_id,
            "factor_alignment",
            worker_token=worker_token,
        )
        factors = _factor_dataset(factor_source)

        current_stage = "replica_fit"
        repository.set_passive_replica_compilation_stage(
            compilation_id,
            "replica_fit",
            worker_token=worker_token,
        )
        analysis = build_passive_replica(
            series,
            candidate_prices,
            factors.points,
            list(PASSIVE_REPLICA_CATALOG),
            compilation_id=compilation_id,
            catalog_version=PASSIVE_REPLICA_CATALOG_VERSION,
            factor_source_version=factors.source_version,
        )
        if provider_name == BUNDLED_DEMO_PROVIDER:
            analysis = analysis.model_copy(
                update={
                    "methodology": (
                        "Historical factor-loading passive replica with a daily-rebalanced path"
                    ),
                    "detail": (
                        "Bundled observed ETF returns and public factor returns fit the weights "
                        "on an earlier interval and test the frozen mix on later dates. The "
                        "portfolio itself remains hypothetical; the result is not a custom "
                        "index, recommendation, or forecast."
                    ),
                    "source_label": (
                        f"{BUNDLED_DEMO_SOURCE_LABEL}; {BUNDLED_DEMO_FACTOR_SOURCE_LABEL}"
                    ),
                }
            )

        current_stage = "holdout_validation"
        repository.set_passive_replica_compilation_stage(
            compilation_id,
            "holdout_validation",
            worker_token=worker_token,
        )
        latest = series_override or repository.get_daily_returns(compilation.portfolio_id)
        if latest is None or (
            passive_replica_input_fingerprint(latest, PASSIVE_REPLICA_CATALOG_VERSION)
            != compilation.input_fingerprint
        ):
            raise PassiveReplicaError(
                "replica_input_changed",
                "The reviewed daily return evidence changed during generation; retry.",
                gate="source_unavailable",
                retryable=True,
            )

        current_stage = "persistence"
        repository.set_passive_replica_compilation_stage(
            compilation_id,
            "persistence",
            worker_token=worker_token,
        )
        repository.complete_passive_replica_compilation(
            compilation_id,
            analysis,
            worker_token=worker_token,
        )
    except PassiveReplicaError as exc:
        _fail(
            repository,
            compilation_id,
            PassiveReplicaCompilationIssue(
                code=exc.code,
                message=exc.detail,
                stage=current_stage,
                retryable=exc.retryable,
            ),
            blocked=True,
            worker_token=worker_token,
        )
    except BenchmarkProviderError as exc:
        if exc.code == "provider_rate_limited":
            try:
                repository.pause_passive_replica_compilation(
                    compilation_id,
                    PassiveReplicaCompilationIssue(
                        code=exc.code,
                        message=(
                            "Market-data request capacity is paused. This run will resume "
                            "automatically after the next quota window."
                        ),
                        stage=current_stage,
                        retryable=True,
                    ),
                    progress,
                    retry_at=exc.retry_at or next_hourly_retry_at(),
                    worker_token=worker_token,
                )
            except PassiveReplicaCompilationTransitionError:
                return
            return
        _fail(
            repository,
            compilation_id,
            PassiveReplicaCompilationIssue(
                code=exc.code,
                message=exc.detail,
                stage=current_stage,
                retryable=exc.code
                in {"provider_timeout", "provider_transport_failed", "provider_rate_limited"},
            ),
            blocked=exc.code in {"provider_auth_failed", "benchmark_symbol_not_found"},
            worker_token=worker_token,
        )
    except FactorProviderError as exc:
        _fail(
            repository,
            compilation_id,
            PassiveReplicaCompilationIssue(
                code=exc.code,
                message=exc.message,
                stage=current_stage,
                retryable=exc.retryable,
            ),
            blocked=exc.blocked,
            worker_token=worker_token,
        )
    except ValueError as exc:
        _fail(
            repository,
            compilation_id,
            PassiveReplicaCompilationIssue(
                code="replica_configuration_invalid",
                message=str(exc)[:500],
                stage=current_stage,
            ),
            blocked=True,
            worker_token=worker_token,
        )
    except PassiveReplicaCompilationTransitionError:
        return
    except Exception:
        _fail(
            repository,
            compilation_id,
            PassiveReplicaCompilationIssue(
                code="passive_replica_failed",
                message="Passive-replica generation failed before validated evidence was attached.",
                stage=current_stage,
                retryable=True,
            ),
            blocked=False,
            worker_token=worker_token,
        )
