#!/usr/bin/env python3
"""Merge Fidelity activity CSVs and extract conservative cash-flow candidates."""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "packages" / "analytics"))

from portfolio_analyst.private_paths import (  # noqa: E402
    PrivatePathError,
    validate_private_path,
)

REQUIRED_HEADERS = {
    "Run Date",
    "Action",
    "Symbol",
    "Description",
    "Type",
    "Amount ($)",
    "Settlement Date",
}

INCOMING_PATTERNS = (
    re.compile(r"^ELECTRONIC FUNDS TRANSFER RECEIVED\b", re.IGNORECASE),
    re.compile(r"^WIRE (?:TRANSFER )?RECEIVED\b", re.IGNORECASE),
    re.compile(r"^DIRECT DEPOSIT\b", re.IGNORECASE),
    re.compile(r"^CHECK RECEIVED\b", re.IGNORECASE),
    re.compile(r"^(?:(?:IRA|ROTH IRA|EMPLOYER|CASH) )?CONTRIBUTION\b", re.IGNORECASE),
)

OUTGOING_PATTERNS = (
    re.compile(r"^ELECTRONIC FUNDS TRANSFER (?:PAID|SENT)\b", re.IGNORECASE),
    re.compile(r"^WIRE (?:TRANSFER )?(?:PAID|SENT)\b", re.IGNORECASE),
    re.compile(r"^CHECK PAID\b", re.IGNORECASE),
    re.compile(r"^(?:CASH )?WITHDRAWAL\b", re.IGNORECASE),
)

REVIEW_PATTERNS = (
    (re.compile(r"^TRANSFER(?:RED)?\b", re.IGNORECASE), "transfer_requires_boundary_review"),
    (re.compile(r"^JOURNAL(?:ED)?\b", re.IGNORECASE), "journal_requires_boundary_review"),
    (re.compile(r"^DELIVERED (?:TO|FROM)\b", re.IGNORECASE), "delivery_requires_in_kind_review"),
    (re.compile(r"^DISTRIBUTION\b", re.IGNORECASE), "cash_distribution_requires_review"),
    (re.compile(r"^ADJUSTMENT\b", re.IGNORECASE), "cash_adjustment_requires_review"),
)

ACCOUNT_TOKEN = re.compile(
    r"(?:\*{2,}\d{3,}|\bX?\d{2}-?\d{6,}(?:-\d+)?\b|\b\d{6,}\b)",
    re.IGNORECASE,
)
WINDOW_PATTERN = re.compile(r"(\d{4}-\d{2}-\d{2})_to_(\d{4}-\d{2}-\d{2})")


class ParseError(ValueError):
    """Raised when an activity export cannot be validated safely."""


@dataclass(frozen=True)
class ActivityRecord:
    source_index: int
    row_number: int
    run_date: date
    action: str
    symbol: str
    amount: Decimal | None
    canonical_row: tuple[str, ...]


@dataclass(frozen=True)
class Candidate:
    run_date: date
    amount: Decimal | None
    direction: str
    status: str
    rule: str
    action_redacted: str
    symbol_present: bool
    source_index: int
    row_number: int


def parse_iso_date(raw: str, label: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ParseError(f"{label} must use YYYY-MM-DD") from exc


def parse_run_date(raw: str) -> date:
    try:
        return datetime.strptime(raw.strip(), "%m/%d/%Y").date()
    except ValueError as exc:
        raise ParseError("activity row contains an invalid Run Date") from exc


def parse_amount(raw: str) -> Decimal | None:
    text = raw.strip()
    if not text or text == "--":
        return None
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    text = text.replace("$", "").replace(",", "").replace("+", "").strip()
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ParseError("activity row contains an invalid amount") from exc
    return -amount if negative else amount


def redact_action(action: str) -> str:
    redacted = ACCOUNT_TOKEN.sub("<ACCOUNT_REF>", action.strip())
    return re.sub(r"\s+", " ", redacted)


def find_header(rows: list[list[str]]) -> tuple[int, list[str]]:
    for index, row in enumerate(rows):
        headers = [cell.strip() for cell in row]
        if REQUIRED_HEADERS.issubset(headers):
            return index, headers
    raise ParseError("activity CSV does not contain the required Fidelity headers")


def read_activity(path: Path, source_index: int) -> list[ActivityRecord]:
    try:
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle))
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ParseError("could not read an activity CSV") from exc

    header_index, headers = find_header(rows)
    records: list[ActivityRecord] = []
    for row_number, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not row or not any(cell.strip() for cell in row):
            continue
        if len(row) != len(headers):
            continue
        record = dict(zip(headers, row, strict=True))
        raw_date = record["Run Date"].strip()
        if not raw_date:
            continue
        records.append(
            ActivityRecord(
                source_index=source_index,
                row_number=row_number,
                run_date=parse_run_date(raw_date),
                action=record["Action"].strip(),
                symbol=record["Symbol"].strip(),
                amount=parse_amount(record["Amount ($)"]),
                canonical_row=tuple(cell.strip() for cell in row),
            )
        )
    if not records:
        raise ParseError("activity CSV contains no transaction rows")
    return records


