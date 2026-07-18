from __future__ import annotations

import csv
import io
import json
import os
import queue
import threading
import time
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from math import isfinite
from typing import Protocol
from urllib.parse import quote

import httpx
from portfolio_analyst.analysis.factor_public_sources import (
    MarketObservation,
    NormalizedFactorSignal,
    PublicFactorObservation,
    RawFactorSignal,
    UnavailableFactorSignal,
    calculate_direct_price_signals,
    calculate_returns_based_signals,
    normalize_portfolio_signals,
    unavailable_factor_signals,
)
from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorEstimate,
    FactorKey,
    FactorModelEvidence,
    FactorSourceReference,
    InstrumentKind,
    SecurityFactorProfile,
)

from app.factor_data.provider import (
    FactorProviderError,
    FactorProviderProgress,
    FactorProviderRequest,
)
from app.market_data.quota import (
    ProviderQuotaDeferred,
    ProviderRequestGate,
)
from app.repo import PortfolioRepository

TIINGO_SOURCE_LABEL = "End-of-day market data"
TIINGO_SOURCE_VERSION = "tiingo_eod_v1"
FRENCH_SOURCE_LABEL = "Kenneth R. French Data Library FF5 plus momentum"
POLICY_SOURCE_LABEL = "Public-source factor evidence policy"
POLICY_SOURCE_VERSION = "public_source_policy_v1"
PUBLIC_SOURCE_FORMULA_VERSION = "public_sources_portfolio_z_v1"
PUBLIC_SOURCE_MODEL_ID = "style_factor_proxy_v3"
PUBLIC_DATA_USER_AGENT = "personal-portfolio-analyst/0.1 local-research"

TIINGO_BASE_URL = "https://api.tiingo.com"
TIINGO_SUPPORTED_TICKERS_URL = "https://apimedia.tiingo.com/docs/tiingo/daily/supported_tickers.zip"
FRENCH_FIVE_FACTOR_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip"
)
FRENCH_MOMENTUM_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_daily_CSV.zip"
)

MAX_TIINGO_PRICE_BYTES = 8 * 1024 * 1024
MAX_TIINGO_UNIVERSE_BYTES = 2 * 1024 * 1024
MAX_FRENCH_ARCHIVE_BYTES = 2 * 1024 * 1024
MAX_ARCHIVE_MEMBER_BYTES = 8 * 1024 * 1024
PUBLIC_SOURCE_TIMEOUT_SECONDS = 20.0
PUBLIC_SOURCE_DEADLINE_SECONDS = 90.0
# One request per holding now covers both factor-return estimation and the default five-year
# historical-risk range. Consumers still apply their own minimum-history and exact-date gates.
PRICE_LOOKBACK_DAYS = 5 * 366
FACTOR_PRICE_CACHE_TTL_HOURS = 12
FACTOR_PRICE_CORRECTION_WINDOW_DAYS = 10
FACTOR_PRICE_END_TOLERANCE_DAYS = 4


@dataclass(frozen=True)
class TiingoAsset:
    symbol: str
    instrument_kind: InstrumentKind
    start_date: date | None
    end_date: date | None


@dataclass(frozen=True)
class PublicFactorDataset:
    points: list[PublicFactorObservation]
    source_version: str
    as_of_date: date
    retrieved_at: datetime


class FactorPriceSource(Protocol):
    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketObservation]: ...


class FactorReturnSource(Protocol):
    def fetch_daily_factors(self) -> PublicFactorDataset: ...


class InstrumentUniverseSource(Protocol):
    def fetch_instruments(self, as_of_date: date) -> dict[str, TiingoAsset]: ...


