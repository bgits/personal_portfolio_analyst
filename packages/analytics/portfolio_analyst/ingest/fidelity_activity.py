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

from portfolio_analyst.ingest.daily_history import (
    FLOW_COLUMN_ALIASES,
    parse_cash_flow_candidate_files,
)
from portfolio_analyst.ingest.tabular import header_matches, resolve_columns
from portfolio_analyst.types import CashFlowCandidate, ValidationIssue

CashFlowInputKind = Literal["fidelity_activity", "reviewed_candidates"]
CashFlowResolution = Literal["deposit", "withdrawal", "non_external"]

ACTIVITY_COLUMN_ALIASES = {
    "run_date": ("run date",),
    "action": (),
    "symbol": ("ticker",),
    "description": ("security description",),
    "security_type": ("type", "transaction type"),
    "amount": ("amount dollars",),
    "settlement_date": ("settlement date",),
    "account_number": ("account number",),
    "account_name": ("account name",),
}
ACTIVITY_REQUIRED_FIELDS = {"run_date", "action", "symbol", "amount"}
REVIEWED_REQUIRED_FIELDS = {"date", "flow_amount", "direction", "status"}
ACTIVITY_IDENTITY_FIELDS = (
    "run_date",
    "action",
    "symbol",
    "description",
    "security_type",
    "amount",
    "settlement_date",
    "account_number",
    "account_name",
)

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
        normalized = content.lstrip("\ufeff").replace("\r\n", "\n")
        return list(csv.reader(io.StringIO(normalized)))
    except csv.Error as exc:
        raise ValueError("cash-flow CSV could not be parsed") from exc


def _find_header(
    rows: list[list[str]],
    aliases: dict[str, tuple[str, ...]],
    required: set[str],
    *,
    source_label: str,
) -> tuple[int, list[str], dict[str, str]] | None:
    for index, row in enumerate(rows[:30]):
        headers = [cell.strip() for cell in row]
        if not required <= header_matches(headers, aliases):
            continue
        columns = resolve_columns(headers, aliases, required, source_label=source_label)
        return index, headers, columns
    return None


def _input_kind(content: str) -> CashFlowInputKind:
    rows = _rows(content)
    if _find_header(
        rows,
        ACTIVITY_COLUMN_ALIASES,
        ACTIVITY_REQUIRED_FIELDS,
        source_label="Activity",
    ):
        return "fidelity_activity"
    if _find_header(
        rows,
        FLOW_COLUMN_ALIASES,
        REVIEWED_REQUIRED_FIELDS,
        source_label="Cash-flow",
    ):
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
    if not amount.is_finite():
        raise ValueError("Fidelity activity contains a non-finite amount")
    return -amount if negative else amount


def _run_date(raw: str) -> datetime:
    for date_format in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y"):
        try:
            return datetime.strptime(raw, date_format)
        except ValueError:
            continue
    raise ValueError("Fidelity activity contains an invalid Run Date")


def _activity_records(content: str, source_index: int) -> list[_ActivityRecord]:
    rows = _rows(content)
    header = _find_header(
        rows,
        ACTIVITY_COLUMN_ALIASES,
        ACTIVITY_REQUIRED_FIELDS,
        source_label="Activity",
    )
    if header is None:
        raise ValueError("Activity CSV does not contain the required Fidelity headers")
    header_index, headers, columns = header
    run_date_index = headers.index(columns["run_date"])
    records: list[_ActivityRecord] = []
    for row_number, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not row or not any(cell.strip() for cell in row):
            continue
        raw_date = row[run_date_index].strip() if run_date_index < len(row) else ""
        if len(row) != len(headers):
            if raw_date:
                try:
                    _run_date(raw_date)
                except ValueError:
                    continue
                raise ValueError(
                    f"Fidelity activity row {row_number} does not match the header column count"
                )
            continue
        record = dict(zip(headers, row, strict=True))
        raw_date = record[columns["run_date"]].strip()
        if not raw_date:
            continue
        run_date = _run_date(raw_date)
        amount = _amount(record[columns["amount"]])
        canonical_values = {
            canonical: record[source].strip()
            for canonical, source in columns.items()
            if canonical in ACTIVITY_IDENTITY_FIELDS
        }
        canonical_values["run_date"] = run_date.date().isoformat()
        canonical_values["amount"] = format(amount, "f") if amount is not None else ""
        records.append(
            _ActivityRecord(
                source_index=source_index,
                row_number=row_number,
                run_date=run_date,
                action=record[columns["action"]].strip(),
                symbol=record[columns["symbol"]].strip(),
                amount=amount,
                canonical_row=tuple(
                    canonical_values.get(field, "") for field in ACTIVITY_IDENTITY_FIELDS
                ),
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
