import csv
import io
import re
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime
from math import isfinite

from portfolio_analyst.ingest.tabular import header_match_count, resolve_columns
from portfolio_analyst.types import Holding, ValidationIssue

ALIASES = {
    "symbol": ("ticker",),
    "name": ("description", "security description", "name"),
    "quantity": ("shares", "qty"),
    "price": (
        "last price",
        "last price dollars",
        "price",
        "price dollars",
        "most recent price",
    ),
    "market_value": (
        "current value",
        "current value dollars",
        "market value",
        "market value dollars",
        "most recent value",
        "value",
        "value dollars",
    ),
    "cost_basis": (
        "cost basis total",
        "cost basis total dollars",
        "cost basis",
        "cost basis dollars",
        "cost",
        "total cost basis",
    ),
    "security_type": ("type", "asset type"),
    "price_as_of": ("as of date", "price date"),
}

CASH_SYMBOLS = {"CASH", "FCASH", "SPAXX", "FDRXX", "FDLXX", "SPRXX"}
ETF_SYMBOLS = {"VTI", "VXUS", "ITOT", "IXUS", "SPY", "QQQ", "ACWI", "BND", "AGG"}
UNSUPPORTED_TYPES = {"option", "annuity", "private", "short", "certificate of deposit"}


def _parse_number(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.strip().replace("$", "").replace(",", "").replace("%", "")
    cleaned = cleaned.replace("(", "-").replace(")", "")
    if cleaned.lower() in {"", "--", "n/a", "na", "unknown"}:
        return None
    try:
        parsed = float(cleaned)
    except ValueError:
        return None
    if not isfinite(parsed):
        raise ValueError("Position numeric values must be finite")
    return parsed


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    value = value.strip()
    for pattern in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    return None


def _header_index(lines: list[str]) -> int:
    best_index = 0
    best_score = -1
    for index, line in enumerate(lines[:30]):
        columns = next(csv.reader([line]))
        score = header_match_count(columns, ALIASES)
        if score > best_score:
            best_index = index
            best_score = score
    if best_score < 2:
        raise ValueError("Could not identify a Fidelity positions header row")
    return best_index


def _column_map(fieldnames: Sequence[str]) -> dict[str, str]:
    return resolve_columns(
        fieldnames,
        ALIASES,
        {"symbol", "market_value"},
        source_label="Positions",
    )


def _text(value: str | None) -> str:
    return value.strip() if value is not None else ""


def _symbol(value: str | None) -> str:
    candidate = _text(value).upper().replace("**", "")
    match = re.search(r"[A-Z0-9][A-Z0-9.\-/]{0,19}", candidate)
    return match.group(0) if match else candidate


def _is_cusip_like(value: str | None) -> bool:
    return re.fullmatch(r"[A-Z0-9]{9}", _text(value).upper().replace("**", "")) is not None


def _security_type(symbol: str, raw_type: str, name: str) -> str:
    combined = f"{raw_type} {name}".lower()
    if symbol in CASH_SYMBOLS or "money market" in combined or "cash" in combined:
        return "Cash"
    if "exchange traded" in combined or " etf" in f" {combined}" or symbol in ETF_SYMBOLS:
        return "ETF"
    if "mutual" in combined or (len(symbol) == 5 and symbol.endswith("X")):
        return "Mutual Fund"
    if "bond" in combined or "fixed income" in combined:
        return "Bond"
    if "option" in combined:
        return "Option"
    return raw_type.strip().title() if raw_type.strip() else "Stock"


def parse_fidelity_positions(content: str) -> tuple[list[Holding], list[ValidationIssue]]:
    lines = content.replace("\r\n", "\n").splitlines()
    reader = csv.DictReader(io.StringIO("\n".join(lines[_header_index(lines) :])))
    if reader.fieldnames is None:
        raise ValueError("Positions file has no header")
    columns = _column_map(reader.fieldnames)
    issues: list[ValidationIssue] = []
    grouped: dict[str, list[Holding]] = defaultdict(list)

    for row_number, row in enumerate(reader, start=2):
        raw_symbol = row.get(columns["symbol"], "")
        symbol = _symbol(raw_symbol)
        if not symbol or symbol in {"TOTAL", "ACCOUNT", "PENDING"}:
            continue
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Positions row {row_number} does not match the header column count")
        market_value = _parse_number(row.get(columns["market_value"]))
        if market_value is None:
            if _is_cusip_like(raw_symbol):
                issues.append(
                    ValidationIssue(
                        code="unvalued_cusip_like_position_excluded",
                        severity="medium",
                        message=(
                            "An unvalued CUSIP-like position was excluded from holdings-based "
                            "analytics; its value was not inferred or treated as zero."
                        ),
                        field="market_value",
                        row=row_number,
                    )
                )
                continue
            issues.append(
                ValidationIssue(
                    code="missing_market_value",
                    severity="high",
                    message=f"{symbol} has no parseable market value and was skipped.",
                    field="market_value",
                    row=row_number,
                )
            )
            continue
        name = _text(row.get(columns.get("name", ""), "")) or symbol
        raw_type = _text(row.get(columns.get("security_type", ""), ""))
        security_type = _security_type(symbol, raw_type, name)
        supported = security_type.lower() not in UNSUPPORTED_TYPES and market_value >= 0
        grouped[symbol].append(
            Holding(
                symbol=symbol,
                name=name,
                quantity=_parse_number(row.get(columns.get("quantity", ""))) or 0.0,
                price=_parse_number(row.get(columns.get("price", ""))),
                market_value=market_value,
                cost_basis=_parse_number(row.get(columns.get("cost_basis", ""))),
                security_type=security_type,
                source_security_type=raw_type or None,
                price_as_of=_parse_date(row.get(columns.get("price_as_of", ""))),
                supported=supported,
                exclusion_reason=None
                if supported
                else f"{security_type} is outside V1 model coverage",
            )
        )

    holdings: list[Holding] = []
    for symbol, rows in grouped.items():
        if len(rows) > 1:
            issues.append(
                ValidationIssue(
                    code="duplicate_symbol_aggregated",
                    severity="medium",
                    message=f"{symbol} appeared {len(rows)} times and was aggregated.",
                    field="symbol",
                )
            )
        cost_values = [item.cost_basis for item in rows]
        holdings.append(
            Holding(
                symbol=symbol,
                name=rows[0].name,
                quantity=sum(item.quantity for item in rows),
                price=rows[0].price,
                market_value=sum(item.market_value for item in rows),
                cost_basis=None
                if any(value is None for value in cost_values)
                else sum(cost_values),
                security_type=rows[0].security_type,
                source_security_type=rows[0].source_security_type,
                price_as_of=max(
                    (item.price_as_of for item in rows if item.price_as_of), default=None
                ),
                supported=all(item.supported for item in rows),
                exclusion_reason=next(
                    (item.exclusion_reason for item in rows if item.exclusion_reason), None
                ),
            )
        )

    if not holdings:
        raise ValueError("Positions file did not contain any usable holdings")
    if len(holdings) > 250:
        raise ValueError("Positions file exceeds the V1 limit of 250 normalized holdings")
    if sum(max(item.market_value, 0.0) for item in holdings) <= 0:
        raise ValueError("Positions file does not contain a positive portfolio value")
    if any(item.cost_basis is None for item in holdings):
        issues.append(
            ValidationIssue(
                code="partial_cost_basis",
                severity="medium",
                message=(
                    "One or more holdings have unknown cost basis; tax estimates remain "
                    "unavailable."
                ),
                field="cost_basis",
            )
        )
    return sorted(holdings, key=lambda item: item.market_value, reverse=True), issues


def parse_fidelity_position_files(
    contents: list[str],
) -> tuple[list[Holding], list[ValidationIssue]]:
    """Parse and combine one or more position CSVs into one normalized snapshot."""
    if not contents:
        raise ValueError("At least one Positions CSV is required")

    parsed_holdings: list[Holding] = []
    issues: list[ValidationIssue] = []
    for file_number, content in enumerate(contents, start=1):
        try:
            holdings, file_issues = parse_fidelity_positions(content)
        except ValueError as exc:
            raise ValueError(f"Positions CSV {file_number}: {exc}") from exc
        parsed_holdings.extend(holdings)
        issues.extend(file_issues)

    if len(contents) == 1:
        return parsed_holdings, issues

    grouped: dict[str, list[Holding]] = defaultdict(list)
    for holding in parsed_holdings:
        grouped[holding.symbol].append(holding)

    combined: list[Holding] = []
    for symbol, rows in grouped.items():
        if len(rows) > 1:
            issues.append(
                ValidationIssue(
                    code="duplicate_symbol_aggregated",
                    severity="medium",
                    message=(
                        f"{symbol} appeared across uploaded position files and was aggregated."
                    ),
                    field="symbol",
                )
            )
        reference = max(rows, key=lambda item: item.price_as_of or date.min)
        cost_values = [item.cost_basis for item in rows]
        combined.append(
            Holding(
                symbol=symbol,
                name=reference.name,
                quantity=sum(item.quantity for item in rows),
                price=reference.price,
                market_value=sum(item.market_value for item in rows),
                cost_basis=(
                    None
                    if any(value is None for value in cost_values)
                    else sum(value for value in cost_values if value is not None)
                ),
                security_type=reference.security_type,
                source_security_type=reference.source_security_type,
                price_as_of=max(
                    (item.price_as_of for item in rows if item.price_as_of), default=None
                ),
                supported=all(item.supported for item in rows),
                exclusion_reason=next(
                    (item.exclusion_reason for item in rows if item.exclusion_reason), None
                ),
            )
        )

    if len(combined) > 250:
        raise ValueError("Combined Positions CSVs exceed the V1 limit of 250 normalized holdings")
    if sum(max(item.market_value, 0.0) for item in combined) <= 0:
        raise ValueError("Combined Positions CSVs do not contain a positive portfolio value")
    return sorted(combined, key=lambda item: item.market_value, reverse=True), issues
