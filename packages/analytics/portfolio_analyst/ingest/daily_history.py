import csv
import io
import json
import math
import re
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

from portfolio_analyst.ingest.tabular import normalize_field_name, resolve_columns
from portfolio_analyst.types import (
    CashFlowCandidate,
    CashFlowDirection,
    CashFlowStatus,
    DailyAccountValue,
    ValidationIssue,
)

VALUE_REQUIRED = {"date", "account_value"}
FLOW_REQUIRED = {"date", "flow_amount", "direction", "status"}
VALUE_COLUMN_ALIASES = {
    "date": ("valuation date",),
    "account_value": ("account value", "balance value"),
}
FLOW_COLUMN_ALIASES = {
    "date": ("flow date",),
    "flow_amount": ("flow amount",),
    "direction": (),
    "status": (),
    "timing_weight": ("timing weight",),
    "rule": (),
}
BALANCE_OBSERVATION_ALIASES = {
    "date": ("balance date",),
    "value": ("account value", "balance value"),
}
FLOW_STATUSES: set[CashFlowStatus] = {
    "explicit_external_flow",
    "resolved_external_flow",
    "resolved_non_external",
    "needs_review",
}
FLOW_DIRECTIONS: set[CashFlowDirection] = {"deposit", "withdrawal", "unknown"}
EXTERNAL_STATUSES = {"explicit_external_flow", "resolved_external_flow"}
ISO_DATE_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[T\s].*)?$")


def _reader(content: str) -> csv.DictReader:
    normalized = content.lstrip("\ufeff").replace("\r\n", "\n")
    return csv.DictReader(io.StringIO(normalized))


