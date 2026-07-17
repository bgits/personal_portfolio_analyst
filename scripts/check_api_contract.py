"""Detect drift between FastAPI's transport contract and the web declarations."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/api"))
sys.path.insert(0, str(ROOT / "packages/analytics"))

from app.main import app  # noqa: E402

TYPES_PATH = ROOT / "apps/web/src/types.ts"
FINGERPRINT_PATH = ROOT / "apps/web/src/api-contract.sha256"
SHARED_INTERFACES = (
    "PortfolioRecord",
    "DashboardData",
    "FactorCompilation",
    "PassiveReplicaCompilation",
)


def _interface_fields(source: str, name: str) -> set[str]:
    marker = re.search(rf"export interface {re.escape(name)}\s*{{", source)
    if marker is None:
        raise ValueError(f"Web transport interface {name} is missing")
    depth = 1
    cursor = marker.end()
    while cursor < len(source) and depth:
        if source[cursor] == "{":
            depth += 1
        elif source[cursor] == "}":
            depth -= 1
        cursor += 1
    if depth:
        raise ValueError(f"Web transport interface {name} is not closed")
    body = source[marker.end() : cursor - 1]
    return set(re.findall(r"^\s{2}([A-Za-z_][A-Za-z0-9_]*)\??:", body, re.MULTILINE))


def _contract() -> tuple[dict, str]:
    schema = app.openapi()
    contract = {
        "paths": schema.get("paths", {}),
        "components": schema.get("components", {}),
    }
    canonical = json.dumps(contract, sort_keys=True, separators=(",", ":")).encode()
    return contract, hashlib.sha256(canonical).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="accept the current API contract")
    args = parser.parse_args()
    contract, fingerprint = _contract()
    source = TYPES_PATH.read_text(encoding="utf-8")
    schemas = contract["components"].get("schemas", {})
    violations: list[str] = []
    for name in SHARED_INTERFACES:
        api_fields = set(schemas.get(name, {}).get("properties", {}))
        try:
            web_fields = _interface_fields(source, name)
        except ValueError as exc:
            violations.append(str(exc))
            continue
        if api_fields != web_fields:
            violations.append(
                f"{name} fields drifted: API-only={sorted(api_fields - web_fields)}, "
                f"web-only={sorted(web_fields - api_fields)}"
            )
    if violations:
        raise SystemExit("API transport contract violations:\n" + "\n".join(violations))
    if args.write:
        FINGERPRINT_PATH.write_text(f"{fingerprint}\n", encoding="utf-8")
    elif not FINGERPRINT_PATH.is_file():
        raise SystemExit("API contract fingerprint is missing; run with --write after review")
    elif FINGERPRINT_PATH.read_text(encoding="utf-8").strip() != fingerprint:
        raise SystemExit(
            "FastAPI contract changed. Update web transport declarations and run "
            "scripts/check_api_contract.py --write after review."
        )
    print("FastAPI and web transport contracts are aligned.")


if __name__ == "__main__":
    main()
