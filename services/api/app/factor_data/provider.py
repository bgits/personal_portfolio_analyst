import json
import os
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol
from urllib.parse import urlparse

import httpx
from portfolio_analyst.types import FactorModelEvidence, Holding
from pydantic import BaseModel, Field, ValidationError

MAX_FACTOR_PROVIDER_RESPONSE_BYTES = 2 * 1024 * 1024
FACTOR_PROVIDER_TIMEOUT_SECONDS = 30.0
FACTOR_PROVIDER_OVERALL_DEADLINE_SECONDS = 30.0
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class FactorProviderHolding(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)
    security_type: str = Field(min_length=1, max_length=100)


class FactorProviderRequest(BaseModel):
    as_of_date: date
    holdings: list[FactorProviderHolding] = Field(min_length=1, max_length=250)

    @classmethod
    def from_holdings(cls, as_of_date: date, holdings: list[Holding]) -> "FactorProviderRequest":
        return cls(
            as_of_date=as_of_date,
            holdings=[
                FactorProviderHolding(
                    symbol=holding.symbol,
                    name=holding.name,
                    security_type=holding.source_security_type or holding.security_type,
                )
                for holding in holdings
                if holding.market_value > 0
            ],
        )


@dataclass(frozen=True)
class FactorProviderProgress:
    completed_symbols: frozenset[str] = field(default_factory=frozenset)
    on_price_ready: Callable[[str, bool], None] | None = None


class FactorEvidenceProvider(Protocol):
    provider_name: str

    def fetch_factor_model(
        self,
        request: FactorProviderRequest,
        progress: FactorProviderProgress | None = None,
    ) -> FactorModelEvidence: ...


class FactorProviderError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        blocked: bool = False,
        retry_at: datetime | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.blocked = blocked
        self.retry_at = retry_at


def _validated_provider_url(value: str) -> str:
    if len(value) > 2048:
        raise FactorProviderError(
            "provider_url_invalid",
            "The configured factor-provider URL is too long.",
            blocked=True,
        )
    parsed = urlparse(value)
    hostname = (parsed.hostname or "").casefold()
    if not hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise FactorProviderError(
            "provider_url_invalid",
            "The configured factor-provider URL is invalid.",
            blocked=True,
        )
    if parsed.scheme != "https" and not (parsed.scheme == "http" and hostname in LOOPBACK_HOSTS):
        raise FactorProviderError(
            "provider_url_insecure",
            "Factor-provider URLs require HTTPS except for loopback development servers.",
            blocked=True,
        )
    return value


