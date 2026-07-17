from datetime import date, datetime
from math import isfinite
from typing import Protocol
from urllib.parse import quote

import httpx
from portfolio_analyst.types import BenchmarkPricePoint

from app.market_data.quota import (
    ProviderQuotaDeferred,
    ProviderRequestGate,
    next_hourly_retry_at,
)


class AdjustedCloseProvider(Protocol):
    provider_name: str

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]: ...


class MarketDataProviderError(RuntimeError):
    def __init__(
        self,
        code: str,
        detail: str,
        *,
        retry_at: datetime | None = None,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.retry_at = retry_at


class TiingoAdjustedCloseProvider:
    provider_name = "tiingo"

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.tiingo.com",
        client: httpx.Client | None = None,
        timeout_seconds: float = 20.0,
        request_gate: ProviderRequestGate | None = None,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Market-data API key is required")
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._client = client
        self._timeout_seconds = timeout_seconds
        self._request_gate = request_gate

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        if end_date < start_date:
            raise ValueError("Price-history end date must not precede the start date")
        path = f"/tiingo/daily/{quote(symbol, safe='')}/prices"
        request = {
            "method": "GET",
            "url": f"{self._base_url}{path}",
            "headers": {
                "Authorization": f"Token {self._api_key}",
                "Accept": "application/json",
            },
            "params": {
                "startDate": start_date.isoformat(),
                "endDate": end_date.isoformat(),
                "format": "json",
                "resampleFreq": "daily",
            },
            "timeout": self._timeout_seconds,
        }
        if self._request_gate is not None:
            try:
                self._request_gate.acquire("adjusted_close")
            except ProviderQuotaDeferred as exc:
                raise MarketDataProviderError(
                    "provider_rate_limited",
                    "Market-data request capacity is reserved until the next quota window.",
                    retry_at=exc.retry_at,
                ) from exc
        try:
            if self._client is None:
                with httpx.Client(follow_redirects=False) as client:
                    response = client.request(**request)
            else:
                response = self._client.request(**request)
        except httpx.TimeoutException as exc:
            raise MarketDataProviderError(
                "provider_timeout",
                "The market-data source did not respond before the price-history timeout.",
            ) from exc
        except httpx.HTTPError as exc:
            raise MarketDataProviderError(
                "provider_transport_failed",
                "Market-data transport failed.",
            ) from exc

        if response.status_code in {401, 403}:
            raise MarketDataProviderError(
                "provider_auth_failed",
                "The market-data source rejected the configured credentials.",
            )
        if response.status_code == 404:
            raise MarketDataProviderError(
                "market_symbol_not_found",
                "The market-data source does not provide the requested symbol.",
            )
        if response.status_code == 429:
            retry_at = (
                self._request_gate.defer(response.headers)
                if self._request_gate is not None
                else next_hourly_retry_at()
            )
            raise MarketDataProviderError(
                "provider_rate_limited",
                "The market-data source rate-limited the price-history refresh.",
                retry_at=retry_at,
            )
        if response.status_code >= 400:
            raise MarketDataProviderError(
                "provider_http_failed",
                f"Price-history refresh failed with HTTP {response.status_code}.",
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise MarketDataProviderError(
                "provider_payload_invalid",
                "The market-data source returned malformed price-history data.",
            ) from exc
        return self._parse_prices(payload)

    @staticmethod
    def _parse_prices(payload: object) -> list[BenchmarkPricePoint]:
        if not isinstance(payload, list) or not payload:
            raise MarketDataProviderError(
                "provider_payload_empty",
                "The market-data source returned no adjusted-close observations.",
            )

        points: list[BenchmarkPricePoint] = []
        for row in payload:
            if not isinstance(row, dict):
                raise MarketDataProviderError(
                    "provider_payload_invalid",
                    "The market-data source returned an invalid price observation.",
                )
            raw_date = row.get("date")
            raw_close = row.get("adjClose")
            if not isinstance(raw_date, str) or isinstance(raw_close, bool):
                raise MarketDataProviderError(
                    "provider_payload_invalid",
                    "Price observations require date and adjusted-close fields.",
                )
            try:
                price_date = date.fromisoformat(raw_date[:10])
                adjusted_close = float(raw_close)
            except (TypeError, ValueError) as exc:
                raise MarketDataProviderError(
                    "provider_payload_invalid",
                    "The market-data source returned an invalid price date or adjusted close.",
                ) from exc
            if not isfinite(adjusted_close) or adjusted_close <= 0:
                raise MarketDataProviderError(
                    "provider_payload_invalid",
                    "The market-data source returned a non-positive adjusted close.",
                )
            points.append(
                BenchmarkPricePoint(
                    price_date=price_date,
                    adjusted_close=adjusted_close,
                )
            )

        points.sort(key=lambda point: point.price_date)
        if len({point.price_date for point in points}) != len(points):
            raise MarketDataProviderError(
                "provider_payload_invalid",
                "The market-data source returned duplicate price dates.",
            )
        return points


# Backward-compatible benchmark names while the provider now serves both benchmark and
# per-security adjusted-close histories.
BenchmarkPriceProvider = AdjustedCloseProvider
BenchmarkProviderError = MarketDataProviderError
TiingoBenchmarkProvider = TiingoAdjustedCloseProvider
