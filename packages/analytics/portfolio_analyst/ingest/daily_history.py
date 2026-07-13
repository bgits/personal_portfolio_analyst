import csv
import io
from datetime import date
from decimal import Decimal, InvalidOperation

from portfolio_analyst.types import (
    CashFlowCandidate,
    CashFlowDirection,
    CashFlowStatus,
    DailyAccountValue,
    ValidationIssue,
)

VALUE_REQUIRED = {"date", "account_value"}
FLOW_REQUIRED = {"date", "flow_amount", "direction", "status"}
FLOW_STATUSES: set[CashFlowStatus] = {
    "explicit_external_flow",
    "resolved_external_flow",
    "resolved_non_external",
    "needs_review",
}
FLOW_DIRECTIONS: set[CashFlowDirection] = {"deposit", "withdrawal", "unknown"}
EXTERNAL_STATUSES = {"explicit_external_flow", "resolved_external_flow"}


def _reader(content: str) -> csv.DictReader:
    normalized = content.lstrip("\ufeff").replace("\r\n", "\n")
    return csv.DictReader(io.StringIO(normalized))


def _fields(reader: csv.DictReader) -> set[str]:
    return {field.strip().lower() for field in (reader.fieldnames or []) if field}


def _row(row: dict[str | None, str | list[str] | None]) -> dict[str, str]:
    return {
        key.strip().lower(): value.strip()
        for key, value in row.items()
        if key is not None and isinstance(value, str)
    }


def _date(raw: str, *, row_number: int, field: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"Row {row_number} has an invalid {field}") from exc


def _decimal(raw: str, *, row_number: int, field: str, allow_blank: bool = False) -> Decimal | None:
    text = raw.strip()
    if not text or text == "--":
        if allow_blank:
            return None
        raise ValueError(f"Row {row_number} has a missing {field}")
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    text = text.replace("$", "").replace(",", "").replace("+", "").strip()
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Row {row_number} has an invalid {field}") from exc
    if not value.is_finite():
        raise ValueError(f"Row {row_number} has a non-finite {field}")
    return -value if negative else value


def parse_daily_account_values(
    content: str, *, max_calendar_gap_days: int = 4
) -> tuple[list[DailyAccountValue], list[ValidationIssue]]:
    if max_calendar_gap_days < 1:
        raise ValueError("max_calendar_gap_days must be positive")
    reader = _reader(content)
    if missing := VALUE_REQUIRED - _fields(reader):
        raise ValueError(f"Missing required daily value columns: {', '.join(sorted(missing))}")

    values: list[DailyAccountValue] = []
    issues: list[ValidationIssue] = []
    for row_number, raw_row in enumerate(reader, start=2):
        if None in raw_row:
            issues.append(
                ValidationIssue(
                    code="daily_value_row_width",
                    severity="critical",
                    message="Daily value input contains a row wider than its header.",
                    row=row_number,
                )
            )
            continue
        row = _row(raw_row)
        if not any(row.values()):
            continue
        valuation_date = _date(row.get("date", ""), row_number=row_number, field="date")
        account_value = _decimal(
            row.get("account_value", ""), row_number=row_number, field="account_value"
        )
        if account_value is None:
            raise AssertionError("account_value parser returned no value")
        if account_value <= 0:
            issues.append(
                ValidationIssue(
                    code="nonpositive_daily_value",
                    severity="critical",
                    message=f"Daily account value on {valuation_date} must be positive.",
                    field="account_value",
                    row=row_number,
                )
            )
        values.append(DailyAccountValue(valuation_date=valuation_date, account_value=account_value))

    values.sort(key=lambda item: item.valuation_date)
    dates = [item.valuation_date for item in values]
    if len(dates) != len(set(dates)):
        issues.append(
            ValidationIssue(
                code="duplicate_daily_value_date",
                severity="critical",
                message="Daily account values contain duplicate dates.",
                field="date",
            )
        )
    if len(values) < 2:
        issues.append(
            ValidationIssue(
                code="insufficient_daily_values",
                severity="high",
                message="At least two daily account values are required.",
            )
        )
    for previous, current in zip(values, values[1:], strict=False):
        gap_days = (current.valuation_date - previous.valuation_date).days
        if gap_days > max_calendar_gap_days:
            issues.append(
                ValidationIssue(
                    code="daily_value_gap",
                    severity="high",
                    message=(
                        "Daily value history has an unsupported calendar gap ending "
                        f"{current.valuation_date}."
                    ),
                    field="date",
                )
            )
    return values, issues


