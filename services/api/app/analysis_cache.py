"""In-process memo of analysis results keyed by a fingerprint of their inputs.

Every analysis request used to rebuild the dashboard from the same stored inputs, which
cost about two seconds per call. Results are now remembered under a content fingerprint
of everything the computation reads, so any change to holdings, history, candidates,
window, factor model, or passive replica produces a different key and a fresh build.
Nothing here persists; the cache lives only in the server process.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


def _normalize(value: object) -> object:
    if isinstance(value, BaseModel):
        return {"__model__": type(value).__name__, **value.model_dump(mode="json")}
    if is_dataclass(value) and not isinstance(value, type):
        fields = _normalize(asdict(value))
        return {"__dataclass__": type(value).__name__, **fields}  # type: ignore[dict-item]
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda item: str(item[0]))
        return {str(key): _normalize(item) for key, item in ordered}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted(_normalize(item) for item in value)  # type: ignore[type-var]
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


def input_fingerprint(*parts: object) -> str:
    """A stable digest of every value a computation depends on."""

    encoded = json.dumps(
        [_normalize(part) for part in parts], separators=(",", ":"), sort_keys=True
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class FingerprintCache(Generic[T]):
    """A small, thread-safe, least-recently-used memo keyed by fingerprint."""

    def __init__(self, name: str, capacity: int = 8) -> None:
        self.name = name
        self.capacity = capacity
        self._entries: OrderedDict[str, T] = OrderedDict()
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get_or_build(self, key: str, build: Callable[[], T]) -> T:
        with self._lock:
            cached = self._entries.get(key)
            if cached is not None:
                self._entries.move_to_end(key)
                self.hits += 1
                return cached
        value = build()
        with self._lock:
            self.misses += 1
            self._entries[key] = value
            self._entries.move_to_end(key)
            while len(self._entries) > self.capacity:
                self._entries.popitem(last=False)
        return value

    def peek(self, key: str) -> T | None:
        with self._lock:
            return self._entries.get(key)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self.hits = 0
            self.misses = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


def clear_all(caches: Iterable[FingerprintCache[object]]) -> None:
    for cache in caches:
        cache.clear()