def matches_any(action: str, patterns: Iterable[re.Pattern[str]]) -> bool:
    return any(pattern.search(action) for pattern in patterns)


def classify(record: ActivityRecord) -> Candidate | None:
    if record.amount == Decimal(0):
        return None

    incoming = matches_any(record.action, INCOMING_PATTERNS)
    outgoing = matches_any(record.action, OUTGOING_PATTERNS)

    if incoming or outgoing:
        direction = "deposit" if incoming else "withdrawal"
        expected_sign = 1 if incoming else -1
        if record.symbol:
            status = "needs_review"
            rule = "explicit_cash_phrase_with_symbol"
        elif record.amount is None:
            status = "needs_review"
            rule = "explicit_cash_phrase_missing_amount"
        elif record.amount.compare(Decimal(0)) != Decimal(expected_sign):
            status = "needs_review"
            rule = "explicit_cash_phrase_sign_mismatch"
        else:
            status = "explicit_external_flow"
            rule = "explicit_incoming_cash" if incoming else "explicit_outgoing_cash"
        return Candidate(
            run_date=record.run_date,
            amount=record.amount,
            direction=direction,
            status=status,
            rule=rule,
            action_redacted=redact_action(record.action),
            symbol_present=bool(record.symbol),
            source_index=record.source_index,
            row_number=record.row_number,
        )

    for pattern, rule in REVIEW_PATTERNS:
        if not pattern.search(record.action):
            continue
        if (
            rule in {"cash_distribution_requires_review", "cash_adjustment_requires_review"}
            and record.symbol
        ):
            return None
        return Candidate(
            run_date=record.run_date,
            amount=record.amount,
            direction="unknown",
            status="needs_review",
            rule=rule,
            action_redacted=redact_action(record.action),
            symbol_present=bool(record.symbol),
            source_index=record.source_index,
            row_number=record.row_number,
        )
    return None


def merge_records(inputs: list[Path]) -> tuple[list[ActivityRecord], int, int]:
    try:
        inputs = [validate_private_path(path, label="cash_flow_input") for path in inputs]
    except PrivatePathError as exc:
        raise ParseError(str(exc)) from exc
    raw_records: list[ActivityRecord] = []
    for source_index, path in enumerate(inputs):
        raw_records.extend(read_activity(path, source_index))

    unique: dict[tuple[str, ...], ActivityRecord] = {}
    for record in raw_records:
        unique.setdefault(record.canonical_row, record)
    records = sorted(
        unique.values(), key=lambda row: (row.run_date, row.source_index, row.row_number)
    )
    return records, len(raw_records), len(raw_records) - len(records)


def declared_windows(inputs: list[Path]) -> list[tuple[date, date]]:
    windows: list[tuple[date, date]] = []
    for path in inputs:
        match = WINDOW_PATTERN.search(path.stem)
        if not match:
            return []
        start = date.fromisoformat(match.group(1))
        end = date.fromisoformat(match.group(2))
        if end < start or (end - start).days > 364:
            raise ParseError("an input filename declares an invalid activity window")
        windows.append((start, end))
    return sorted(windows)