def _bounded_response(
    client: httpx.Client,
    *,
    method: str,
    url: str,
    headers: dict[str, str],
    params: dict[str, str] | None,
    timeout_seconds: float,
    max_response_bytes: int,
    source_name: str,
) -> tuple[bytes, httpx.Headers]:
    try:
        with client.stream(
            method,
            url,
            headers=headers,
            params=params,
            timeout=timeout_seconds,
            follow_redirects=False,
        ) as response:
            if 300 <= response.status_code < 400:
                raise FactorProviderError(
                    "source_redirect_rejected",
                    f"{source_name} returned a redirect, which is not followed.",
                )
            if response.status_code in {401, 403}:
                raise FactorProviderError(
                    "provider_auth_failed",
                    f"{source_name} rejected the configured backend credentials.",
                    blocked=True,
                )
            if response.status_code == 404:
                raise FactorProviderError(
                    "source_not_found",
                    f"{source_name} does not provide the requested evidence.",
                )
            if response.status_code == 429:
                raise FactorProviderError(
                    "provider_rate_limited",
                    f"{source_name} rate-limited factor compilation.",
                    retryable=True,
                )
            if response.status_code >= 400:
                raise FactorProviderError(
                    "source_http_failed",
                    f"{source_name} returned HTTP {response.status_code}.",
                    retryable=response.status_code >= 500,
                )
            content_length = response.headers.get("content-length")
            if content_length:
                try:
                    declared_size = int(content_length)
                except ValueError:
                    declared_size = 0
                if declared_size > max_response_bytes:
                    raise FactorProviderError(
                        "source_response_too_large",
                        f"{source_name} exceeded the factor-source response limit.",
                    )
            content = bytearray()
            for chunk in response.iter_bytes():
                content.extend(chunk)
                if len(content) > max_response_bytes:
                    raise FactorProviderError(
                        "source_response_too_large",
                        f"{source_name} exceeded the factor-source response limit.",
                    )
            return bytes(content), response.headers
    except httpx.TimeoutException as exc:
        raise FactorProviderError(
            "provider_timeout",
            f"{source_name} did not respond before the request timeout.",
            retryable=True,
        ) from exc
    except httpx.HTTPError as exc:
        raise FactorProviderError(
            "provider_transport_failed",
            f"{source_name} transport failed.",
            retryable=True,
        ) from exc


class TiingoFactorPriceSource:
    def __init__(
        self,
        api_key: str,
        *,
        client: httpx.Client,
        base_url: str = TIINGO_BASE_URL,
        timeout_seconds: float = PUBLIC_SOURCE_TIMEOUT_SECONDS,
        request_gate: ProviderRequestGate | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Market-data API key is required")
        self._api_key = api_key.strip()
        self._client = client
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._request_gate = request_gate

    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketObservation]:
        if end_date < start_date:
            raise ValueError("Factor price end date must not precede the start date")
        if self._request_gate is not None:
            try:
                self._request_gate.acquire("factor_price")
            except ProviderQuotaDeferred as exc:
                raise FactorProviderError(
                    "provider_rate_limited",
                    f"Market-data request capacity is reserved until {exc.retry_at.isoformat()}.",
                    retryable=True,
                    retry_at=exc.retry_at,
                ) from exc
        try:
            content, _ = _bounded_response(
                self._client,
                method="GET",
                url=f"{self._base_url}/tiingo/daily/{quote(symbol, safe='')}/prices",
                headers={
                    "Authorization": f"Token {self._api_key}",
                    "Accept": "application/json",
                },
                params={
                    "startDate": start_date.isoformat(),
                    "endDate": end_date.isoformat(),
                    "format": "json",
                    "resampleFreq": "daily",
                },
                timeout_seconds=self._timeout_seconds,
                max_response_bytes=MAX_TIINGO_PRICE_BYTES,
                source_name="Market-data source",
            )
        except FactorProviderError as exc:
            if exc.code == "provider_rate_limited" and self._request_gate is not None:
                retry_at = self._request_gate.defer()
                raise FactorProviderError(
                    exc.code,
                    f"Tiingo request capacity is reserved until {retry_at.isoformat()}.",
                    retryable=True,
                    retry_at=retry_at,
                ) from exc
            raise
        try:
            payload = json.loads(content)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise FactorProviderError(
                "source_payload_invalid",
                "The market-data source returned malformed factor-price data.",
            ) from exc
        return self._parse_prices(payload)

    @staticmethod
    def _parse_prices(payload: object) -> list[MarketObservation]:
        if not isinstance(payload, list) or not payload:
            raise FactorProviderError(
                "source_payload_empty",
                "The market-data source returned no factor-price observations.",
            )
        points: list[MarketObservation] = []
        for row in payload:
            if not isinstance(row, dict):
                raise FactorProviderError(
                    "source_payload_invalid",
                    "The market-data source returned an invalid factor-price observation.",
                )
            try:
                raw_date = row["date"]
                if not isinstance(raw_date, str):
                    raise TypeError("date is not text")
                values = {
                    "close": float(row["close"]),
                    "adjusted_close": float(row["adjClose"]),
                    "volume": float(row["volume"]),
                    "dividend_cash": float(row.get("divCash", 0.0)),
                    "split_factor": float(row.get("splitFactor", 1.0)),
                }
                if any(isinstance(row.get(key), bool) for key in ("close", "adjClose", "volume")):
                    raise TypeError("boolean numeric field")
                point = MarketObservation(
                    observation_date=date.fromisoformat(raw_date[:10]),
                    **values,
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise FactorProviderError(
                    "source_payload_invalid",
                    "The market-data source returned an invalid factor-price field.",
                ) from exc
            points.append(point)
        points.sort(key=lambda point: point.observation_date)
        if len({point.observation_date for point in points}) != len(points):
            raise FactorProviderError(
                "source_payload_invalid",
                "The market-data source returned duplicate factor-price dates.",
            )
        return points


class CachedFactorPriceSource:
    def __init__(
        self,
        repository: PortfolioRepository,
        upstream: FactorPriceSource,
        *,
        provider: str = "tiingo",
        ttl_hours: int = FACTOR_PRICE_CACHE_TTL_HOURS,
        correction_window_days: int = FACTOR_PRICE_CORRECTION_WINDOW_DAYS,
        end_tolerance_days: int = FACTOR_PRICE_END_TOLERANCE_DAYS,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        pinned_symbols: frozenset[str] = frozenset(),
        on_price_ready: Callable[[str, bool], None] | None = None,
    ) -> None:
        self._repository = repository
        self._upstream = upstream
        self._provider = provider
        self._ttl_hours = ttl_hours
        self._correction_window_days = correction_window_days
        self._end_tolerance_days = end_tolerance_days
        self._clock = clock
        self._pinned_symbols = {symbol.upper() for symbol in pinned_symbols}
        self._on_price_ready = on_price_ready

    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketObservation]:
        metadata = self._repository.get_factor_market_price_cache_metadata(
            symbol,
            self._provider,
        )
        covers = bool(
            metadata
            and metadata["start_date"] <= start_date
            and metadata["end_date"] >= end_date - timedelta(days=self._end_tolerance_days)
        )
        fresh = bool(
            metadata
            and (
                symbol.upper() in self._pinned_symbols
                or self._clock() - metadata["fetched_at"] <= timedelta(hours=self._ttl_hours)
            )
        )
        fetched = False
        if not covers or not fresh:
            fetch_start = start_date
            if covers and self._correction_window_days:
                fetch_start = max(
                    start_date,
                    end_date - timedelta(days=self._correction_window_days),
                )
            points = self._upstream.fetch_daily_prices(symbol, fetch_start, end_date)
            self._repository.upsert_factor_market_prices(symbol, self._provider, points)
            fetched = True
        result = self._repository.get_factor_market_prices(
            symbol,
            self._provider,
            start_date,
            end_date,
        )
        if self._on_price_ready is not None:
            self._on_price_ready(symbol.upper(), not fetched)
        return result


