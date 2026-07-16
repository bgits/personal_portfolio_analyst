#!/usr/bin/env python3
"""Build a private, evidence-gated daily account-return CSV."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.ingest.daily_history import (
    parse_cash_flow_candidates,
    parse_daily_account_values,
)
from portfolio_analyst.private_paths import PrivatePathError, validate_private_path
from portfolio_analyst.types import DailyReturnSeries

OUTPUT_FIELDS = [
    "date",
    "account_value",
    "external_flow",
    "daily_return",
    "cumulative_return",
    "evidence_status",
]


def _weight(raw: str) -> Decimal:
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("flow weight must be numeric") from exc
    if not value.is_finite() or not Decimal(0) <= value <= Decimal(1):
        raise argparse.ArgumentTypeError("flow weight must be between zero and one")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Create cash-flow-adjusted daily returns from validated account values and "
            "reviewed flow candidates."
        )
    )
    parser.add_argument("balance_csv", type=Path)
    parser.add_argument("cash_flow_csv", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--confirm-flow-review-complete", action="store_true")
    parser.add_argument("--default-flow-weight", type=_weight, default=Decimal("0.5"))
    parser.add_argument("--max-calendar-gap-days", type=int, default=4)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def _read_private_input(path: Path, label: str) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"could_not_read_{label}_input") from exc


def _format_decimal(value: Decimal) -> str:
    return format(value, "f")


def _format_return(value: float | None) -> str:
    return "" if value is None else format(value, ".15g")


def write_private_series(path: Path, series: DailyReturnSeries, *, overwrite: bool) -> None:
    if not series.available:
        raise ValueError("unavailable_series_cannot_be_written")
    if path.exists() and not overwrite:
        raise FileExistsError("output_exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", text=True
    )
    temporary_path = Path(temporary_name)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS)
            writer.writeheader()
            for point in series.points:
                writer.writerow(
                    {
                        "date": point.valuation_date.isoformat(),
                        "account_value": _format_decimal(point.account_value),
                        "external_flow": _format_decimal(point.external_flow),
                        "daily_return": _format_return(point.daily_return),
                        "cumulative_return": _format_return(point.cumulative_return),
                        "evidence_status": point.evidence_status,
                    }
                )
        if path.exists() and not overwrite:
            raise FileExistsError("output_exists")
        os.replace(temporary_path, path)
        path.chmod(0o600)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def _diagnostics(series: DailyReturnSeries, *, output_written: bool) -> dict:
    issue_counts = Counter(issue.code for issue in series.issues)
    return {
        "status": "ready" if series.available else "blocked",
        "evidence_status": series.evidence_status,
        "methodology": series.methodology,
        "observations": series.observations,
        "return_observations": series.return_observations,
        "external_flow_dates": series.external_flow_dates,
        "start_date": series.start_date.isoformat() if series.start_date else None,
        "end_date": series.end_date.isoformat() if series.end_date else None,
        "issue_counts": dict(sorted(issue_counts.items())),
        "output_written": output_written,
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        balance_csv = validate_private_path(args.balance_csv, label="balance_input")
        cash_flow_csv = validate_private_path(args.cash_flow_csv, label="cash_flow_input")
        output = validate_private_path(args.output, label="daily_return_output")
        value_content = _read_private_input(balance_csv, "balance")
        flow_content = _read_private_input(cash_flow_csv, "cash_flow")
        values, value_issues = parse_daily_account_values(
            value_content, max_calendar_gap_days=args.max_calendar_gap_days
        )
        candidates, flow_issues = parse_cash_flow_candidates(flow_content)
    except (PrivatePathError, ValueError) as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, sort_keys=True))
        return 2

    series = calculate_daily_return_series(
        values,
        candidates,
        flow_review_complete=args.confirm_flow_review_complete,
        default_flow_weight=args.default_flow_weight,
        input_issues=[*value_issues, *flow_issues],
    )
    if not series.available:
        print(json.dumps(_diagnostics(series, output_written=False), sort_keys=True))
        return 2

    try:
        write_private_series(output, series, overwrite=args.overwrite)
    except FileExistsError:
        print(json.dumps({"status": "error", "error": "output_exists"}, sort_keys=True))
        return 3
    except (OSError, ValueError):
        print(json.dumps({"status": "error", "error": "output_write_failed"}, sort_keys=True))
        return 3

    print(json.dumps(_diagnostics(series, output_written=True), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