def parse_cash_flow_candidates(
    content: str,
) -> tuple[list[CashFlowCandidate], list[ValidationIssue]]:
    reader = _reader(content)
    if missing := FLOW_REQUIRED - _fields(reader):
        raise ValueError(f"Missing required cash-flow columns: {', '.join(sorted(missing))}")

    candidates: list[CashFlowCandidate] = []
    issues: list[ValidationIssue] = []
    for row_number, raw_row in enumerate(reader, start=2):
        if None in raw_row:
            issues.append(
                ValidationIssue(
                    code="cash_flow_row_width",
                    severity="critical",
                    message="Cash-flow input contains a row wider than its header.",
                    row=row_number,
                )
            )
            continue
        row = _row(raw_row)
        if not any(row.values()):
            continue
        flow_date = _date(row.get("date", ""), row_number=row_number, field="date")
        status_text = row.get("status", "").lower()
        direction_text = row.get("direction", "").lower()
        if status_text not in FLOW_STATUSES:
            raise ValueError(f"Row {row_number} has an unsupported cash-flow status")
        if direction_text not in FLOW_DIRECTIONS:
            raise ValueError(f"Row {row_number} has an unsupported cash-flow direction")

        status: CashFlowStatus = status_text  # type: ignore[assignment]
        direction: CashFlowDirection = direction_text  # type: ignore[assignment]
        amount = _decimal(
            row.get("flow_amount", ""),
            row_number=row_number,
            field="flow_amount",
            allow_blank=True,
        )
        timing_weight = _decimal(
            row.get("timing_weight", ""),
            row_number=row_number,
            field="timing_weight",
            allow_blank=True,
        )
        if timing_weight is not None and not Decimal(0) <= timing_weight <= Decimal(1):
            issues.append(
                ValidationIssue(
                    code="invalid_flow_timing_weight",
                    severity="critical",
                    message=f"Cash-flow timing weight on {flow_date} must be between zero and one.",
                    field="timing_weight",
                    row=row_number,
                )
            )
        if status == "needs_review":
            issues.append(
                ValidationIssue(
                    code="unresolved_cash_flow",
                    severity="high",
                    message=f"Cash-flow candidate on {flow_date} still requires review.",
                    field="status",
                    row=row_number,
                )
            )
        if status in EXTERNAL_STATUSES:
            if amount is None or amount == 0:
                issues.append(
                    ValidationIssue(
                        code="invalid_external_flow_amount",
                        severity="high",
                        message=f"External flow on {flow_date} requires a nonzero amount.",
                        field="flow_amount",
                        row=row_number,
                    )
                )
            if direction == "unknown":
                issues.append(
                    ValidationIssue(
                        code="unknown_external_flow_direction",
                        severity="high",
                        message=f"External flow on {flow_date} requires a direction.",
                        field="direction",
                        row=row_number,
                    )
                )
            if amount is not None and (
                (direction == "deposit" and amount <= 0)
                or (direction == "withdrawal" and amount >= 0)
            ):
                issues.append(
                    ValidationIssue(
                        code="external_flow_sign_mismatch",
                        severity="high",
                        message=f"External flow sign conflicts with its direction on {flow_date}.",
                        field="flow_amount",
                        row=row_number,
                    )
                )
        candidates.append(
            CashFlowCandidate(
                flow_date=flow_date,
                flow_amount=amount,
                direction=direction,
                status=status,
                timing_weight=timing_weight,
                rule=row.get("rule") or None,
                source_row=row_number,
            )
        )
    return candidates, issues
