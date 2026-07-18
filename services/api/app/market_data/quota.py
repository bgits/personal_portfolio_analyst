from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from email.utils import parsedate_to_datetime
from typing import Protocol
from zoneinfo import ZoneInfo

from app.repo import PortfolioRepository

EASTERN = ZoneInfo("America/New_York")


class ProviderQuotaDeferred(RuntimeError):
    def __init__(self, retry_at: datetime) -> None:
        super().__init__("The provider request budget is temporarily unavailable.")
        self.retry_at = retry_at


class ProviderRequestGate(Protocol):
    def acquire(self, purpose: str) -> None: ...

    def defer(self, headers: Mapping[str, str] | None = None) -> datetime: ...


@dataclass(frozen=True)
class ProviderCapacitySnapshot:
    observed_at: datetime
    hourly_limit: int
    daily_limit: int
    hourly_used: int
    daily_used: int
    next_hourly_reset_at: datetime
    next_daily_reset_at: datetime
    blocked_until: datetime | None

    @property
    def hourly_remaining(self) -> int:
        return max(0, self.hourly_limit - self.hourly_used)

    @property
    def daily_remaining(self) -> int:
        return max(0, self.daily_limit - self.daily_used)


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


@dataclass(frozen=True)
class TiingoQuotaPolicy:
    hourly_requests: int = 50
    daily_requests: int = 1_000
    reset_grace_seconds: int = 5

    @classmethod
    def from_env(cls) -> TiingoQuotaPolicy:
        return cls(
            hourly_requests=_integer_env("PORTFOLIO_TIINGO_HOURLY_REQUEST_LIMIT", 50, 1, 100_000),
            daily_requests=_integer_env(
                "PORTFOLIO_TIINGO_DAILY_REQUEST_LIMIT", 1_000, 1, 1_000_000
            ),
            reset_grace_seconds=_integer_env("PORTFOLIO_TIINGO_RESET_GRACE_SECONDS", 5, 0, 300),
        )


def _window_boundaries(now: datetime) -> tuple[datetime, datetime, datetime, datetime]:
    local = now.astimezone(EASTERN)
    hourly_start_local = local.replace(minute=0, second=0, microsecond=0)
    next_hour_local = hourly_start_local + timedelta(hours=1)
    daily_start_local = datetime.combine(local.date(), time.min, tzinfo=EASTERN)
    next_day_local = datetime.combine(
        local.date() + timedelta(days=1),
        time.min,
        tzinfo=EASTERN,
    )
    return (
        hourly_start_local.astimezone(UTC),
        next_hour_local.astimezone(UTC),
        daily_start_local.astimezone(UTC),
        next_day_local.astimezone(UTC),
    )


def next_hourly_retry_at(
    now: datetime | None = None,
    *,
    grace_seconds: int = 5,
) -> datetime:
    current = now or datetime.now(UTC)
    _, next_hour, _, _ = _window_boundaries(current)
    return next_hour + timedelta(seconds=grace_seconds)


def _retry_after_header(
    headers: Mapping[str, str] | None,
    now: datetime,
) -> datetime | None:
    if headers is None:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if not raw:
        return None
    try:
        seconds = int(raw)
    except ValueError:
        try:
            parsed = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)
    return now + timedelta(seconds=max(0, seconds))