class TiingoInstrumentUniverseSource:
    def __init__(
        self,
        *,
        client: httpx.Client,
        url: str = TIINGO_SUPPORTED_TICKERS_URL,
        timeout_seconds: float = PUBLIC_SOURCE_TIMEOUT_SECONDS,
    ) -> None:
        self._client = client
        self._url = url
        self._timeout_seconds = timeout_seconds

    def fetch_instruments(self, as_of_date: date) -> dict[str, TiingoAsset]:
        content, _ = _bounded_response(
            self._client,
            method="GET",
            url=self._url,
            headers={"Accept": "*/*", "User-Agent": PUBLIC_DATA_USER_AGENT},
            params=None,
            timeout_seconds=self._timeout_seconds,
            max_response_bytes=MAX_TIINGO_UNIVERSE_BYTES,
            source_name="Supported-ticker list",
        )
        rows = _zip_csv_rows(content, "Supported-ticker list")
        expected = {"ticker", "exchange", "assetType", "priceCurrency", "startDate", "endDate"}
        if not rows or not expected.issubset(rows[0]):
            raise FactorProviderError(
                "source_payload_invalid",
                "Supported-ticker data has an unexpected schema.",
            )
        return _preferred_tiingo_assets(rows, as_of_date)


def _tiingo_instrument_kind(asset_type: str | None) -> InstrumentKind:
    normalized = " ".join((asset_type or "").casefold().split())
    if normalized == "stock":
        return "equity"
    if normalized in {"etf", "fund", "mutual fund"}:
        return "fund"
    return "unknown"


def _active_tiingo_asset(row: dict[str, str], as_of_date: date) -> TiingoAsset | None:
    symbol = (row.get("ticker") or "").strip().upper()
    if not symbol:
        return None
    start = _optional_date(row.get("startDate"))
    end = _optional_date(row.get("endDate"))
    if start and start > as_of_date:
        return None
    if end and end < as_of_date - timedelta(days=4):
        return None
    return TiingoAsset(
        symbol=symbol,
        instrument_kind=_tiingo_instrument_kind(row.get("assetType")),
        start_date=start,
        end_date=end,
    )


