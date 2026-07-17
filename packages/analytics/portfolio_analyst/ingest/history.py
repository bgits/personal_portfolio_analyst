import csv
import io
from datetime import date
from math import isfinite

from portfolio_analyst.types import HistoryPeriod, ValidationIssue

REQUIRED = {"period_end", "beginning_value", "ending_value", "contributions", "withdrawals"}


def _number(value: str | None, *, default: float | None = None) -> float | None:
    if value is None or value.strip() in {"", "--"}:
        return default
    cleaned = value.strip().replace("$", "").replace(",", "").replace("%", "")
    try:
        parsed = float(cleaned)
    except ValueError as exc:
        raise ValueError(f"Could not parse numeric history value: {value}") from exc
    if not isfinite(parsed):
        raise ValueError("History numeric values must be finite")
    return parsed / 100 if "%" in value else parsed


def parse_monthly_history(content: str) -> tuple[list[HistoryPeriod], list[ValidationIssue]]:
    reader = csv.DictReader(io.StringIO(content.replace("\r\n", "\n")))
    fields = {field.strip().lower() for field in (reader.fieldnames or [])}
    if missing := REQUIRED - fields:
        raise ValueError(f"Missing required history columns: {', '.join(sorted(missing))}")

    periods: list[HistoryPeriod] = []
    issues: list[ValidationIssue] = []
    for row_number, row in enumerate(reader, start=2):
        normalized = {key.strip().lower(): value for key, value in row.items() if key}
        try:
            period_end = date.fromisoformat(normalized["period_end"].strip())
        except ValueError as exc:
            raise ValueError(f"History row {row_number} has an invalid period_end") from exc
        period = HistoryPeriod(
            period_end=period_end,
            beginning_value=_number(normalized["beginning_value"]) or 0.0,
            ending_value=_number(normalized["ending_value"]) or 0.0,
            contributions=_number(normalized["contributions"], default=0.0) or 0.0,
            withdrawals=_number(normalized["withdrawals"], default=0.0) or 0.0,
            fees=_number(normalized.get("fees"), default=0.0) or 0.0,
            benchmark_return=_number(normalized.get("benchmark_return")),
        )
        if period.beginning_value <= 0 or period.ending_value < 0:
            issues.append(
                ValidationIssue(
                    code="invalid_history_value",
                    severity="critical",
                    message=f"History ending {period_end} has invalid beginning or ending value.",
                    row=row_number,
                )
            )
        periods.append(period)

    if not periods:
        raise ValueError("History file did not contain any periods")

    periods.sort(key=lambda item: item.period_end)
    period_dates = [item.period_end for item in periods]
    if len(period_dates) != len(set(period_dates)):
        issues.append(
            ValidationIssue(
                code="duplicate_history_period",
                severity="critical",
                message="History contains duplicate period_end values.",
                field="period_end",
            )
        )
    for previous, current in zip(periods, periods[1:], strict=False):
        tolerance = max(25.0, previous.ending_value * 0.005)
        if abs(previous.ending_value - current.beginning_value) > tolerance:
            issues.append(
                ValidationIssue(
                    code="history_discontinuity",
                    severity="high",
                    message=(
                        f"History is discontinuous between {previous.period_end} and "
                        f"{current.period_end}."
                    ),
                    field="beginning_value",
                )
            )
    return periods, issues
