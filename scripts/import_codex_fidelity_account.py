#!/usr/bin/env python3
"""Attach a Codex-prepared Fidelity evidence bundle to the local dashboard."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx
from portfolio_analyst.private_paths import PrivatePathError, validate_private_path

MAX_INPUT_BYTES = 10 * 1024 * 1024


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Import private Fidelity evidence through the local Portfolio Analyst API."
    )
    parser.add_argument("positions_csv", type=Path)
    parser.add_argument("account_values_csv", type=Path)
    parser.add_argument("cash_flows_csv", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    parser.add_argument("--confirm-flow-review-complete", action="store_true")
    parser.add_argument("--default-flow-weight", default="0.5")
    parser.add_argument("--max-calendar-gap-days", default="4")
    return parser


def _validate_input(path: Path, label: str) -> str | None:
    try:
        path = validate_private_path(path, label=f"{label}_input")
    except PrivatePathError as exc:
        return str(exc)
    if path.suffix.lower() != ".csv":
        return f"{label}_must_be_csv"
    try:
        size = path.stat().st_size
    except OSError:
        return f"could_not_read_{label}"
    if size > MAX_INPUT_BYTES:
        return f"{label}_exceeds_10_mb"
    return None


def _error_payload(response: httpx.Response) -> dict[str, object]:
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        detail = None
    if isinstance(detail, dict):
        return {
            "status": "blocked",
            "error": detail.get("code", "codex_import_blocked"),
            "issue_counts": detail.get("issue_counts", {}),
        }
    return {
        "status": "error",
        "error": detail if isinstance(detail, str) else "codex_import_failed",
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    inputs = {
        "positions": args.positions_csv,
        "account_values": args.account_values_csv,
        "cash_flows": args.cash_flows_csv,
    }
    for label, path in inputs.items():
        if error := _validate_input(path, label):
            print(json.dumps({"status": "error", "error": error}, sort_keys=True))
            return 2
    if not args.confirm_flow_review_complete:
        print(
            json.dumps(
                {"status": "blocked", "error": "flow_review_not_confirmed"},
                sort_keys=True,
            )
        )
        return 2

    try:
        with (
            args.positions_csv.open("rb") as positions,
            args.account_values_csv.open("rb") as account_values,
            args.cash_flows_csv.open("rb") as cash_flows,
        ):
            response = httpx.post(
                f"{args.api_base.rstrip('/')}/api/portfolios/import/codex",
                data={
                    "name": args.name,
                    "flow_review_complete": "true",
                    "default_flow_weight": args.default_flow_weight,
                    "max_calendar_gap_days": args.max_calendar_gap_days,
                },
                files={
                    "positions_file": ("positions.csv", positions, "text/csv"),
                    "account_values_file": (
                        "account_values.csv",
                        account_values,
                        "text/csv",
                    ),
                    "cash_flows_file": ("cash_flows.csv", cash_flows, "text/csv"),
                },
                timeout=60,
            )
    except (OSError, httpx.HTTPError):
        print(json.dumps({"status": "error", "error": "local_api_unavailable"}, sort_keys=True))
        return 3

    if not response.is_success:
        print(json.dumps(_error_payload(response), sort_keys=True))
        return 2 if response.status_code == 422 else 3

    payload = response.json()
    series = payload["daily_returns"]
    diagnostics = {
        "status": "ready",
        "portfolio_id": payload["portfolio"]["id"],
        "evidence_status": series["evidence_status"],
        "methodology": series["methodology"],
        "observations": series["observations"],
        "return_observations": series["return_observations"],
        "external_flow_dates": series["external_flow_dates"],
        "start_date": series["start_date"],
        "end_date": series["end_date"],
    }
    print(json.dumps(diagnostics, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
