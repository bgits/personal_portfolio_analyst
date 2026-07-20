from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import TypeAlias

CsvCell: TypeAlias = str | int | float | Decimal | date | datetime | bool | None


def spreadsheet_safe_cell(value: str) -> str:
    if re.match(r"^\s*[=+\-@]", value):
        return f"'{value}"
    return value


def format_cell(value: CsvCell) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, float):
        return format(value, ".15g")
    if isinstance(value, int):
        return str(value)
    return spreadsheet_safe_cell(value)


def joined_text(values: Iterable[object]) -> str:
    return "; ".join(str(value) for value in values)


def build_csv(headers: Sequence[str], rows: Iterable[Sequence[CsvCell]]) -> str:
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([format_cell(value) for value in row])
    return output.getvalue()
