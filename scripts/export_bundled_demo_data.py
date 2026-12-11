#!/usr/bin/env python3
"""Export third-party return snapshots after explicit redistribution-rights review."""

from __future__ import annotations

import argparse
import csv
import sqlite3
import tempfile
from collections.abc import Iterable, Sequence
from contextlib import closing
from datetime import date
from pathlib import Path

import httpx
from app.factor_data.public_sources import FrenchFactorReturnSource

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RETURN_OUTPUT = ROOT / "services/api/app/data/demo_market_returns.csv"
DEFAULT_FACTOR_OUTPUT = ROOT / "services/api/app/data/demo_factor_returns.csv"
START_DATE = date(2023, 7, 3)
END_DATE = date(2026, 7, 10)
SYMBOLS = (
    "CLS",
    "VTI",
    "VXUS",
    "MSFT",
    "BRK.B",
    "AVGO",
    "QQQ",
    "SPY",
    "IWM",
    "IVE",
    "IVW",
    "QUAL",
    "MTUM",
    "USMV",
    "VYM",
)


def _atomic_csv_write(path: Path, rows: Iterable[Sequence[object]], *, overwrite: bool) -> None:
    if path.exists() and not overwrite:
        raise SystemExit(f"Refusing to overwrite {path}; pass --overwrite after review")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary = Path(handle.name)
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerows(rows)
    temporary.replace(path)


def _market_return_rows(database: Path) -> list[list[object]]:
    uri = f"file:{database.resolve()}?mode=ro"
    placeholders = ",".join("?" for _ in SYMBOLS)
    query = f"""
        SELECT symbol, price_date, adjusted_close
        FROM benchmark_prices
        WHERE provider = 'tiingo'
          AND symbol IN ({placeholders})
          AND price_date BETWEEN ? AND ?
        ORDER BY price_date, symbol
    """
    with closing(sqlite3.connect(uri, uri=True)) as connection, connection:
        records = connection.execute(
            query,
            (*SYMBOLS, START_DATE.isoformat(), END_DATE.isoformat()),
        ).fetchall()

    by_date: dict[date, dict[str, float]] = {}
    for symbol, raw_date, adjusted_close in records:
        by_date.setdefault(date.fromisoformat(raw_date), {})[symbol] = float(adjusted_close)
    dates = sorted(by_date)
    if not dates or dates[0] != START_DATE or dates[-1] != END_DATE:
        raise SystemExit("The Tiingo demo matrix does not cover the frozen date interval")
    if any(set(by_date[day]) != set(SYMBOLS) for day in dates):
        raise SystemExit("The Tiingo demo matrix is not complete on one shared date axis")

    output: list[list[object]] = [["date", *SYMBOLS]]
    previous: dict[str, float] | None = None
    for day in dates:
        prices = by_date[day]
        returns = (
            [0.0 for _ in SYMBOLS]
            if previous is None
            else [prices[symbol] / previous[symbol] - 1.0 for symbol in SYMBOLS]
        )
        output.append([day.isoformat(), *(f"{value:.12f}" for value in returns)])
        previous = prices
    return output


def _factor_return_rows() -> list[list[object]]:
    with httpx.Client(follow_redirects=False) as client:
        dataset = FrenchFactorReturnSource(client=client).fetch_daily_factors()
    points = [point for point in dataset.points if START_DATE <= point.observation_date <= END_DATE]
    if not points or points[0].observation_date != START_DATE:
        raise SystemExit("The public factor snapshot does not reach the demo start date")
    output: list[list[object]] = [
        [
            "date",
            "market_excess",
            "size",
            "value",
            "profitability",
            "investment",
            "risk_free",
            "momentum",
        ]
    ]
    for point in points:
        output.append(
            [
                point.observation_date.isoformat(),
                *(
                    f"{value:.8f}"
                    for value in (
                        point.market_excess,
                        point.size,
                        point.value,
                        point.profitability,
                        point.investment,
                        point.risk_free,
                        point.momentum,
                    )
                ),
            ]
        )
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "database",
        type=Path,
        help="SQLite cache containing normalized Tiingo rows",
    )
    parser.add_argument("--returns-output", type=Path, default=DEFAULT_RETURN_OUTPUT)
    parser.add_argument("--factors-output", type=Path, default=DEFAULT_FACTOR_OUTPUT)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--confirm-third-party-redistribution-rights",
        action="store_true",
        help=(
            "Confirm documented redistribution rights for the Tiingo-derived market data "
            "and the Kenneth R. French factor data"
        ),
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if not args.confirm_third_party_redistribution_rights:
        raise SystemExit(
            "Pass --confirm-third-party-redistribution-rights only after documenting "
            "redistribution permission for both bundled sources"
        )
    _atomic_csv_write(
        args.returns_output,
        _market_return_rows(args.database),
        overwrite=args.overwrite,
    )
    _atomic_csv_write(
        args.factors_output,
        _factor_return_rows(),
        overwrite=args.overwrite,
    )
    print(f"Wrote {args.returns_output}")
    print(f"Wrote {args.factors_output}")


if __name__ == "__main__":
    main()
