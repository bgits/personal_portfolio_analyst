import os
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from portfolio_analyst.types import Holding, SecurityPriceSeries
from pydantic import BaseModel

from app.market_data.quota import ProviderRequestGate
from app.market_data.tiingo import (
    AdjustedCloseProvider,
    MarketDataProviderError,
    TiingoAdjustedCloseProvider,
)
from app.repo import PortfolioRepository

TIINGO_SYMBOL_OVERRIDES = {"BRK.B": "BRK-B"}


def subtract_calendar_years(value: date, years: int) -> date:
    try:
        return value.replace(year=value.year - years)
    except ValueError:
        return value.replace(year=value.year - years, day=28)


@dataclass(frozen=True)
class SecurityHistoryConfig:
    provider: str = "tiingo"
    lookback_years: int = 5
    cache_ttl_hours: int = 12
    max_requests_per_sync: int = 45

    @classmethod
    def from_env(cls) -> "SecurityHistoryConfig":
        return cls(
            lookback_years=_integer_env("PORTFOLIO_SECURITY_HISTORY_LOOKBACK_YEARS", 5, 1, 10),
            cache_ttl_hours=_integer_env("PORTFOLIO_SECURITY_HISTORY_CACHE_TTL_HOURS", 12, 1, 168),
            max_requests_per_sync=_integer_env(
                "PORTFOLIO_SECURITY_HISTORY_MAX_REQUESTS_PER_SYNC", 45, 1, 250
            ),
        )


class SecurityHistorySyncResult(BaseModel):
    status: Literal["refreshed", "cached", "partial", "disabled", "no_assets", "failed"]
    provider: str
    requested_assets: int = 0
    refreshed_assets: int = 0
    cached_assets: int = 0
    failed_assets: int = 0
    deferred_assets: int = 0
    detail: str
    issue_code: str | None = None


def _integer_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def provider_symbol(symbol: str) -> str:
    normalized = symbol.strip().upper()
    if not re.fullmatch(r"[A-Z0-9.^_-]{1,24}", normalized):
        raise ValueError("Security symbol is not valid for the market-data adapter")
    return TIINGO_SYMBOL_OVERRIDES.get(normalized, normalized)


