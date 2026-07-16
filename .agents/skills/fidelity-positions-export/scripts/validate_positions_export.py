#!/usr/bin/env python3
"""Privacy-minimized validation for a Fidelity positions CSV."""

from __future__ import annotations

import argparse
import json
import stat
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "packages" / "analytics"))

from portfolio_analyst.ingest.fidelity import parse_fidelity_positions  # noqa: E402
from portfolio_analyst.private_paths import (  # noqa: E402
    PrivatePathError,
    validate_private_path,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate a private Fidelity positions CSV without echoing customer data."
    )
    parser.add_argument("input_csv", type=Path)
    return parser


def validate(path: Path) -> tuple[dict[str, object], int]:
    try:
        path = validate_private_path(path, label="positions_input")
    except PrivatePathError as exc:
        return {"status": "error", "error": str(exc)}, 2
    if path.suffix.lower() != ".csv":
        return {"status": "error", "error": "positions_input_must_be_csv"}, 2
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
        content = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return {"status": "error", "error": "could_not_read_positions_input"}, 2

    try:
        holdings, issues = parse_fidelity_positions(content)
    except ValueError as exc:
        return {"status": "error", "error": str(exc)}, 2

    issue_counts = Counter(issue.code for issue in issues)
    blocking = any(issue.severity in {"critical", "high"} for issue in issues)
    secure_mode = mode == 0o600
    dated = [item.price_as_of for item in holdings if item.price_as_of]
    diagnostics: dict[str, object] = {
        "status": "ready" if not blocking and secure_mode else "blocked",
        "holding_count": len(holdings),
        "supported_count": sum(item.supported for item in holdings),
        "dated_holding_count": len(dated),
        "snapshot_start": min(dated).isoformat() if dated else None,
        "snapshot_end": max(dated).isoformat() if dated else None,
        "issue_counts": dict(sorted(issue_counts.items())),
        "private_file_mode": secure_mode,
    }
    return diagnostics, 0 if diagnostics["status"] == "ready" else 2


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    diagnostics, status = validate(args.input_csv)
    print(json.dumps(diagnostics, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
