from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import lru_cache
from importlib.resources import files
from math import isfinite

from portfolio_analyst.analysis.factor_public_sources import PublicFactorObservation
from portfolio_analyst.types import BenchmarkPricePoint

from app.factor_data.public_sources import PublicFactorDataset

BUNDLED_DEMO_HISTORY_VERSION = "tiingo_adjusted_returns_through_20260710_v1"
BUNDLED_DEMO_FACTOR_VERSION = "ff5_momentum_through_20260529_demo_snapshot_v1"
BUNDLED_DEMO_PROVIDER = "tiingo_demo_snapshot"
BUNDLED_DEMO_SOURCE_LABEL = "Data sourced by Tiingo"
BUNDLED_DEMO_FACTOR_SOURCE_LABEL = "Kenneth R. French Data Library FF5 plus momentum"
BUNDLED_DEMO_START = date(2023, 7, 3)
BUNDLED_DEMO_END = date(2026, 7, 10)
BUNDLED_DEMO_FACTOR_END = date(2026, 5, 29)
BUNDLED_DEMO_SNAPSHOT_DATE = date(2026, 7, 19)

_DEMO_HOLDING_SYMBOLS = (
    "CLS",
    "VTI",
    "VXUS",
    "MSFT",
    "BRK.B",
    "AVGO",
    "QQQ",
)
_PASSIVE_PROXY_SYMBOLS = ("SPY", "IWM", "IVE", "IVW", "QUAL", "MTUM", "USMV", "VYM")
BUNDLED_DEMO_PRICE_SYMBOLS = tuple(dict.fromkeys((*_DEMO_HOLDING_SYMBOLS, *_PASSIVE_PROXY_SYMBOLS)))
_EXPECTED_MARKET_ROWS = 758
_EXPECTED_FACTOR_ROWS = 730
_MARKET_FIELDS = ("date", *BUNDLED_DEMO_PRICE_SYMBOLS)
_FACTOR_FIELDS = (
    "date",
    "market_excess",
    "size",
    "value",
    "profitability",
    "investment",
    "risk_free",
    "momentum",
)


@dataclass(frozen=True)
class _ReturnRow:
    observation_date: date
    values: dict[str, float]


def _data_rows(filename: str) -> list[dict[str, str]]:
    resource = files("app").joinpath("data", filename)
    with resource.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        fields = tuple(reader.fieldnames or ())
    expected = _MARKET_FIELDS if filename == "demo_market_returns.csv" else _FACTOR_FIELDS
    if fields != expected:
        raise RuntimeError(f"Bundled demo snapshot {filename} has an unexpected schema")
    return rows


def _numeric_value(raw: str | None, *, filename: str, field: str) -> float:
    try:
        value = float(raw or "")
    except ValueError as exc:
        raise RuntimeError(f"Bundled demo snapshot {filename} has an invalid {field}") from exc
    if not isfinite(value):
        raise RuntimeError(f"Bundled demo snapshot {filename} has a non-finite {field}")
    return value


@lru_cache(maxsize=1)
def _market_return_rows() -> tuple[_ReturnRow, ...]:
    filename = "demo_market_returns.csv"
    output: list[_ReturnRow] = []
    for row in _data_rows(filename):
        try:
            observation_date = date.fromisoformat(row["date"])
        except (KeyError, ValueError) as exc:
            raise RuntimeError(f"Bundled demo snapshot {filename} has an invalid date") from exc
        values = {
            symbol: _numeric_value(row[symbol], filename=filename, field=symbol)
            for symbol in BUNDLED_DEMO_PRICE_SYMBOLS
        }
        if any(value <= -1.0 for value in values.values()):
            raise RuntimeError(f"Bundled demo snapshot {filename} has an invalid simple return")
        output.append(_ReturnRow(observation_date=observation_date, values=values))
    dates = [row.observation_date for row in output]
    if (
        len(output) != _EXPECTED_MARKET_ROWS
        or dates != sorted(set(dates))
        or dates[0] != BUNDLED_DEMO_START
        or dates[-1] != BUNDLED_DEMO_END
        or any(value != 0.0 for value in output[0].values.values())
    ):
        raise RuntimeError("Bundled Tiingo-derived demo returns failed their completeness gate")
    return tuple(output)


BUNDLED_DEMO_DATES = tuple(row.observation_date for row in _market_return_rows())


@lru_cache(maxsize=1)
def _bundled_price_matrix() -> dict[str, tuple[BenchmarkPricePoint, ...]]:
    prices = {symbol: 100.0 for symbol in BUNDLED_DEMO_PRICE_SYMBOLS}
    rows = {symbol: [] for symbol in BUNDLED_DEMO_PRICE_SYMBOLS}
    for return_row in _market_return_rows():
        for symbol in BUNDLED_DEMO_PRICE_SYMBOLS:
            prices[symbol] *= 1.0 + return_row.values[symbol]
            rows[symbol].append(
                BenchmarkPricePoint(
                    price_date=return_row.observation_date,
                    adjusted_close=prices[symbol],
                )
            )
    return {symbol: tuple(points) for symbol, points in rows.items()}


def bundled_demo_prices(
    symbol: str,
    start_date: date = BUNDLED_DEMO_START,
    end_date: date = BUNDLED_DEMO_END,
) -> list[BenchmarkPricePoint]:
    try:
        points = _bundled_price_matrix()[symbol]
    except KeyError as exc:
        raise ValueError(f"No bundled observed demo history exists for {symbol}") from exc
    return [point for point in points if start_date <= point.price_date <= end_date]


class BundledDemoPriceProvider:
    provider_name = BUNDLED_DEMO_PROVIDER

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        return bundled_demo_prices(symbol, start_date, end_date)


@lru_cache(maxsize=1)
def _factor_points() -> tuple[PublicFactorObservation, ...]:
    filename = "demo_factor_returns.csv"
    points: list[PublicFactorObservation] = []
    for row in _data_rows(filename):
        try:
            observation_date = date.fromisoformat(row["date"])
        except (KeyError, ValueError) as exc:
            raise RuntimeError(f"Bundled demo snapshot {filename} has an invalid date") from exc
        values = {
            field: _numeric_value(row[field], filename=filename, field=field)
            for field in _FACTOR_FIELDS[1:]
        }
        points.append(PublicFactorObservation(observation_date=observation_date, **values))
    dates = [point.observation_date for point in points]
    if (
        len(points) != _EXPECTED_FACTOR_ROWS
        or dates != sorted(set(dates))
        or dates[0] != BUNDLED_DEMO_START
        or dates[-1] != BUNDLED_DEMO_FACTOR_END
    ):
        raise RuntimeError("Bundled public factor returns failed their completeness gate")
    return tuple(points)


class BundledDemoFactorSource:
    def fetch_daily_factors(self) -> PublicFactorDataset:
        return PublicFactorDataset(
            points=list(_factor_points()),
            source_version=BUNDLED_DEMO_FACTOR_VERSION,
            as_of_date=BUNDLED_DEMO_FACTOR_END,
            retrieved_at=datetime.combine(
                BUNDLED_DEMO_SNAPSHOT_DATE,
                datetime.min.time(),
                tzinfo=UTC,
            ),
        )
