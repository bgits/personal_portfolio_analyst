"""Parse Fidelity Activity exports into conservative external-flow candidates."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from portfolio_analyst.ingest.daily_history import parse_cash_flow_candidate_files
from portfolio_analyst.types import CashFlowCandidate, ValidationIssue

CashFlowInputKind = Literal["fidelity_activity", "reviewed_candidates"]
CashFlowResolution = Literal["deposit", "withdrawal", "non_external"]

ACTIVITY_REQUIRED_HEADERS = {
    "Run Date",
    "Action",
    "Symbol",
    "Description",
    "Type",
    "Amount ($)",
    "Settlement Date",
}
REVIEWED_REQUIRED_HEADERS = {"date", "flow_amount", "direction", "status"}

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


@dataclass(frozen=True)
class CashFlowEvidence:
    input_kind: CashFlowInputKind
    candidates: list[CashFlowCandidate]
    issues: list[ValidationIssue]


@dataclass(frozen=True)
class _ActivityRecord:
    source_index: int
    row_number: int
    run_date: datetime
    action: str
    symbol: str
    amount: Decimal | None
    canonical_row: tuple[str, ...]


def cash_flow_candidate_id(index: int) -> str:
    return f"cash-flow-{index + 1}"


def cash_flow_candidate_fingerprint(candidate: CashFlowCandidate) -> str:
    """Return a stable, description-free fingerprint for exact decision reuse."""
    payload = {
        "date": candidate.flow_date.isoformat(),
        "amount": (
            format(candidate.flow_amount, "f") if candidate.flow_amount is not None else None
        ),
        "direction": candidate.direction,
        "rule": candidate.rule,
        "source_row": candidate.source_row,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _rows(content: str) -> list[list[str]]:
    try:
        return list(csv.reader(io.StringIO(content)))
    except csv.Error as exc:
        raise ValueError("cash-flow CSV could not be parsed") from exc


def _find_header(rows: list[list[str]], required: set[str]) -> tuple[int, list[str]] | None:
    for index, row in enumerate(rows):
        headers = [cell.strip() for cell in row]
        if required.issubset(headers):
            return index, headers
    return None


def _input_kind(content: str) -> CashFlowInputKind:
    rows = _rows(content)
    if _find_header(rows, ACTIVITY_REQUIRED_HEADERS):
        return "fidelity_activity"
    if _find_header(rows, REVIEWED_REQUIRED_HEADERS):
        return "reviewed_candidates"
    raise ValueError(
        "Cash-flow CSV must be a raw Fidelity Activity & Orders export or a reviewed "
        "candidate CSV with date, flow_amount, direction, and status columns"
    )


def _amount(raw: str) -> Decimal | None:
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
        raise ValueError("Fidelity activity contains an invalid amount") from exc
    return -amount if negative else amount


def _activity_records(content: str, source_index: int) -> list[_ActivityRecord]:
    rows = _rows(content)
    header = _find_header(rows, ACTIVITY_REQUIRED_HEADERS)
    if header is None:
        raise ValueError("Activity CSV does not contain the required Fidelity headers")
    header_index, headers = header
    records: list[_ActivityRecord] = []
    for row_number, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not row or not any(cell.strip() for cell in row) or len(row) != len(headers):
            continue
        record = dict(zip(headers, row, strict=True))
        raw_date = record["Run Date"].strip()
        if not raw_date:
            continue
        try:
            run_date = datetime.strptime(raw_date, "%m/%d/%Y")
        except ValueError as exc:
            raise ValueError("Fidelity activity contains an invalid Run Date") from exc
        records.append(
            _ActivityRecord(
                source_index=source_index,
                row_number=row_number,
                run_date=run_date,
                action=record["Action"].strip(),
                symbol=record["Symbol"].strip(),
                amount=_amount(record["Amount ($)"]),
                canonical_row=tuple(cell.strip() for cell in row),
            )
        )
    if not records:
        raise ValueError("Activity CSV contains no transaction rows")
    return records


def _matches(action: str, patterns: Iterable[re.Pattern[str]]) -> bool:
    return any(pattern.search(action) for pattern in patterns)


def _classify(record: _ActivityRecord) -> CashFlowCandidate | None:
    if record.amount == Decimal(0):
        return None
    incoming = _matches(record.action, INCOMING_PATTERNS)
    outgoing = _matches(record.action, OUTGOING_PATTERNS)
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
        return CashFlowCandidate(
            flow_date=record.run_date.date(),
            flow_amount=record.amount,
            direction=direction,
            status=status,
            rule=rule,
            source_row=record.row_number,
        )

    for pattern, rule in REVIEW_PATTERNS:
        if not pattern.search(record.action):
            continue
        if (
            rule in {"cash_distribution_requires_review", "cash_adjustment_requires_review"}
            and record.symbol
        ):
            return None
        return CashFlowCandidate(
            flow_date=record.run_date.date(),
            flow_amount=record.amount,
            direction="unknown",
            status="needs_review",
            rule=rule,
            source_row=record.row_number,
        )
    return None


def parse_cash_flow_evidence_files(contents: list[str]) -> CashFlowEvidence:
    if not contents:
        raise ValueError("At least one cash-flow CSV is required")
    kinds = {_input_kind(content) for content in contents}
    if len(kinds) != 1:
        raise ValueError(
            "Cash-flow files cannot mix raw Fidelity Activity exports with reviewed candidate CSVs"
        )
    input_kind = kinds.pop()
    if input_kind == "reviewed_candidates":
        candidates, issues = parse_cash_flow_candidate_files(contents)
        return CashFlowEvidence(input_kind=input_kind, candidates=candidates, issues=issues)

    records: list[_ActivityRecord] = []
    for source_index, content in enumerate(contents):
        records.extend(_activity_records(content, source_index))
    unique: dict[tuple[str, ...], _ActivityRecord] = {}
    for record in records:
        unique.setdefault(record.canonical_row, record)
    ordered = sorted(
        unique.values(),
        key=lambda record: (record.run_date, record.source_index, record.row_number),
    )
    candidates = [candidate for record in ordered if (candidate := _classify(record))]
    return CashFlowEvidence(input_kind=input_kind, candidates=candidates, issues=[])


def apply_cash_flow_resolutions(
    evidence: CashFlowEvidence, resolutions: Mapping[str, CashFlowResolution]
) -> CashFlowEvidence:
    review_ids = {
        cash_flow_candidate_id(index)
        for index, candidate in enumerate(evidence.candidates)
        if candidate.status == "needs_review"
    }
    if unknown := set(resolutions) - review_ids:
        raise ValueError(
            f"Cash-flow resolution references an unknown candidate: {sorted(unknown)[0]}"
        )

    candidates: list[CashFlowCandidate] = []
    for index, candidate in enumerate(evidence.candidates):
        resolution = resolutions.get(cash_flow_candidate_id(index))
        if candidate.status != "needs_review" or resolution is None:
            candidates.append(candidate)
            continue
        if resolution == "non_external":
            candidates.append(
                candidate.model_copy(
                    update={"status": "resolved_non_external", "direction": "unknown"}
                )
            )
        else:
            candidates.append(
                candidate.model_copy(
                    update={"status": "resolved_external_flow", "direction": resolution}
                )
            )

    return CashFlowEvidence(
        input_kind=evidence.input_kind,
        candidates=candidates,
        issues=[issue for issue in evidence.issues if issue.code != "unresolved_cash_flow"],
    )
