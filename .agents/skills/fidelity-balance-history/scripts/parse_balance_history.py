#!/usr/bin/env python3
"""Parse Fidelity BalanceHistory response JSON or a sanitized HAR into CSV."""

from __future__ import annotations

import argparse
import base64
import csv
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "packages" / "analytics"))

from portfolio_analyst.private_paths import (  # noqa: E402
    PrivatePathError,
    validate_private_path,
)


class ParseError(ValueError):
    """Raised when input cannot be validated as BalanceHistory data."""


@dataclass(frozen=True)
class Candidate:
    source_index: int
    rows: list[dict[str, Any]]


ISO_DATE_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[T\s].*)?$")


def parse_date(raw: Any) -> date:
    if isinstance(raw, bool) or raw is None:
        raise ParseError("invalid date value")

    if isinstance(raw, (int, float)):
        if not math.isfinite(float(raw)):
            raise ParseError("date timestamp is not finite")
        timestamp = float(raw)
        if abs(timestamp) >= 100_000_000_000:
            timestamp /= 1000
        try:
            return datetime.fromtimestamp(timestamp, tz=UTC).date()
        except (OverflowError, OSError, ValueError) as exc:
            raise ParseError("invalid date timestamp") from exc

    if not isinstance(raw, str):
        raise ParseError(f"invalid date type: {type(raw).__name__}")

    text = raw.strip()
    match = ISO_DATE_PREFIX.fullmatch(text)
    if match:
        try:
            return date.fromisoformat(match.group(1))
        except ValueError as exc:
            raise ParseError("invalid ISO date") from exc

    if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
        return parse_date(float(text))

    for format_string in ("%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, format_string).date()
        except ValueError:
            pass
    raise ParseError("unrecognized date")


def parse_value(raw: Any) -> float:
    if isinstance(raw, bool) or raw is None:
        raise ParseError("invalid account value")

    if isinstance(raw, (int, float)):
        value = float(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        negative = text.startswith("(") and text.endswith(")")
        if negative:
            text = text[1:-1]
        text = text.replace("$", "").replace(",", "").strip()
        try:
            value = float(text)
        except ValueError as exc:
            raise ParseError("invalid account value") from exc
        if negative:
            value = -value
    else:
        raise ParseError(f"invalid account-value type: {type(raw).__name__}")

    if not math.isfinite(value):
        raise ParseError("account value is not finite")
    return value


def find_balance_lists(payload: Any) -> list[list[dict[str, Any]]]:
    found: list[list[dict[str, Any]]] = []
    seen: set[int] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            balances = node.get("balances")
            if (
                isinstance(balances, list)
                and id(balances) not in seen
                and balances
                and all(
                    isinstance(row, dict) and "date" in row and "value" in row for row in balances
                )
            ):
                seen.add(id(balances))
                found.append(balances)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(payload)
    return found


def decode_har_content(content: dict[str, Any]) -> Any:
    text = content.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ParseError("matching HAR response has no response content")
    if content.get("encoding") == "base64":
        try:
            text = base64.b64decode(text, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise ParseError("matching HAR response has invalid base64 content") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError("matching HAR response content is not JSON") from exc


def candidates_from_har(payload: dict[str, Any]) -> list[Candidate]:
    entries = payload.get("log", {}).get("entries")
    if not isinstance(entries, list):
        raise ParseError("HAR does not contain log.entries")

    candidates: list[Candidate] = []
    matched_endpoint = 0
    response_errors: list[str] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        request = entry.get("request", {})
        url = request.get("url") if isinstance(request, dict) else None
        if not isinstance(url, str):
            continue
        if not urlparse(url).path.rstrip("/").lower().endswith("/balancehistory"):
            continue
        matched_endpoint += 1

        response = entry.get("response", {})
        status = response.get("status") if isinstance(response, dict) else None
        if isinstance(status, int) and not 200 <= status < 300:
            response_errors.append(f"entry {index}: HTTP {status}")
            continue
        content = response.get("content") if isinstance(response, dict) else None
        if not isinstance(content, dict):
            response_errors.append(f"entry {index}: missing response.content")
            continue
        try:
            response_payload = decode_har_content(content)
        except ParseError as exc:
            response_errors.append(f"entry {index}: {exc}")
            continue
        for rows in find_balance_lists(response_payload):
            candidates.append(Candidate(index, rows))

    if not candidates:
        if not matched_endpoint:
            raise ParseError("HAR has no request whose path ends in /BalanceHistory")
        detail = "; ".join(response_errors) or "no balances array was found"
        raise ParseError(f"no parseable BalanceHistory response in HAR: {detail}")
    return candidates


def normalize_rows(rows: list[dict[str, Any]]) -> tuple[list[tuple[date, float]], bool]:
    if len(rows) < 2:
        raise ParseError("BalanceHistory must contain at least two observations")

    normalized: list[tuple[date, float]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or "date" not in row or "value" not in row:
            raise ParseError(f"observation {index} is missing date or value")
        try:
            normalized.append((parse_date(row["date"]), parse_value(row["value"])))
        except ParseError as exc:
            raise ParseError(f"observation {index}: {exc}") from exc

    original_dates = [day for day, _ in normalized]
    if len(set(original_dates)) != len(original_dates):
        raise ParseError("duplicate observation dates detected")

    normalized.sort(key=lambda item: item[0])
    reordered = original_dates != [day for day, _ in normalized]
    return normalized, reordered


def extract(payload: Any) -> tuple[str, int, int, list[tuple[date, float]], bool]:
    is_har = (
        isinstance(payload, dict)
        and isinstance(payload.get("log"), dict)
        and "entries" in payload["log"]
    )
    if is_har:
        candidates = candidates_from_har(payload)
        source_type = "har"
    else:
        lists = find_balance_lists(payload)
        if not lists:
            raise ParseError("JSON does not contain a balances array with date/value observations")
        candidates = [Candidate(index, rows) for index, rows in enumerate(lists)]
        source_type = "json"

    valid: list[tuple[Candidate, list[tuple[date, float]], bool]] = []
    validation_errors: list[str] = []
    for candidate in candidates:
        try:
            rows, reordered = normalize_rows(candidate.rows)
            valid.append((candidate, rows, reordered))
        except ParseError as exc:
            validation_errors.append(f"candidate {candidate.source_index}: {exc}")

    if not valid:
        detail = "; ".join(validation_errors)
        raise ParseError(f"all BalanceHistory candidates failed validation: {detail}")

    candidate, rows, reordered = max(
        valid,
        key=lambda item: (len(item[1]), item[0].source_index),
    )
    return source_type, len(candidates), candidate.source_index, rows, reordered


def write_csv(path: Path, rows: list[tuple[date, float]], overwrite: bool) -> None:
    try:
        path = validate_private_path(path, label="balance_history_output")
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
            writer.writerow(["date", "account_value"])
            for day, value in rows:
                writer.writerow([day.isoformat(), format(value, ".15g")])
        os.chmod(temp_name, 0o600)
        os.replace(temp_name, path)
        temp_name = None
    finally:
        if temp_name is not None:
            Path(temp_name).unlink(missing_ok=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract Fidelity BalanceHistory account values from JSON or a sanitized HAR."
    )
    parser.add_argument("input", nargs="?", type=Path, help="Response-only JSON or sanitized HAR")
    parser.add_argument(
        "--clipboard",
        action="store_true",
        help="Read response JSON from the macOS clipboard, then clear the clipboard",
    )
    parser.add_argument("--output", required=True, type=Path, help="Private output CSV path")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing output file")
    return parser


def load_payload(input_path: Path | None, clipboard: bool) -> tuple[Any, bool]:
    if clipboard == (input_path is not None):
        raise ParseError("provide exactly one input file or --clipboard")

    if not clipboard:
        assert input_path is not None
        try:
            input_path = validate_private_path(input_path, label="balance_history_input")
        except PrivatePathError as exc:
            raise ParseError(str(exc)) from exc
        with input_path.open("r", encoding="utf-8") as handle:
            return json.load(handle), False

    try:
        result = subprocess.run(
            ["pbpaste"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ParseError("could not read the macOS clipboard with pbpaste") from exc

    raw = result.stdout
    try:
        subprocess.run(["pbcopy"], check=True, input="", text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ParseError(
            "response was read but the sensitive clipboard could not be cleared"
        ) from exc

    if not raw.strip():
        raise ParseError("clipboard is empty")
    try:
        return json.loads(raw), True
    except json.JSONDecodeError as exc:
        raise ParseError("clipboard does not contain valid response JSON") from exc


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        payload, clipboard_cleared = load_payload(args.input, args.clipboard)
        source_type, candidate_count, selected_index, rows, reordered = extract(payload)
        write_csv(args.output, rows, args.overwrite)
    except (OSError, json.JSONDecodeError, ParseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    gaps = sum((right[0] - left[0]).days > 4 for left, right in zip(rows, rows[1:], strict=False))
    diagnostics = {
        "source_type": source_type,
        "candidate_count": candidate_count,
        "selected_candidate_index": selected_index,
        "observations": len(rows),
        "start_date": rows[0][0].isoformat(),
        "end_date": rows[-1][0].isoformat(),
        "source_rows_reordered": reordered,
        "calendar_gaps_over_4_days": gaps,
        "output_columns": ["date", "account_value"],
        "output_written": True,
        "clipboard_cleared": clipboard_cleared,
    }
    print(json.dumps(diagnostics, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
