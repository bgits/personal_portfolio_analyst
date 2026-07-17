from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any

STORED_PAYLOAD_SCHEMA_VERSION = 1


class StoredPayloadError(ValueError):
    """A persisted document has an unknown or malformed storage contract."""


def encode_stored_payload(payload_type: str, payload: Mapping[str, Any]) -> str:
    if not payload_type:
        raise ValueError("Stored payload type is required")
    return json.dumps(
        {
            "storage_schema_version": STORED_PAYLOAD_SCHEMA_VERSION,
            "payload_type": payload_type,
            "payload": dict(payload),
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _upcast_legacy_bare_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Version-zero rows stored the domain document without an envelope."""

    return payload


_UPCASTERS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {
    0: _upcast_legacy_bare_payload,
}


def decode_stored_payload(content: str, payload_type: str) -> dict[str, Any]:
    try:
        document = json.loads(content)
    except json.JSONDecodeError as exc:
        raise StoredPayloadError("Stored payload is not valid JSON") from exc
    if not isinstance(document, dict):
        raise StoredPayloadError("Stored payload must be a JSON object")

    if "storage_schema_version" not in document:
        return _UPCASTERS[0](document)

    version = document.get("storage_schema_version")
    if version != STORED_PAYLOAD_SCHEMA_VERSION:
        raise StoredPayloadError(f"Unsupported stored payload schema version: {version!r}")
    if document.get("payload_type") != payload_type:
        raise StoredPayloadError("Stored payload type does not match its persistence field")
    payload = document.get("payload")
    if not isinstance(payload, dict):
        raise StoredPayloadError("Stored payload envelope must contain an object payload")
    return payload