def security_history_provider_from_env(
    request_gate: ProviderRequestGate | None = None,
) -> TiingoAdjustedCloseProvider | None:
    api_key = os.environ.get("TIINGO_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get("TIINGO_BASE_URL", "https://api.tiingo.com").strip()
    return TiingoAdjustedCloseProvider(api_key, base_url=base_url, request_gate=request_gate)


def eligible_security_holdings(holdings: list[Holding]) -> list[Holding]:
    by_symbol: dict[str, Holding] = {}
    for holding in holdings:
        if (
            not holding.supported
            or holding.market_value <= 0
            or holding.security_type.strip().casefold() == "cash"
        ):
            continue
        prior = by_symbol.get(holding.symbol)
        if prior is None or holding.market_value > prior.market_value:
            by_symbol[holding.symbol] = holding
    return sorted(by_symbol.values(), key=lambda item: item.market_value, reverse=True)


@dataclass(frozen=True)
class _SymbolRef:
    symbol: str


def sync_security_history_cache(
    repository: PortfolioRepository,
    config: SecurityHistoryConfig,
    holdings: list[Holding],
    snapshot_date: date,
    *,
    provider: AdjustedCloseProvider | None = None,
    force: bool = False,
    retry_failures: bool = False,
) -> SecurityHistorySyncResult:
    eligible = eligible_security_holdings(holdings)
    if not eligible:
        return SecurityHistorySyncResult(
            status="no_assets",
            provider=config.provider,
            detail="No supported positive-value non-cash securities require price history.",
        )

    active_provider = provider or security_history_provider_from_env()
    if active_provider is None:
        return SecurityHistorySyncResult(
            status="disabled",
            provider=config.provider,
            requested_assets=len(eligible),
            detail="The market-data source is not configured.",
            issue_code="provider_not_configured",
        )

    requested_start = subtract_calendar_years(snapshot_date, config.lookback_years)
    return sync_symbol_history_cache(
        repository,
        config,
        [holding.symbol for holding in eligible],
        requested_start,
        snapshot_date,
        provider=active_provider,
        force=force,
        retry_failures=retry_failures,
    )


def sync_symbol_history_cache(
    repository: PortfolioRepository,
    config: SecurityHistoryConfig,
    symbols: list[str],
    requested_start: date,
    snapshot_date: date,
    *,
    provider: AdjustedCloseProvider,
    force: bool = False,
    retry_failures: bool = False,
) -> SecurityHistorySyncResult:
    """Synchronize adjusted closes for explicit symbols over an explicit window."""

    active_provider = provider
    eligible = list(dict.fromkeys(symbols))
    refreshed = 0
    cached = 0
    failed = 0
    requests = 0
    rate_limited = False
    for symbol in eligible:
        holding = _SymbolRef(symbol)
        metadata = repository.get_security_price_sync_metadata(holding.symbol, config.provider)
        fresh = bool(
            metadata
            and datetime.now(UTC) - metadata["fetched_at"]
            <= timedelta(hours=config.cache_ttl_hours)
        )
        covers = bool(
            metadata
            and metadata["status"] == "succeeded"
            and metadata["requested_start"] <= requested_start
            and metadata["requested_end"] >= snapshot_date
        )
        if not force and fresh and covers:
            cached += 1
            continue
        if (
            not force
            and not retry_failures
            and fresh
            and metadata
            and metadata["status"] == "failed"
        ):
            failed += 1
            continue
        if requests >= config.max_requests_per_sync or rate_limited:
            continue
        requests += 1
        source_symbol = holding.symbol
        try:
            source_symbol = provider_symbol(holding.symbol)
            points = active_provider.fetch_adjusted_closes(
                source_symbol,
                requested_start,
                snapshot_date,
            )
            repository.upsert_security_prices(
                holding.symbol,
                source_symbol,
                config.provider,
                points,
            )
            repository.record_security_price_sync(
                holding.symbol,
                source_symbol,
                config.provider,
                requested_start,
                snapshot_date,
                "succeeded",
            )
            refreshed += 1
        except (MarketDataProviderError, ValueError) as exc:
            issue_code = exc.code if isinstance(exc, MarketDataProviderError) else "symbol_invalid"
            repository.record_security_price_sync(
                holding.symbol,
                source_symbol,
                config.provider,
                requested_start,
                snapshot_date,
                "failed",
                issue_code,
            )
            failed += 1
            rate_limited = issue_code == "provider_rate_limited"

    deferred = len(eligible) - refreshed - cached - failed
    if failed == len(eligible):
        status = "failed"
    elif failed or deferred:
        status = "partial"
    elif refreshed:
        status = "refreshed"
    else:
        status = "cached"
    return SecurityHistorySyncResult(
        status=status,
        provider=config.provider,
        requested_assets=len(eligible),
        refreshed_assets=refreshed,
        cached_assets=cached,
        failed_assets=failed,
        deferred_assets=deferred,
        detail=(
            "Security adjusted-close cache synchronization completed within the configured "
            "sequential request budget."
        ),
        issue_code="provider_rate_limited" if rate_limited else None,
    )


def load_cached_security_history(
    repository: PortfolioRepository,
    config: SecurityHistoryConfig,
    holdings: list[Holding],
    snapshot_date: date,
) -> list[SecurityPriceSeries]:
    symbols = [holding.symbol for holding in eligible_security_holdings(holdings)]
    return repository.get_security_price_series(
        symbols,
        config.provider,
        subtract_calendar_years(snapshot_date, config.lookback_years),
        snapshot_date,
    )