def _row(row: dict[str | None, str | list[str] | None], columns: dict[str, str]) -> dict[str, str]:
    return {
        canonical: value.strip() if isinstance(value, str) else ""
        for canonical, source in columns.items()
        if (value := row.get(source)) is None or isinstance(value, str)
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


def _balance_date(raw: object, *, observation: int) -> date:
    if isinstance(raw, bool) or raw is None:
        raise ValueError(f"BalanceHistory observation {observation} has an invalid date")
    if isinstance(raw, (int, float, Decimal)):
        timestamp = float(raw)
        if not math.isfinite(timestamp):
            raise ValueError(f"BalanceHistory observation {observation} has an invalid date")
        if abs(timestamp) >= 100_000_000_000:
            timestamp /= 1000
        try:
            return datetime.fromtimestamp(timestamp, tz=UTC).date()
        except (OverflowError, OSError, ValueError) as exc:
            raise ValueError(
                f"BalanceHistory observation {observation} has an invalid date"
            ) from exc
    if not isinstance(raw, str):
        raise ValueError(f"BalanceHistory observation {observation} has an invalid date")

    text = raw.strip()
    if match := ISO_DATE_PREFIX.fullmatch(text):
        try:
            return date.fromisoformat(match.group(1))
        except ValueError as exc:
            raise ValueError(
                f"BalanceHistory observation {observation} has an invalid date"
            ) from exc
    if re.fullmatch(r"-?\d+(?:\.\d+)?", text):
        return _balance_date(Decimal(text), observation=observation)
    for format_string in ("%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, format_string).date()
        except ValueError:
            pass
    raise ValueError(f"BalanceHistory observation {observation} has an invalid date")


def _balance_value(raw: object, *, observation: int) -> Decimal:
    if isinstance(raw, bool) or raw is None:
        raise ValueError(f"BalanceHistory observation {observation} has an invalid value")
    if isinstance(raw, (int, float, Decimal)):
        text = str(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        negative = text.startswith("(") and text.endswith(")")
        if negative:
            text = text[1:-1]
        text = text.replace("$", "").replace(",", "").strip()
        if negative:
            text = f"-{text}"
    else:
        raise ValueError(f"BalanceHistory observation {observation} has an invalid value")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"BalanceHistory observation {observation} has an invalid value") from exc
    if not value.is_finite():
        raise ValueError(f"BalanceHistory observation {observation} has an invalid value")
    return value


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"BalanceHistory JSON contains a duplicate object field: {key}")
        result[key] = value
    return result


def _find_balance_lists(payload: object) -> list[list[object]]:
    found: list[list[object]] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            balance_keys = [
                key
                for key in node
                if isinstance(key, str) and normalize_field_name(key) == "balances"
            ]
            if len(balance_keys) > 1:
                raise ValueError(
                    "BalanceHistory JSON contains multiple balances fields after case and "
                    "formatting normalization"
                )
            balances = node[balance_keys[0]] if balance_keys else None
            if isinstance(balances, list) and balances:
                found.append(balances)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(payload)
    return found


def _daily_value_issues(
    values: list[DailyAccountValue], *, max_calendar_gap_days: int
) -> list[ValidationIssue]:
    values.sort(key=lambda item: item.valuation_date)
    issues: list[ValidationIssue] = []
    for row_number, item in enumerate(values, start=2):
        if item.account_value <= 0:
            issues.append(
                ValidationIssue(
                    code="nonpositive_daily_value",
                    severity="critical",
                    message=(f"Daily account value on {item.valuation_date} must be positive."),
                    field="account_value",
                    row=row_number,
                )
            )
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
    return issues


def parse_daily_account_values(
    content: str, *, max_calendar_gap_days: int = 4
) -> tuple[list[DailyAccountValue], list[ValidationIssue]]:
    if max_calendar_gap_days < 1:
        raise ValueError("max_calendar_gap_days must be positive")
    reader = _reader(content)
    columns = resolve_columns(
        reader.fieldnames or [],
        VALUE_COLUMN_ALIASES,
        VALUE_REQUIRED,
        source_label="Daily value",
    )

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
        row = _row(raw_row, columns)
        if not any(row.values()):
            continue
        valuation_date = _date(row.get("date", ""), row_number=row_number, field="date")
        account_value = _decimal(
            row.get("account_value", ""), row_number=row_number, field="account_value"
        )
        if account_value is None:
            raise AssertionError("account_value parser returned no value")
        values.append(DailyAccountValue(valuation_date=valuation_date, account_value=account_value))
    issues.extend(_daily_value_issues(values, max_calendar_gap_days=max_calendar_gap_days))
    return values, issues


def parse_fidelity_balance_history(
    content: str, *, max_calendar_gap_days: int = 4
) -> tuple[list[DailyAccountValue], list[ValidationIssue]]:
    """Parse a response-only Fidelity BalanceHistory JSON payload."""
    if max_calendar_gap_days < 1:
        raise ValueError("max_calendar_gap_days must be positive")
    try:
        payload = json.loads(
            content,
            parse_float=Decimal,
            parse_int=Decimal,
            object_pairs_hook=_unique_json_object,
        )
    except json.JSONDecodeError as exc:
        raise ValueError("BalanceHistory paste must be valid JSON") from exc

    candidates = _find_balance_lists(payload)
    if not candidates:
        raise ValueError(
            "BalanceHistory JSON must contain a balances array with date and value fields"
        )

    valid_candidates: list[list[DailyAccountValue]] = []
    errors: list[str] = []
    for candidate_index, rows in enumerate(candidates, start=1):
        try:
            values: list[DailyAccountValue] = []
            for index, row in enumerate(rows, start=1):
                if not isinstance(row, dict):
                    raise ValueError(f"BalanceHistory observation {index} must be a JSON object")
                columns = resolve_columns(
                    list(row),
                    BALANCE_OBSERVATION_ALIASES,
                    {"date", "value"},
                    source_label=f"BalanceHistory observation {index}",
                )
                values.append(
                    DailyAccountValue(
                        valuation_date=_balance_date(row[columns["date"]], observation=index),
                        account_value=_balance_value(row[columns["value"]], observation=index),
                    )
                )
            valid_candidates.append(values)
        except ValueError as exc:
            errors.append(f"candidate {candidate_index}: {exc}")
    if not valid_candidates:
        raise ValueError(f"BalanceHistory observations failed validation: {'; '.join(errors)}")

    values = max(valid_candidates, key=len)
    issues = _daily_value_issues(values, max_calendar_gap_days=max_calendar_gap_days)
    return values, issues


def parse_cash_flow_candidates(
    content: str,
) -> tuple[list[CashFlowCandidate], list[ValidationIssue]]:
    reader = _reader(content)
    columns = resolve_columns(
        reader.fieldnames or [],
        FLOW_COLUMN_ALIASES,
        FLOW_REQUIRED,
        source_label="Cash-flow",
    )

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
        row = _row(raw_row, columns)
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


def parse_cash_flow_candidate_files(
    contents: list[str],
) -> tuple[list[CashFlowCandidate], list[ValidationIssue]]:
    """Parse and concatenate reviewed cash-flow evidence from multiple CSV windows."""
    if not contents:
        raise ValueError("At least one reviewed cash-flow CSV is required")

    candidates: list[CashFlowCandidate] = []
    issues: list[ValidationIssue] = []
    for file_number, content in enumerate(contents, start=1):
        try:
            file_candidates, file_issues = parse_cash_flow_candidates(content)
        except ValueError as exc:
            raise ValueError(f"Cash-flow CSV {file_number}: {exc}") from exc
        candidates.extend(file_candidates)
        issues.extend(file_issues)
    return candidates, issues