class TiingoQuotaCoordinator:
    provider_name = "tiingo"

    def __init__(
        self,
        repository: PortfolioRepository,
        *,
        policy: TiingoQuotaPolicy | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._repository = repository
        self._policy = policy or TiingoQuotaPolicy.from_env()
        self._clock = clock

    def acquire(self, purpose: str) -> None:
        if not purpose.strip():
            raise ValueError("Provider request purpose is required")
        now = self._clock()
        hourly_start, next_hour, daily_start, next_day = _window_boundaries(now)
        grace = timedelta(seconds=self._policy.reset_grace_seconds)
        reservation = self._repository.reserve_provider_request(
            self.provider_name,
            hourly_window_start=hourly_start,
            daily_window_start=daily_start,
            next_hourly_window=next_hour + grace,
            next_daily_window=next_day + grace,
            hourly_limit=self._policy.hourly_requests,
            daily_limit=self._policy.daily_requests,
            now=now,
        )
        if not reservation["permitted"]:
            retry_at = reservation["retry_at"]
            if retry_at is None:
                raise RuntimeError("Deferred provider request did not include a retry time")
            raise ProviderQuotaDeferred(retry_at)

    def capacity_snapshot(self) -> ProviderCapacitySnapshot:
        """Project current capacity without consuming a request permit."""

        now = self._clock()
        hourly_start, next_hour, daily_start, next_day = _window_boundaries(now)
        persisted = self._repository.get_provider_quota_window(self.provider_name)
        hourly_used = 0
        daily_used = 0
        blocked_until: datetime | None = None
        if persisted is not None:
            if persisted["hourly_window_start"] == hourly_start:
                hourly_used = persisted["hourly_requests"]
            if persisted["daily_window_start"] == daily_start:
                daily_used = persisted["daily_requests"]
            candidate = persisted["blocked_until"]
            if candidate is not None and candidate > now:
                blocked_until = candidate
        grace = timedelta(seconds=self._policy.reset_grace_seconds)
        return ProviderCapacitySnapshot(
            observed_at=now,
            hourly_limit=self._policy.hourly_requests,
            daily_limit=self._policy.daily_requests,
            hourly_used=hourly_used,
            daily_used=daily_used,
            next_hourly_reset_at=next_hour + grace,
            next_daily_reset_at=next_day + grace,
            blocked_until=blocked_until,
        )

    def defer(self, headers: Mapping[str, str] | None = None) -> datetime:
        now = self._clock()
        retry_at = _retry_after_header(headers, now) or next_hourly_retry_at(
            now,
            grace_seconds=self._policy.reset_grace_seconds,
        )
        self._repository.defer_provider_requests(self.provider_name, retry_at, now=now)
        return retry_at


def estimate_provider_ready_at(
    required_requests: int,
    snapshot: ProviderCapacitySnapshot,
    *,
    calculation_buffer_seconds: int = 90,
) -> datetime:
    """Conservatively simulate fixed hourly/daily windows for outstanding work."""

    if required_requests < 0:
        raise ValueError("Required provider requests cannot be negative")
    remaining = required_requests
    cursor = max(snapshot.observed_at, snapshot.blocked_until or snapshot.observed_at)
    reset_grace = snapshot.next_hourly_reset_at - _window_boundaries(snapshot.observed_at)[1]
    hourly_used = snapshot.hourly_used
    daily_used = snapshot.daily_used
    hourly_start, next_hour, daily_start, next_day = _window_boundaries(cursor)
    if cursor >= snapshot.next_hourly_reset_at:
        hourly_used = 0
    if cursor >= snapshot.next_daily_reset_at:
        daily_used = 0

    for _ in range(10_000):
        if remaining == 0:
            return cursor + timedelta(seconds=calculation_buffer_seconds)
        capacity = min(
            max(0, snapshot.hourly_limit - hourly_used),
            max(0, snapshot.daily_limit - daily_used),
        )
        if capacity:
            consumed = min(remaining, capacity)
            remaining -= consumed
            hourly_used += consumed
            daily_used += consumed
            continue

        grace = max(timedelta(0), reset_grace)
        hourly_exhausted = hourly_used >= snapshot.hourly_limit
        daily_exhausted = daily_used >= snapshot.daily_limit
        candidates: list[datetime] = []
        if hourly_exhausted:
            candidates.append(next_hour + grace)
        if daily_exhausted:
            candidates.append(next_day + grace)
        if not candidates:
            raise RuntimeError("Provider ETA simulation has no available reset boundary")
        cursor = max(cursor, min(candidates))
        next_hourly_start, next_hour, next_daily_start, next_day = _window_boundaries(cursor)
        if next_hourly_start != hourly_start:
            hourly_start = next_hourly_start
            hourly_used = 0
        if next_daily_start != daily_start:
            daily_start = next_daily_start
            daily_used = 0
    raise RuntimeError("Provider ETA simulation exceeded its bounded window count")
