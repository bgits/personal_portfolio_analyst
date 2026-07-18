from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta

from portfolio_analyst.types import (
    BenchmarkPricePoint,
    Holding,
    PortfolioRecord,
    SecurityHistoryJob,
    SecurityHistoryJobProgress,
)

from app.market_data.quota import TiingoQuotaCoordinator, next_hourly_retry_at
from app.market_data.security_history import (
    SecurityHistoryConfig,
    eligible_security_holdings,
    provider_symbol,
)
from app.market_data.tiingo import AdjustedCloseProvider, MarketDataProviderError
from app.repo import PortfolioRepository, SecurityHistoryJobTransitionError

FATAL_PROVIDER_CODES = {
    "provider_auth_failed",
    "provider_transport_failed",
    "provider_timeout",
    "provider_http_failed",
    "provider_payload_invalid",
}
SHARED_CACHE_END_TOLERANCE_DAYS = 4


def security_history_input_fingerprint(
    portfolio: PortfolioRecord,
    holdings: list[Holding],
    config: SecurityHistoryConfig,
) -> str:
    payload = {
        "portfolio_id": portfolio.id,
        "revision_number": portfolio.revision_number,
        "snapshot_date": portfolio.snapshot_date.isoformat(),
        "provider": config.provider,
        "lookback_years": config.lookback_years,
        "symbols": [holding.symbol for holding in eligible_security_holdings(holdings)],
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def initial_security_history_progress(
    holdings: list[Holding],
) -> SecurityHistoryJobProgress:
    return SecurityHistoryJobProgress(total_symbols=len(eligible_security_holdings(holdings)))


def _checkpoint(
    progress: SecurityHistoryJobProgress,
    symbol: str,
    *,
    result: str,
) -> SecurityHistoryJobProgress:
    if symbol in progress.processed_symbol_ids:
        return progress.model_copy(update={"active_symbol": None})
    updates: dict[str, object] = {
        "processed_symbol_ids": [*progress.processed_symbol_ids, symbol],
        "active_symbol": None,
    }
    if result == "cached":
        updates["cached_symbols"] = progress.cached_symbols + 1
        updates["completed_symbols"] = progress.completed_symbols + 1
    elif result == "fetched":
        updates["fetched_symbols"] = progress.fetched_symbols + 1
        updates["completed_symbols"] = progress.completed_symbols + 1
    elif result == "failed":
        updates["failed_symbols"] = progress.failed_symbols + 1
    else:
        raise ValueError("Unknown security-history checkpoint result")
    return progress.model_copy(update=updates)


def _security_cache_covers(
    repository: PortfolioRepository,
    job: SecurityHistoryJob,
    symbol: str,
    *,
    cache_ttl_hours: int,
    now: datetime,
) -> bool:
    metadata = repository.get_security_price_sync_metadata(symbol, job.provider)
    return bool(
        metadata
        and metadata["status"] == "succeeded"
        and metadata["requested_start"] <= job.requested_start
        and metadata["requested_end"] >= job.requested_end
        and now - metadata["fetched_at"] <= timedelta(hours=cache_ttl_hours)
    )


def _reuse_shared_adjusted_close_cache(
    repository: PortfolioRepository,
    job: SecurityHistoryJob,
    symbol: str,
    *,
    cache_ttl_hours: int,
    now: datetime,
) -> bool:
    metadata = repository.get_market_price_cache_metadata(symbol, job.provider)
    if not (
        metadata
        and metadata["start_date"] <= job.requested_start
        and metadata["end_date"]
        >= job.requested_end - timedelta(days=SHARED_CACHE_END_TOLERANCE_DAYS)
        and now - metadata["fetched_at"] <= timedelta(hours=cache_ttl_hours)
    ):
        return False
    points = repository.get_market_prices(
        symbol,
        job.provider,
        job.requested_start,
        job.requested_end,
    )
    if not points:
        return False
    source_symbol = provider_symbol(symbol)
    repository.upsert_security_prices(symbol, source_symbol, job.provider, points)
    repository.record_security_price_sync(
        symbol,
        source_symbol,
        job.provider,
        job.requested_start,
        job.requested_end,
        "succeeded",
    )
    return True


def project_security_history_cache_progress(
    repository: PortfolioRepository,
    job: SecurityHistoryJob,
    holdings: list[Holding],
    *,
    config: SecurityHistoryConfig,
    now: datetime | None = None,
) -> SecurityHistoryJobProgress:
    """Project reusable ranges without writing cache state or contacting the provider."""

    observed_at = now or datetime.now(UTC)
    progress = job.progress
    processed = set(progress.processed_symbol_ids)
    newly_cached: list[str] = []
    for holding in eligible_security_holdings(holdings):
        symbol = holding.symbol.upper()
        if symbol in processed:
            continue
        shared = repository.get_market_price_cache_metadata(symbol, job.provider)
        shared_covers = bool(
            shared
            and shared["start_date"] <= job.requested_start
            and shared["end_date"]
            >= job.requested_end - timedelta(days=SHARED_CACHE_END_TOLERANCE_DAYS)
            and observed_at - shared["fetched_at"] <= timedelta(hours=config.cache_ttl_hours)
        )
        if (
            _security_cache_covers(
                repository,
                job,
                symbol,
                cache_ttl_hours=config.cache_ttl_hours,
                now=observed_at,
            )
            or shared_covers
        ):
            newly_cached.append(symbol)
    if not newly_cached:
        return progress
    return progress.model_copy(
        update={
            "completed_symbols": progress.completed_symbols + len(newly_cached),
            "cached_symbols": progress.cached_symbols + len(newly_cached),
            "processed_symbol_ids": [*progress.processed_symbol_ids, *newly_cached],
        }
    )


def _retry_at(
    error: MarketDataProviderError,
    quota: TiingoQuotaCoordinator | None,
) -> datetime:
    if error.retry_at is not None:
        return error.retry_at
    if quota is not None:
        snapshot = quota.capacity_snapshot()
        return max(
            snapshot.blocked_until or snapshot.observed_at,
            snapshot.next_hourly_reset_at,
        )
    return next_hourly_retry_at()


def run_security_history_job(
    repository: PortfolioRepository,
    job_id: str,
    provider: AdjustedCloseProvider,
    *,
    config: SecurityHistoryConfig,
    quota: TiingoQuotaCoordinator | None = None,
    claim_at: datetime | None = None,
) -> SecurityHistoryJob | None:
    job = repository.get_security_history_job(job_id)
    if job is None:
        return None
    worker_token = repository.claim_security_history_job(job_id, now=claim_at)
    if worker_token is None:
        return repository.get_security_history_job(job_id)
    job = repository.get_security_history_job(job_id)
    if job is None:
        return None
    portfolio = repository.get_portfolio(job.portfolio_id)
    holdings = repository.get_holdings(job.portfolio_id)
    if portfolio is None or security_history_input_fingerprint(portfolio, holdings, config) != (
        job.input_fingerprint
    ):
        try:
            return repository.finish_security_history_job(
                job_id,
                job.progress,
                status="failed",
                worker_token=worker_token,
                issue_code="portfolio_snapshot_changed",
                issue_detail=(
                    "Portfolio data changed before security-history preparation completed."
                ),
            )
        except SecurityHistoryJobTransitionError:
            return None

    progress = job.progress.model_copy(update={"active_symbol": None})
    eligible = eligible_security_holdings(holdings)
    requests = 0
    for holding in eligible:
        symbol = holding.symbol.upper()
        if symbol in progress.processed_symbol_ids:
            continue
        now = datetime.now(UTC)
        try:
            reusable = _security_cache_covers(
                repository,
                job,
                symbol,
                cache_ttl_hours=config.cache_ttl_hours,
                now=now,
            ) or _reuse_shared_adjusted_close_cache(
                repository,
                job,
                symbol,
                cache_ttl_hours=config.cache_ttl_hours,
                now=now,
            )
        except ValueError:
            reusable = False
        if not reusable:
            continue
        progress = _checkpoint(progress, symbol, result="cached")
        try:
            repository.set_security_history_job_progress(
                job_id,
                progress,
                worker_token=worker_token,
            )
        except SecurityHistoryJobTransitionError:
            return None

    for holding in eligible:
        symbol = holding.symbol.upper()
        if symbol in progress.processed_symbol_ids:
            continue
        progress = progress.model_copy(update={"active_symbol": symbol})
        try:
            repository.set_security_history_job_progress(
                job_id,
                progress,
                worker_token=worker_token,
            )
            if requests >= config.max_requests_per_sync:
                retry_at = (
                    quota.capacity_snapshot().next_hourly_reset_at
                    if quota is not None
                    else next_hourly_retry_at()
                )
                return repository.pause_security_history_job(
                    job_id,
                    progress.model_copy(update={"active_symbol": None}),
                    issue_code="local_request_budget_reached",
                    issue_detail=(
                        "Market-data preparation reached its conservative request budget and "
                        "will resume automatically."
                    ),
                    retry_at=retry_at,
                    worker_token=worker_token,
                )
            requests += 1
            source_symbol = provider_symbol(symbol)
            points: list[BenchmarkPricePoint] = provider.fetch_adjusted_closes(
                source_symbol,
                job.requested_start,
                job.requested_end,
            )
            repository.upsert_security_prices(symbol, source_symbol, job.provider, points)
            repository.record_security_price_sync(
                symbol,
                source_symbol,
                job.provider,
                job.requested_start,
                job.requested_end,
                "succeeded",
            )
            progress = _checkpoint(progress, symbol, result="fetched")
            repository.set_security_history_job_progress(
                job_id,
                progress,
                worker_token=worker_token,
            )
        except MarketDataProviderError as error:
            if error.code == "provider_rate_limited":
                return repository.pause_security_history_job(
                    job_id,
                    progress.model_copy(update={"active_symbol": None}),
                    issue_code=error.code,
                    issue_detail=(
                        "Market-data capacity is temporarily unavailable; preparation will "
                        "resume automatically."
                    ),
                    retry_at=_retry_at(error, quota),
                    worker_token=worker_token,
                )
            if error.code in FATAL_PROVIDER_CODES:
                status = "blocked" if error.code == "provider_auth_failed" else "failed"
                return repository.finish_security_history_job(
                    job_id,
                    progress.model_copy(update={"active_symbol": None}),
                    status=status,
                    worker_token=worker_token,
                    issue_code=error.code,
                    issue_detail=error.detail,
                )
            repository.record_security_price_sync(
                symbol,
                provider_symbol(symbol),
                job.provider,
                job.requested_start,
                job.requested_end,
                "failed",
                error.code,
            )
            progress = _checkpoint(progress, symbol, result="failed")
            repository.set_security_history_job_progress(
                job_id,
                progress,
                worker_token=worker_token,
            )
        except (SecurityHistoryJobTransitionError, KeyError):
            return None
        except ValueError:
            repository.record_security_price_sync(
                symbol,
                symbol,
                job.provider,
                job.requested_start,
                job.requested_end,
                "failed",
                "symbol_invalid",
            )
            progress = _checkpoint(progress, symbol, result="failed")
            try:
                repository.set_security_history_job_progress(
                    job_id,
                    progress,
                    worker_token=worker_token,
                )
            except SecurityHistoryJobTransitionError:
                return None

    issue_code = "some_symbols_unavailable" if progress.failed_symbols else None
    issue_detail = (
        f"{progress.failed_symbols} securities were unavailable from the configured source."
        if progress.failed_symbols
        else None
    )
    try:
        return repository.finish_security_history_job(
            job_id,
            progress.model_copy(update={"active_symbol": None}),
            status="ready",
            worker_token=worker_token,
            issue_code=issue_code,
            issue_detail=issue_detail,
        )
    except SecurityHistoryJobTransitionError:
        return None