class RemoteFactorEvidenceProvider:
    def __init__(
        self,
        url: str,
        token: str = "",
        *,
        client: httpx.Client | None = None,
        timeout_seconds: float = FACTOR_PROVIDER_TIMEOUT_SECONDS,
        overall_deadline_seconds: float = FACTOR_PROVIDER_OVERALL_DEADLINE_SECONDS,
        max_response_bytes: int = MAX_FACTOR_PROVIDER_RESPONSE_BYTES,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._url = _validated_provider_url(url.strip())
        parsed = urlparse(self._url)
        self.provider_name = (parsed.hostname or "remote_factor_provider").casefold()
        self._token = token.strip()
        if self.provider_name not in LOOPBACK_HOSTS and not self._token:
            raise FactorProviderError(
                "provider_auth_missing",
                "A backend-only factor-provider token is required for a remote provider.",
                blocked=True,
            )
        self._client = client
        self._timeout_seconds = timeout_seconds
        self._overall_deadline_seconds = overall_deadline_seconds
        self._max_response_bytes = max_response_bytes
        self._monotonic = monotonic
        if timeout_seconds <= 0 or overall_deadline_seconds <= 0 or max_response_bytes <= 0:
            raise ValueError("Factor-provider timeout and response limits must be positive")

    def fetch_factor_model(
        self,
        request: FactorProviderRequest,
        progress: FactorProviderProgress | None = None,
    ) -> FactorModelEvidence:
        del progress
        stream_deadline = self._monotonic() + self._overall_deadline_seconds
        wall_deadline = time.monotonic() + self._overall_deadline_seconds
        cancelled = threading.Event()
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        request_args = {
            "method": "POST",
            "url": self._url,
            "headers": headers,
            "content": request.model_dump_json(),
            "timeout": min(self._timeout_seconds, self._overall_deadline_seconds),
            "follow_redirects": False,
        }

        results: queue.Queue[FactorModelEvidence | Exception] = queue.Queue(maxsize=1)

        def run_request() -> None:
            try:
                results.put_nowait(
                    self._fetch_and_validate(request_args, stream_deadline, cancelled)
                )
            except Exception as exc:  # The caller receives a sanitized mapped exception below.
                results.put_nowait(exc)

        worker = threading.Thread(
            target=run_request,
            name="factor-provider-request",
            daemon=True,
        )
        worker.start()
        try:
            result = results.get(timeout=max(0.0, wall_deadline - time.monotonic()))
        except queue.Empty as exc:
            cancelled.set()
            raise FactorProviderError(
                "provider_deadline_exceeded",
                "The factor provider exceeded the overall request deadline.",
                retryable=True,
            ) from exc
        if isinstance(result, Exception):
            raise result
        return result

    def _fetch_and_validate(
        self,
        request_args: dict[str, object],
        deadline: float,
        cancelled: threading.Event,
    ) -> FactorModelEvidence:
        try:
            if self._client is None:
                with httpx.Client(follow_redirects=False) as client:
                    content = self._fetch_content(client, request_args, deadline, cancelled)
            else:
                content = self._fetch_content(
                    self._client,
                    request_args,
                    deadline,
                    cancelled,
                )
        except httpx.TimeoutException as exc:
            raise FactorProviderError(
                "provider_timeout",
                "The factor provider did not respond before the request timeout.",
                retryable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise FactorProviderError(
                "provider_transport_failed",
                "The factor-provider transport failed.",
                retryable=True,
            ) from exc

        self._raise_if_deadline_exceeded(deadline, cancelled)
        try:
            payload = json.loads(content)
            evidence = FactorModelEvidence.model_validate(payload)
        except (json.JSONDecodeError, UnicodeDecodeError, ValidationError) as exc:
            raise FactorProviderError(
                "provider_payload_invalid",
                "The factor provider returned malformed or incomplete normalized evidence.",
            ) from exc
        self._raise_if_deadline_exceeded(deadline, cancelled)
        return evidence

    def _fetch_content(
        self,
        client: httpx.Client,
        request_args: dict[str, object],
        deadline: float,
        cancelled: threading.Event,
    ) -> bytes:
        self._raise_if_deadline_exceeded(deadline, cancelled)
        with client.stream(**request_args) as response:
            self._raise_if_deadline_exceeded(deadline, cancelled)
            if 300 <= response.status_code < 400:
                raise FactorProviderError(
                    "provider_redirect_rejected",
                    "The factor provider returned a redirect, which is not followed.",
                )
            if response.status_code in {401, 403}:
                raise FactorProviderError(
                    "provider_auth_failed",
                    "The factor provider rejected the configured backend credentials.",
                    blocked=True,
                )
            if response.status_code == 429:
                raise FactorProviderError(
                    "provider_rate_limited",
                    "The factor provider rate-limited the compilation request.",
                    retryable=True,
                )
            if response.status_code >= 400:
                raise FactorProviderError(
                    "provider_http_failed",
                    f"The factor provider returned HTTP {response.status_code}.",
                    retryable=response.status_code >= 500,
                )

            media_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if media_type != "application/json" and not media_type.endswith("+json"):
                raise FactorProviderError(
                    "provider_content_type_invalid",
                    "The factor provider must return an application/json response.",
                )
            content_length = response.headers.get("content-length")
            if content_length:
                try:
                    declared_size = int(content_length)
                except ValueError:
                    declared_size = 0
                if declared_size > self._max_response_bytes:
                    raise FactorProviderError(
                        "provider_response_too_large",
                        "The factor-provider response exceeds the configured size limit.",
                    )

            content = bytearray()
            for chunk in response.iter_bytes():
                self._raise_if_deadline_exceeded(deadline, cancelled)
                content.extend(chunk)
                if len(content) > self._max_response_bytes:
                    raise FactorProviderError(
                        "provider_response_too_large",
                        "The factor-provider response exceeds the configured size limit.",
                    )
                self._raise_if_deadline_exceeded(deadline, cancelled)
            return bytes(content)

    def _raise_if_deadline_exceeded(
        self,
        deadline: float,
        cancelled: threading.Event,
    ) -> None:
        if cancelled.is_set() or self._monotonic() >= deadline:
            raise FactorProviderError(
                "provider_deadline_exceeded",
                "The factor provider exceeded the overall request deadline.",
                retryable=True,
            )


def factor_provider_from_env() -> RemoteFactorEvidenceProvider | None:
    url = os.environ.get("PORTFOLIO_FACTOR_PROVIDER_URL", "").strip()
    if not url:
        return None
    token = os.environ.get("PORTFOLIO_FACTOR_PROVIDER_TOKEN", "")
    return RemoteFactorEvidenceProvider(url, token)