def _preferred_tiingo_assets(
    rows: list[dict[str, str]],
    as_of_date: date,
) -> dict[str, TiingoAsset]:
    candidates: dict[str, list[TiingoAsset]] = {}
    for row in rows:
        asset = _active_tiingo_asset(row, as_of_date)
        if asset is not None:
            candidates.setdefault(asset.symbol, []).append(asset)
    return {
        symbol: max(
            assets,
            key=lambda asset: (
                asset.end_date or date.max,
                asset.start_date or date.min,
            ),
        )
        for symbol, assets in candidates.items()
    }


class FrenchFactorReturnSource:
    def __init__(
        self,
        *,
        client: httpx.Client,
        five_factor_url: str = FRENCH_FIVE_FACTOR_URL,
        momentum_url: str = FRENCH_MOMENTUM_URL,
        timeout_seconds: float = PUBLIC_SOURCE_TIMEOUT_SECONDS,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        deadline_check: Callable[[], None] | None = None,
    ) -> None:
        self._client = client
        self._five_factor_url = five_factor_url
        self._momentum_url = momentum_url
        self._timeout_seconds = timeout_seconds
        self._clock = clock
        self._deadline_check = deadline_check or (lambda: None)

    def fetch_daily_factors(self) -> PublicFactorDataset:
        self._deadline_check()
        five_content, _ = _bounded_response(
            self._client,
            method="GET",
            url=self._five_factor_url,
            headers={"Accept": "*/*", "User-Agent": PUBLIC_DATA_USER_AGENT},
            params=None,
            timeout_seconds=self._timeout_seconds,
            max_response_bytes=MAX_FRENCH_ARCHIVE_BYTES,
            source_name="Fama-French five-factor dataset",
        )
        self._deadline_check()
        momentum_content, _ = _bounded_response(
            self._client,
            method="GET",
            url=self._momentum_url,
            headers={"Accept": "*/*", "User-Agent": PUBLIC_DATA_USER_AGENT},
            params=None,
            timeout_seconds=self._timeout_seconds,
            max_response_bytes=MAX_FRENCH_ARCHIVE_BYTES,
            source_name="Fama-French momentum dataset",
        )
        self._deadline_check()
        five = self._parse_five_factor(five_content)
        momentum = self._parse_momentum(momentum_content)
        dates = sorted(set(five).intersection(momentum))
        if not dates:
            raise FactorProviderError(
                "source_payload_empty",
                "The public factor datasets have no aligned daily observations.",
            )
        points = [
            PublicFactorObservation(
                observation_date=observation_date,
                market_excess=five[observation_date][0],
                size=five[observation_date][1],
                value=five[observation_date][2],
                profitability=five[observation_date][3],
                investment=five[observation_date][4],
                risk_free=five[observation_date][5],
                momentum=momentum[observation_date],
            )
            for observation_date in dates
        ]
        latest = dates[-1]
        return PublicFactorDataset(
            points=points,
            source_version=f"ff5_momentum_through_{latest.strftime('%Y%m%d')}",
            as_of_date=latest,
            retrieved_at=self._clock(),
        )

    @staticmethod
    def _parse_five_factor(content: bytes) -> dict[date, tuple[float, ...]]:
        rows = _zip_csv_rows(content, "Fama-French five-factor dataset", raw_rows=True)
        output: dict[date, tuple[float, ...]] = {}
        for row in rows:
            if len(row) < 7 or not row[0].strip().isdigit() or len(row[0].strip()) != 8:
                continue
            observation_date = _compact_date(row[0])
            if observation_date in output:
                raise FactorProviderError(
                    "source_payload_invalid",
                    "The Fama-French five-factor dataset contains a duplicate date.",
                )
            values = tuple(_factor_percent(value) for value in row[1:7])
            output[observation_date] = values
        if not output:
            raise FactorProviderError(
                "source_payload_invalid",
                "The Fama-French five-factor dataset has no valid daily rows.",
            )
        return output

    @staticmethod
    def _parse_momentum(content: bytes) -> dict[date, float]:
        rows = _zip_csv_rows(content, "Fama-French momentum dataset", raw_rows=True)
        output: dict[date, float] = {}
        for row in rows:
            if len(row) < 2 or not row[0].strip().isdigit() or len(row[0].strip()) != 8:
                continue
            observation_date = _compact_date(row[0])
            if observation_date in output:
                raise FactorProviderError(
                    "source_payload_invalid",
                    "The Fama-French momentum dataset contains a duplicate date.",
                )
            output[observation_date] = _factor_percent(row[1])
        if not output:
            raise FactorProviderError(
                "source_payload_invalid",
                "The Fama-French momentum dataset has no valid daily rows.",
            )
        return output


