from datetime import date
from math import isfinite
from typing import Protocol
from urllib.parse import quote

import httpx
from portfolio_analyst.types import BenchmarkPricePoint


class BenchmarkPriceProvider(Protocol):
    provider_name: str

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]: ...


class BenchmarkProviderError(RuntimeError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


class TiingoBenchmarkProvider:
    provider_name = "tiingo"

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.tiingo.com",
        client: httpx.Client | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        if not api_key.strip():
            raise ValueError("Tiingo API key is required")
        self._api_key = api_key.strip()
        self._base_url = base_url.rstrip("/")
        self._client = client
        self._timeout_seconds = timeout_seconds

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        if end_date < start_date:
            raise ValueError("Benchmark end date must not precede the start date")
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
        try:
            if self._client is None:
                with httpx.Client(follow_redirects=False) as client:
                    response = client.request(**request)
            else:
                response = self._client.request(**request)
        except httpx.TimeoutException as exc:
            raise BenchmarkProviderError(
                "provider_timeout",
                "Tiingo did not respond before the benchmark request timeout.",
            ) from exc
        except httpx.HTTPError as exc:
            raise BenchmarkProviderError(
                "provider_transport_failed",
                "Tiingo benchmark transport failed.",
            ) from exc

        if response.status_code in {401, 403}:
            raise BenchmarkProviderError(
                "provider_auth_failed",
                "Tiingo rejected the configured API credentials.",
            )
        if response.status_code == 404:
            raise BenchmarkProviderError(
                "benchmark_symbol_not_found",
                "Tiingo does not provide the configured benchmark symbol.",
            )
        if response.status_code == 429:
            raise BenchmarkProviderError(
                "provider_rate_limited",
                "Tiingo rate-limited the benchmark refresh.",
            )
        if response.status_code >= 400:
            raise BenchmarkProviderError(
                "provider_http_failed",
                f"Tiingo benchmark refresh failed with HTTP {response.status_code}.",
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise BenchmarkProviderError(
                "provider_payload_invalid",
                "Tiingo returned malformed benchmark JSON.",
            ) from exc
        return self._parse_prices(payload)

    @staticmethod
    def _parse_prices(payload: object) -> list[BenchmarkPricePoint]:
        if not isinstance(payload, list) or not payload:
            raise BenchmarkProviderError(
                "provider_payload_empty",
                "Tiingo returned no benchmark price observations.",
            )

        points: list[BenchmarkPricePoint] = []
        for row in payload:
            if not isinstance(row, dict):
                raise BenchmarkProviderError(
                    "provider_payload_invalid",
                    "Tiingo returned an invalid benchmark observation.",
                )
            raw_date = row.get("date")
            raw_close = row.get("adjClose")
            if not isinstance(raw_date, str) or isinstance(raw_close, bool):
                raise BenchmarkProviderError(
                    "provider_payload_invalid",
                    "Tiingo benchmark observations require date and adjClose fields.",
                )
            try:
                price_date = date.fromisoformat(raw_date[:10])
                adjusted_close = float(raw_close)
            except (TypeError, ValueError) as exc:
                raise BenchmarkProviderError(
                    "provider_payload_invalid",
                    "Tiingo returned an invalid benchmark date or adjusted close.",
                ) from exc
            if not isfinite(adjusted_close) or adjusted_close <= 0:
                raise BenchmarkProviderError(
                    "provider_payload_invalid",
                    "Tiingo returned a non-positive benchmark adjusted close.",
                )
            points.append(
                BenchmarkPricePoint(
                    price_date=price_date,
                    adjusted_close=adjusted_close,
                )
            )

        points.sort(key=lambda point: point.price_date)
        if len({point.price_date for point in points}) != len(points):
            raise BenchmarkProviderError(
                "provider_payload_invalid",
                "Tiingo returned duplicate benchmark price dates.",
            )
        return points