def window_diagnostics(
    windows: list[tuple[date, date]], expected_start: date | None, expected_end: date | None
) -> dict[str, Any]:
    if not windows:
        return {
            "declared_windows_available": False,
            "declared_window_gaps": None,
            "declared_window_overlaps": None,
            "declared_windows_cover_expected_period": None,
        }

    gaps = 0
    overlaps = 0
    for previous, current in zip(windows, windows[1:], strict=False):
        expected_next = previous[1] + timedelta(days=1)
        if current[0] > expected_next:
            gaps += 1
        elif current[0] < expected_next:
            overlaps += 1

    covers_expected: bool | None = None
    if expected_start is not None and expected_end is not None:
        covers_expected = (
            windows[0][0] == expected_start
            and windows[-1][1] == expected_end
            and gaps == 0
            and overlaps == 0
        )
    return {
        "declared_windows_available": True,
        "declared_window_start": windows[0][0].isoformat(),
        "declared_window_end": windows[-1][1].isoformat(),
        "declared_window_gaps": gaps,
        "declared_window_overlaps": overlaps,
        "declared_windows_cover_expected_period": covers_expected,
    }


def write_candidates(path: Path, candidates: list[Candidate], overwrite: bool) -> None:
    try:
        path = validate_private_path(path, label="cash_flow_output")
    except PrivatePathError as exc:
        raise ParseError(str(exc)) from exc
    if path.exists() and not overwrite:
        raise ParseError("output already exists; pass --overwrite to replace it")
    if not path.parent.exists():
        raise ParseError("output directory does not exist")

    temp_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temp_name = handle.name
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "date",
                    "flow_amount",
                    "direction",
                    "status",
                    "rule",
                    "action_redacted",
                    "symbol_present",
                    "source_index",
                    "source_row_number",
                ]
            )
            for candidate in candidates:
                amount = "" if candidate.amount is None else format(candidate.amount, ".2f")
                writer.writerow(
                    [
                        candidate.run_date.isoformat(),
                        amount,
                        candidate.direction,
                        candidate.status,
                        candidate.rule,
                        candidate.action_redacted,
                        str(candidate.symbol_present).lower(),
                        candidate.source_index,
                        candidate.row_number,
                    ]
                )
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name is not None:
            Path(temp_name).unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Merge Fidelity activity CSVs and extract conservative cash-flow candidates."
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="Fidelity Activity CSV exports")
    parser.add_argument("--expected-start", help="Expected coverage start in YYYY-MM-DD")
    parser.add_argument("--expected-end", help="Expected coverage end in YYYY-MM-DD")
    parser.add_argument("--output", required=True, type=Path, help="Private candidate CSV path")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing output file")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if bool(args.expected_start) != bool(args.expected_end):
            raise ParseError("provide both --expected-start and --expected-end")
        expected_start = (
            parse_iso_date(args.expected_start, "expected start") if args.expected_start else None
        )
        expected_end = (
            parse_iso_date(args.expected_end, "expected end") if args.expected_end else None
        )
        if expected_start and expected_end and expected_end < expected_start:
            raise ParseError("expected end precedes expected start")

        records, raw_count, duplicate_count = merge_records(args.inputs)
        candidates = [candidate for record in records if (candidate := classify(record))]
        candidates.sort(key=lambda row: (row.run_date, row.source_index, row.row_number))
        write_candidates(args.output, candidates, args.overwrite)
        windows = declared_windows(args.inputs)
    except ParseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    explicit_count = sum(row.status == "explicit_external_flow" for row in candidates)
    review_count = sum(row.status == "needs_review" for row in candidates)
    diagnostics: dict[str, Any] = {
        "input_files": len(args.inputs),
        "raw_records": raw_count,
        "unique_records": len(records),
        "duplicate_records_removed": duplicate_count,
        "observed_activity_start": records[0].run_date.isoformat(),
        "observed_activity_end": records[-1].run_date.isoformat(),
        "explicit_external_flow_records": explicit_count,
        "needs_review_records": review_count,
        "omitted_non_candidate_records": len(records) - len(candidates),
        "output_records": len(candidates),
        "output_written": True,
        "cash_flow_status": "review_required" if review_count else "unreconciled",
    }
    if expected_start is not None and expected_end is not None:
        diagnostics["expected_start"] = expected_start.isoformat()
        diagnostics["expected_end"] = expected_end.isoformat()
    diagnostics.update(window_diagnostics(windows, expected_start, expected_end))
    print(json.dumps(diagnostics, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