class PublicSourceFactorEvidenceProvider:
    provider_name = "tiingo_french_public"

    def __init__(
        self,
        api_key: str,
        *,
        price_source: FactorPriceSource | None = None,
        return_source: FactorReturnSource | None = None,
        instrument_source: InstrumentUniverseSource | None = None,
        client: httpx.Client | None = None,
        tiingo_base_url: str = TIINGO_BASE_URL,
        deadline_seconds: float = PUBLIC_SOURCE_DEADLINE_SECONDS,
        max_workers: int = 4,
        monotonic: Callable[[], float] = time.monotonic,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        repository: PortfolioRepository | None = None,
        request_gate: ProviderRequestGate | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Market-data API key is required")
        if deadline_seconds <= 0 or not 1 <= max_workers <= 8:
            raise ValueError("Public-source deadline or worker count is invalid")
        self._api_key = api_key.strip()
        self._price_source = price_source
        self._return_source = return_source
        self._instrument_source = instrument_source
        self._client = client
        self._tiingo_base_url = tiingo_base_url
        self._deadline_seconds = deadline_seconds
        self._max_workers = max_workers
        self._monotonic = monotonic
        self._clock = clock
        self._repository = repository
        self._request_gate = request_gate

    def fetch_factor_model(
        self,
        request: FactorProviderRequest,
        progress: FactorProviderProgress | None = None,
    ) -> FactorModelEvidence:
        stream_deadline = self._monotonic() + self._deadline_seconds
        wall_deadline = time.monotonic() + self._deadline_seconds
        cancelled = threading.Event()
        results: queue.Queue[FactorModelEvidence | Exception] = queue.Queue(maxsize=1)

        def run_request() -> None:
            try:
                if self._client is not None:
                    result: FactorModelEvidence | Exception = self._fetch_with_client(
                        request,
                        self._client,
                        stream_deadline,
                        cancelled,
                        progress,
                    )
                else:
                    with httpx.Client(follow_redirects=False) as client:
                        result = self._fetch_with_client(
                            request,
                            client,
                            stream_deadline,
                            cancelled,
                            progress,
                        )
            except Exception as exc:  # The caller receives a sanitized mapped exception.
                result = exc
            if cancelled.is_set():
                return
            try:
                results.put_nowait(result)
            except queue.Full:
                return

        worker = threading.Thread(
            target=run_request,
            name="public-source-factor-request",
            daemon=True,
        )
        worker.start()
        try:
            result = results.get(timeout=max(0.0, wall_deadline - time.monotonic()))
        except queue.Empty as exc:
            cancelled.set()
            raise FactorProviderError(
                "public_source_deadline_exceeded",
                "Public-source factor compilation exceeded its overall deadline.",
                retryable=True,
            ) from exc
        if isinstance(result, Exception):
            raise result
        return result

    def _fetch_with_client(
        self,
        request: FactorProviderRequest,
        client: httpx.Client,
        deadline: float,
        cancelled: threading.Event,
        progress: FactorProviderProgress | None,
    ) -> FactorModelEvidence:
        self._check_deadline(deadline, cancelled)
        now = self._clock()
        if self._price_source is not None:
            price_source = self._price_source
        else:
            upstream_price_source = TiingoFactorPriceSource(
                self._api_key,
                client=client,
                base_url=self._tiingo_base_url,
                request_gate=self._request_gate,
            )
            price_source = (
                CachedFactorPriceSource(
                    self._repository,
                    upstream_price_source,
                    pinned_symbols=(progress.completed_symbols if progress else frozenset()),
                    on_price_ready=(progress.on_price_ready if progress else None),
                )
                if self._repository is not None
                else upstream_price_source
            )
        return_source = self._return_source or FrenchFactorReturnSource(
            client=client,
            clock=self._clock,
            deadline_check=lambda: self._check_deadline(deadline, cancelled),
        )
        instrument_source = self._instrument_source or TiingoInstrumentUniverseSource(client=client)
        instruments: dict[str, TiingoAsset] = {}
        try:
            instruments = instrument_source.fetch_instruments(request.as_of_date)
        except FactorProviderError:
            # Instrument classification is useful lineage but not analytical evidence.
            # Strict brokerage labels remain available as a conservative fallback.
            instruments = {}
        self._check_deadline(deadline, cancelled)

        factor_dataset: PublicFactorDataset | None
        try:
            factor_dataset = return_source.fetch_daily_factors()
        except FactorProviderError:
            # A source-specific failure does not erase independently supportable price evidence.
            factor_dataset = None

        self._check_deadline(deadline, cancelled)
        start_date = request.as_of_date - timedelta(days=PRICE_LOOKBACK_DAYS)
        try:
            benchmark_points = price_source.fetch_daily_prices(
                "SPY",
                start_date,
                request.as_of_date,
            )
        except FactorProviderError as exc:
            if exc.code in {"provider_auth_failed", "provider_rate_limited"}:
                raise
            benchmark_points = []
        self._check_deadline(deadline, cancelled)

        price_results = self._fetch_holding_prices(
            request,
            price_source,
            start_date,
            deadline,
            cancelled,
        )

        raw_by_symbol: dict[str, dict[FactorKey, RawFactorSignal]] = {}
        unavailable_by_symbol: dict[str, dict[FactorKey, UnavailableFactorSignal]] = {}
        for holding in request.holdings:
            symbol = holding.symbol.upper()
            result = price_results.get(symbol)
            if isinstance(result, list):
                security_points = result
                direct, direct_unavailable = calculate_direct_price_signals(
                    security_points,
                    benchmark_points,
                    request.as_of_date,
                    source_label=TIINGO_SOURCE_LABEL,
                    source_version=TIINGO_SOURCE_VERSION,
                )
            else:
                security_points = []
                reason_code = (
                    result.code if isinstance(result, FactorProviderError) else "source_missing"
                )
                direct = {}
                direct_unavailable = unavailable_factor_signals(
                    ["beta", "momentum", "residual_volatility", "liquidity", "dividend_yield"],
                    source_label=TIINGO_SOURCE_LABEL,
                    source_version=TIINGO_SOURCE_VERSION,
                    formula_version="tiingo_price_characteristic_v1",
                    reason_code=reason_code,
                    reason="Validated daily market evidence is unavailable for this symbol.",
                )

            if factor_dataset is not None and security_points:
                returns_based, returns_unavailable = calculate_returns_based_signals(
                    security_points,
                    factor_dataset.points,
                    request.as_of_date,
                    source_label=FRENCH_SOURCE_LABEL,
                    source_version=factor_dataset.source_version,
                )
            else:
                returns_based = {}
                returns_unavailable = unavailable_factor_signals(
                    ["beta", "size", "momentum", "residual_volatility", "value", "quality"],
                    source_label=POLICY_SOURCE_LABEL,
                    source_version=POLICY_SOURCE_VERSION,
                    formula_version="ff5_momentum_ols_v1",
                    reason_code="factor_return_source_unavailable",
                    reason="The versioned public factor-return regression could not be estimated.",
                )

            selected: dict[FactorKey, RawFactorSignal] = {}
            missing: dict[FactorKey, UnavailableFactorSignal] = {}
            for key in FACTOR_KEYS:
                if key in direct:
                    selected[key] = direct[key]
                elif key in returns_based:
                    selected[key] = returns_based[key]
                elif key in {"growth", "leverage"}:
                    missing[key] = UnavailableFactorSignal(
                        key=key,
                        source_label=POLICY_SOURCE_LABEL,
                        source_version=POLICY_SOURCE_VERSION,
                        formula_version="public_source_mapping_policy_v1",
                        reason_code="no_reliable_public_mapping",
                        reason=(
                            "No governed direct source or semantically reliable return-loading "
                            f"mapping is enabled for {key}."
                        ),
                    )
                elif key in returns_unavailable:
                    missing[key] = returns_unavailable[key]
                elif key in direct_unavailable:
                    missing[key] = direct_unavailable[key]
                else:
                    missing[key] = UnavailableFactorSignal(
                        key=key,
                        source_label=POLICY_SOURCE_LABEL,
                        source_version=POLICY_SOURCE_VERSION,
                        formula_version="public_source_mapping_policy_v1",
                        reason_code="source_evidence_unavailable",
                        reason="No qualifying public-source estimate is available.",
                    )
            raw_by_symbol[symbol] = selected
            unavailable_by_symbol[symbol] = missing

        normalized = normalize_portfolio_signals(raw_by_symbol)
        profiles: list[SecurityFactorProfile] = []
        estimate_pairs: set[tuple[str, str]] = set()
        for holding in request.holdings:
            symbol = holding.symbol.upper()
            estimates: list[FactorEstimate] = []
            for key in FACTOR_KEYS:
                signal = normalized.get(symbol, {}).get(key) or unavailable_by_symbol[symbol].get(
                    key
                )
                if isinstance(signal, NormalizedFactorSignal):
                    estimate = FactorEstimate(
                        key=key,
                        value=signal.value,
                        tier=signal.tier,
                        source_label=signal.source_label,
                        source_version=signal.source_version,
                        as_of_date=signal.as_of_date,
                        observation_start_date=signal.observation_start_date,
                        observation_end_date=signal.observation_end_date,
                        observation_count=signal.observation_count,
                        formula_version=signal.formula_version,
                    )
                elif isinstance(signal, UnavailableFactorSignal):
                    estimate = FactorEstimate(
                        key=key,
                        value=None,
                        tier="unavailable",
                        source_label=signal.source_label,
                        source_version=signal.source_version,
                        as_of_date=signal.as_of_date,
                        observation_start_date=signal.observation_start_date,
                        observation_end_date=signal.observation_end_date,
                        observation_count=signal.observation_count,
                        minimum_observation_count=signal.minimum_observation_count,
                        formula_version=signal.formula_version,
                        reason_code=signal.reason_code,
                        reason=signal.reason,
                    )
                else:
                    raise RuntimeError(f"Factor compiler omitted {symbol} {key}")
                estimates.append(estimate)
                estimate_pairs.add((estimate.source_label, estimate.source_version))

            asset = instruments.get(symbol)
            profiles.append(
                SecurityFactorProfile(
                    symbol=symbol,
                    name=holding.name,
                    profile_kind="holding",
                    instrument_kind=(
                        asset.instrument_kind
                        if asset and asset.instrument_kind != "unknown"
                        else _instrument_kind(holding.security_type)
                    ),
                    sector="Unclassified",
                    theme="Unclassified",
                    country="Unknown",
                    exposures=None,
                    factor_estimates=estimates,
                )
            )

        source_manifest: list[FactorSourceReference] = []
        for source_label, source_version in sorted(estimate_pairs):
            if source_label == TIINGO_SOURCE_LABEL:
                estimate_dates = [
                    estimate.as_of_date
                    for profile in profiles
                    for estimate in profile.factor_estimates
                    if estimate.source_label == source_label and estimate.as_of_date is not None
                ]
                source_as_of = max(estimate_dates) if estimate_dates else None
                retrieved_at = now
            elif source_label == FRENCH_SOURCE_LABEL and factor_dataset is not None:
                eligible_dates = [
                    point.observation_date
                    for point in factor_dataset.points
                    if point.observation_date <= request.as_of_date
                ]
                source_as_of = max(eligible_dates) if eligible_dates else None
                retrieved_at = factor_dataset.retrieved_at
            else:
                source_as_of = request.as_of_date
                retrieved_at = now
            source_manifest.append(
                FactorSourceReference(
                    source_label=source_label,
                    source_version=source_version,
                    as_of_date=source_as_of,
                    retrieved_at=retrieved_at,
                )
            )

        return FactorModelEvidence(
            model_id=PUBLIC_SOURCE_MODEL_ID,
            source_label="Public characteristics with factor-return fallback",
            as_of_date=request.as_of_date,
            benchmark="Current portfolio cross-section with SPY market reference",
            centering=(
                "Portfolio-relative robust z-scores within comparable covered current holdings"
            ),
            profiles=profiles,
            origin="compiled_provider",
            formula_version=PUBLIC_SOURCE_FORMULA_VERSION,
            generated_at=now,
            provider=self.provider_name,
            schema_version=2,
            source_manifest=source_manifest,
        )

    def _fetch_holding_prices(
        self,
        request: FactorProviderRequest,
        price_source: FactorPriceSource,
        start_date: date,
        deadline: float,
        cancelled: threading.Event,
    ) -> dict[str, list[MarketObservation] | FactorProviderError]:
        holdings = iter(request.holdings)
        worker_count = min(self._max_workers, len(request.holdings))
        completed: queue.Queue[
            tuple[str, list[MarketObservation] | FactorProviderError | Exception]
        ] = queue.Queue(maxsize=worker_count)
        active = 0

        def launch_next() -> bool:
            nonlocal active
            self._check_deadline(deadline, cancelled)
            try:
                holding = next(holdings)
            except StopIteration:
                return False
            symbol = holding.symbol.upper()

            def fetch() -> None:
                if cancelled.is_set():
                    return
                try:
                    result: list[MarketObservation] | FactorProviderError | Exception = (
                        price_source.fetch_daily_prices(
                            holding.symbol,
                            start_date,
                            request.as_of_date,
                        )
                    )
                except Exception as exc:  # Unexpected failures retain terminal semantics.
                    result = exc
                try:
                    completed.put_nowait((symbol, result))
                except queue.Full:
                    return

            threading.Thread(
                target=fetch,
                name=f"factor-price-{symbol}",
                daemon=True,
            ).start()
            active += 1
            return True

        for _ in range(worker_count):
            if not launch_next():
                break

        price_results: dict[str, list[MarketObservation] | FactorProviderError] = {}
        while active:
            self._check_deadline(deadline, cancelled)
            try:
                symbol, result = completed.get(timeout=0.05)
            except queue.Empty:
                continue
            active -= 1
            if isinstance(result, FactorProviderError):
                if result.code in {"provider_auth_failed", "provider_rate_limited"}:
                    raise result
                price_results[symbol] = result
            elif isinstance(result, Exception):
                raise result
            else:
                price_results[symbol] = result
            self._check_deadline(deadline, cancelled)
            launch_next()
        return price_results

    def _check_deadline(self, deadline: float, cancelled: threading.Event) -> None:
        if cancelled.is_set() or self._monotonic() >= deadline:
            raise FactorProviderError(
                "public_source_deadline_exceeded",
                "Public-source factor compilation exceeded its overall deadline.",
                retryable=True,
            )


def public_source_factor_provider_from_env(
    repository: PortfolioRepository | None = None,
    request_gate: ProviderRequestGate | None = None,
) -> PublicSourceFactorEvidenceProvider | None:
    api_key = os.environ.get("TIINGO_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get("TIINGO_BASE_URL", TIINGO_BASE_URL).strip()
    return PublicSourceFactorEvidenceProvider(
        api_key,
        tiingo_base_url=base_url,
        repository=repository,
        request_gate=request_gate,
    )


def _instrument_kind(security_type: str) -> InstrumentKind:
    normalized = " ".join(security_type.casefold().split())
    if normalized in {"stock", "equity", "common stock"}:
        return "equity"
    if normalized in {"etf", "mutual fund", "fund"}:
        return "fund"
    if normalized in {"cash", "money market"}:
        return "cash"
    if normalized in {"bond", "fixed income", "fixed_income"}:
        return "fixed_income"
    if normalized in {"option", "derivative"}:
        return "derivative"
    return "unknown"


def _zip_csv_rows(
    content: bytes,
    source_name: str,
    *,
    raw_rows: bool = False,
) -> list[dict[str, str]] | list[list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = [item for item in archive.infolist() if not item.is_dir()]
            if len(members) != 1 or members[0].file_size > MAX_ARCHIVE_MEMBER_BYTES:
                raise FactorProviderError(
                    "source_payload_invalid",
                    f"{source_name} archive has an invalid member layout.",
                )
            text = archive.read(members[0]).decode("utf-8-sig")
    except (zipfile.BadZipFile, UnicodeDecodeError, RuntimeError) as exc:
        raise FactorProviderError(
            "source_payload_invalid",
            f"{source_name} returned an invalid archive.",
        ) from exc
    if raw_rows:
        return list(csv.reader(io.StringIO(text)))
    return list(csv.DictReader(io.StringIO(text)))


def _optional_date(value: str | None) -> date | None:
    if not value or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError as exc:
        raise FactorProviderError(
            "source_payload_invalid",
            "Supported-ticker data contains an invalid date.",
        ) from exc


def _compact_date(value: str) -> date:
    normalized = value.strip()
    try:
        return date(int(normalized[:4]), int(normalized[4:6]), int(normalized[6:8]))
    except (TypeError, ValueError) as exc:
        raise FactorProviderError(
            "source_payload_invalid",
            "The public factor dataset contains an invalid date.",
        ) from exc


def _factor_percent(value: str) -> float:
    try:
        raw = float(value.strip())
    except ValueError as exc:
        raise FactorProviderError(
            "source_payload_invalid",
            "The public factor dataset contains an invalid value.",
        ) from exc
    if not isfinite(raw) or raw <= -99.0:
        raise FactorProviderError(
            "source_payload_invalid",
            "The public factor dataset contains a missing or non-finite value.",
        )
    return raw / 100.0
