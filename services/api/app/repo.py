import os
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

from portfolio_analyst.types import (
    BenchmarkPricePoint,
    DailyReturnPoint,
    DailyReturnSeries,
    HistoryPeriod,
    Holding,
    PortfolioRecord,
    SecurityPriceSeries,
    ValidationIssue,
)


class BenchmarkCacheMetadata(TypedDict):
    observations: int
    start_date: date
    end_date: date
    fetched_at: datetime


class SecurityPriceSyncMetadata(TypedDict):
    requested_start: date
    requested_end: date
    status: str
    issue_code: str | None
    fetched_at: datetime


class PortfolioRepository:
    def __init__(self, path: str | Path | None = None) -> None:
        configured = path or os.environ.get("PORTFOLIO_DATABASE_PATH", "data/app.sqlite3")
        self.path = Path(configured)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS portfolios (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    source_label TEXT NOT NULL,
                    snapshot_date TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    is_demo INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    name TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL,
                    market_value REAL NOT NULL,
                    cost_basis REAL,
                    security_type TEXT NOT NULL,
                    price_as_of TEXT,
                    supported INTEGER NOT NULL,
                    exclusion_reason TEXT
                );
                CREATE TABLE IF NOT EXISTS history_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    period_end TEXT NOT NULL,
                    beginning_value REAL NOT NULL,
                    ending_value REAL NOT NULL,
                    contributions REAL NOT NULL,
                    withdrawals REAL NOT NULL,
                    fees REAL NOT NULL,
                    benchmark_return REAL
                );
                CREATE TABLE IF NOT EXISTS validation_issues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    code TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    message TEXT NOT NULL,
                    field TEXT,
                    row_number INTEGER
                );
                CREATE TABLE IF NOT EXISTS daily_return_series (
                    portfolio_id TEXT PRIMARY KEY REFERENCES portfolios(id) ON DELETE CASCADE,
                    evidence_status TEXT NOT NULL,
                    methodology TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    observations INTEGER NOT NULL,
                    return_observations INTEGER NOT NULL,
                    external_flow_dates INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    annualized_volatility REAL,
                    max_drawdown REAL
                );
                CREATE TABLE IF NOT EXISTS daily_return_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    valuation_date TEXT NOT NULL,
                    account_value TEXT NOT NULL,
                    external_flow TEXT NOT NULL,
                    daily_return REAL,
                    cumulative_return REAL NOT NULL,
                    evidence_status TEXT NOT NULL,
                    UNIQUE(portfolio_id, valuation_date)
                );
                CREATE INDEX IF NOT EXISTS holdings_portfolio_idx ON holdings(portfolio_id);
                CREATE INDEX IF NOT EXISTS history_portfolio_idx ON history_periods(portfolio_id);
                CREATE INDEX IF NOT EXISTS daily_return_points_portfolio_idx
                    ON daily_return_points(portfolio_id, valuation_date);
                CREATE TABLE IF NOT EXISTS benchmark_prices (
                    symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    price_date TEXT NOT NULL,
                    adjusted_close REAL NOT NULL CHECK(adjusted_close > 0),
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider, price_date)
                );
                CREATE INDEX IF NOT EXISTS benchmark_prices_range_idx
                    ON benchmark_prices(symbol, provider, price_date);
                CREATE TABLE IF NOT EXISTS security_prices (
                    symbol TEXT NOT NULL,
                    provider_symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    price_date TEXT NOT NULL,
                    adjusted_close REAL NOT NULL CHECK(adjusted_close > 0),
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider, price_date)
                );
                CREATE INDEX IF NOT EXISTS security_prices_range_idx
                    ON security_prices(symbol, provider, price_date);
                CREATE TABLE IF NOT EXISTS security_price_syncs (
                    symbol TEXT NOT NULL,
                    provider_symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    requested_start TEXT NOT NULL,
                    requested_end TEXT NOT NULL,
                    status TEXT NOT NULL,
                    issue_code TEXT,
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider)
                );
                """
            )

    def create_portfolio(
        self,
        name: str,
        source_label: str,
        snapshot_date: date,
        holdings: list[Holding],
        history: list[HistoryPeriod],
        issues: list[ValidationIssue],
        *,
        daily_returns: DailyReturnSeries | None = None,
        is_demo: bool = False,
    ) -> PortfolioRecord:
        record = PortfolioRecord(
            id=str(uuid4()),
            name=name.strip() or "Imported Fidelity account",
            source_label=source_label,
            snapshot_date=snapshot_date,
            created_at=datetime.now(UTC),
            is_demo=is_demo,
        )
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO portfolios VALUES (?, ?, ?, ?, ?, ?)",
                (
                    record.id,
                    record.name,
                    record.source_label,
                    record.snapshot_date.isoformat(),
                    record.created_at.isoformat(),
                    int(record.is_demo),
                ),
            )
            connection.executemany(
                """
                INSERT INTO holdings (
                    portfolio_id, symbol, name, quantity, price, market_value, cost_basis,
                    security_type, price_as_of, supported, exclusion_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        record.id,
                        item.symbol,
                        item.name,
                        item.quantity,
                        item.price,
                        item.market_value,
                        item.cost_basis,
                        item.security_type,
                        item.price_as_of.isoformat() if item.price_as_of else None,
                        int(item.supported),
                        item.exclusion_reason,
                    )
                    for item in holdings
                ],
            )
            connection.executemany(
                """
                INSERT INTO history_periods (
                    portfolio_id, period_end, beginning_value, ending_value,
                    contributions, withdrawals, fees, benchmark_return
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        record.id,
                        item.period_end.isoformat(),
                        item.beginning_value,
                        item.ending_value,
                        item.contributions,
                        item.withdrawals,
                        item.fees,
                        item.benchmark_return,
                    )
                    for item in history
                ],
            )
            connection.executemany(
                """
                INSERT INTO validation_issues (
                    portfolio_id, code, severity, message, field, row_number
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (record.id, item.code, item.severity, item.message, item.field, item.row)
                    for item in issues
                ],
            )
            if daily_returns and daily_returns.available:
                if not daily_returns.start_date or not daily_returns.end_date:
                    raise ValueError("Available daily returns require a date range")
                connection.execute(
                    """
                    INSERT INTO daily_return_series (
                        portfolio_id, evidence_status, methodology, detail, observations,
                        return_observations, external_flow_dates, start_date, end_date,
                        annualized_volatility, max_drawdown
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.id,
                        daily_returns.evidence_status,
                        daily_returns.methodology,
                        daily_returns.detail,
                        daily_returns.observations,
                        daily_returns.return_observations,
                        daily_returns.external_flow_dates,
                        daily_returns.start_date.isoformat(),
                        daily_returns.end_date.isoformat(),
                        daily_returns.annualized_volatility,
                        daily_returns.max_drawdown,
                    ),
                )
                connection.executemany(
                    """
                    INSERT INTO daily_return_points (
                        portfolio_id, valuation_date, account_value, external_flow,
                        daily_return, cumulative_return, evidence_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            record.id,
                            point.valuation_date.isoformat(),
                            format(point.account_value, "f"),
                            format(point.external_flow, "f"),
                            point.daily_return,
                            point.cumulative_return,
                            point.evidence_status,
                        )
                        for point in daily_returns.points
                    ],
                )
        return record

    def list_portfolios(self) -> list[PortfolioRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM portfolios ORDER BY is_demo ASC, created_at DESC"
            ).fetchall()
        return [self._portfolio(row) for row in rows]

    def get_portfolio(self, portfolio_id: str) -> PortfolioRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM portfolios WHERE id = ?", (portfolio_id,)
            ).fetchone()
        return self._portfolio(row) if row else None

    def get_holdings(self, portfolio_id: str) -> list[Holding]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM holdings WHERE portfolio_id = ? ORDER BY market_value DESC",
                (portfolio_id,),
            ).fetchall()
        return [
            Holding(
                symbol=row["symbol"],
                name=row["name"],
                quantity=row["quantity"],
                price=row["price"],
                market_value=row["market_value"],
                cost_basis=row["cost_basis"],
                security_type=row["security_type"],
                price_as_of=date.fromisoformat(row["price_as_of"]) if row["price_as_of"] else None,
                supported=bool(row["supported"]),
                exclusion_reason=row["exclusion_reason"],
            )
            for row in rows
        ]

    def get_history(self, portfolio_id: str) -> list[HistoryPeriod]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM history_periods WHERE portfolio_id = ? ORDER BY period_end",
                (portfolio_id,),
            ).fetchall()
        return [
            HistoryPeriod(
                period_end=date.fromisoformat(row["period_end"]),
                beginning_value=row["beginning_value"],
                ending_value=row["ending_value"],
                contributions=row["contributions"],
                withdrawals=row["withdrawals"],
                fees=row["fees"],
                benchmark_return=row["benchmark_return"],
            )
            for row in rows
        ]

    def get_issues(self, portfolio_id: str) -> list[ValidationIssue]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM validation_issues WHERE portfolio_id = ? ORDER BY id",
                (portfolio_id,),
            ).fetchall()
        return [
            ValidationIssue(
                code=row["code"],
                severity=row["severity"],
                message=row["message"],
                field=row["field"],
                row=row["row_number"],
            )
            for row in rows
        ]

    def get_daily_returns(self, portfolio_id: str) -> DailyReturnSeries | None:
        with self._connect() as connection:
            summary = connection.execute(
                "SELECT * FROM daily_return_series WHERE portfolio_id = ?", (portfolio_id,)
            ).fetchone()
            if summary is None:
                return None
            rows = connection.execute(
                """
                SELECT * FROM daily_return_points
                WHERE portfolio_id = ? ORDER BY valuation_date
                """,
                (portfolio_id,),
            ).fetchall()
        return DailyReturnSeries(
            available=True,
            evidence_status=summary["evidence_status"],
            methodology=summary["methodology"],
            detail=summary["detail"],
            observations=summary["observations"],
            return_observations=summary["return_observations"],
            external_flow_dates=summary["external_flow_dates"],
            start_date=date.fromisoformat(summary["start_date"]),
            end_date=date.fromisoformat(summary["end_date"]),
            annualized_volatility=summary["annualized_volatility"],
            max_drawdown=summary["max_drawdown"],
            points=[
                DailyReturnPoint(
                    valuation_date=date.fromisoformat(row["valuation_date"]),
                    account_value=row["account_value"],
                    external_flow=row["external_flow"],
                    daily_return=row["daily_return"],
                    cumulative_return=row["cumulative_return"],
                    evidence_status=row["evidence_status"],
                )
                for row in rows
            ],
        )

    def get_daily_return_date_range(self) -> tuple[date, date] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT MIN(start_date) AS start_date, MAX(end_date) AS end_date "
                "FROM daily_return_series"
            ).fetchone()
        if not row or not row["start_date"] or not row["end_date"]:
            return None
        return date.fromisoformat(row["start_date"]), date.fromisoformat(row["end_date"])

    def upsert_benchmark_prices(
        self,
        symbol: str,
        provider: str,
        points: list[BenchmarkPricePoint],
    ) -> None:
        fetched_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO benchmark_prices (
                    symbol, provider, price_date, adjusted_close, fetched_at
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(symbol, provider, price_date) DO UPDATE SET
                    adjusted_close = excluded.adjusted_close,
                    fetched_at = excluded.fetched_at
                """,
                [
                    (
                        symbol,
                        provider,
                        point.price_date.isoformat(),
                        point.adjusted_close,
                        fetched_at,
                    )
                    for point in points
                ],
            )

    def get_benchmark_prices(
        self,
        symbol: str,
        provider: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT price_date, adjusted_close FROM benchmark_prices
                WHERE symbol = ? AND provider = ? AND price_date BETWEEN ? AND ?
                ORDER BY price_date
                """,
                (symbol, provider, start_date.isoformat(), end_date.isoformat()),
            ).fetchall()
        return [
            BenchmarkPricePoint(
                price_date=date.fromisoformat(row["price_date"]),
                adjusted_close=row["adjusted_close"],
            )
            for row in rows
        ]

    def get_benchmark_cache_metadata(
        self,
        symbol: str,
        provider: str,
    ) -> BenchmarkCacheMetadata | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS observations, MIN(price_date) AS start_date,
                    MAX(price_date) AS end_date, MAX(fetched_at) AS fetched_at
                FROM benchmark_prices WHERE symbol = ? AND provider = ?
                """,
                (symbol, provider),
            ).fetchone()
        if not row or not row["observations"]:
            return None
        return BenchmarkCacheMetadata(
            observations=row["observations"],
            start_date=date.fromisoformat(row["start_date"]),
            end_date=date.fromisoformat(row["end_date"]),
            fetched_at=datetime.fromisoformat(row["fetched_at"]),
        )

    def upsert_security_prices(
        self,
        symbol: str,
        provider_symbol: str,
        provider: str,
        points: list[BenchmarkPricePoint],
    ) -> None:
        fetched_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO security_prices (
                    symbol, provider_symbol, provider, price_date, adjusted_close, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, provider, price_date) DO UPDATE SET
                    provider_symbol = excluded.provider_symbol,
                    adjusted_close = excluded.adjusted_close,
                    fetched_at = excluded.fetched_at
                """,
                [
                    (
                        symbol,
                        provider_symbol,
                        provider,
                        point.price_date.isoformat(),
                        point.adjusted_close,
                        fetched_at,
                    )
                    for point in points
                ],
            )

    def record_security_price_sync(
        self,
        symbol: str,
        provider_symbol: str,
        provider: str,
        requested_start: date,
        requested_end: date,
        status: str,
        issue_code: str | None = None,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO security_price_syncs (
                    symbol, provider_symbol, provider, requested_start, requested_end,
                    status, issue_code, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, provider) DO UPDATE SET
                    provider_symbol = excluded.provider_symbol,
                    requested_start = excluded.requested_start,
                    requested_end = excluded.requested_end,
                    status = excluded.status,
                    issue_code = excluded.issue_code,
                    fetched_at = excluded.fetched_at
                """,
                (
                    symbol,
                    provider_symbol,
                    provider,
                    requested_start.isoformat(),
                    requested_end.isoformat(),
                    status,
                    issue_code,
                    datetime.now(UTC).isoformat(),
                ),
            )

    def get_security_price_sync_metadata(
        self,
        symbol: str,
        provider: str,
    ) -> SecurityPriceSyncMetadata | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT requested_start, requested_end, status, issue_code, fetched_at
                FROM security_price_syncs WHERE symbol = ? AND provider = ?
                """,
                (symbol, provider),
            ).fetchone()
        if row is None:
            return None
        return SecurityPriceSyncMetadata(
            requested_start=date.fromisoformat(row["requested_start"]),
            requested_end=date.fromisoformat(row["requested_end"]),
            status=row["status"],
            issue_code=row["issue_code"],
            fetched_at=datetime.fromisoformat(row["fetched_at"]),
        )

    def get_security_price_series(
        self,
        symbols: list[str],
        provider: str,
        start_date: date,
        end_date: date,
    ) -> list[SecurityPriceSeries]:
        series: list[SecurityPriceSeries] = []
        with self._connect() as connection:
            for symbol in symbols:
                rows = connection.execute(
                    """
                    SELECT provider_symbol, price_date, adjusted_close
                    FROM security_prices
                    WHERE symbol = ? AND provider = ? AND price_date BETWEEN ? AND ?
                    ORDER BY price_date
                    """,
                    (symbol, provider, start_date.isoformat(), end_date.isoformat()),
                ).fetchall()
                if not rows:
                    continue
                series.append(
                    SecurityPriceSeries(
                        symbol=symbol,
                        provider_symbol=rows[0]["provider_symbol"],
                        provider=provider,
                        points=[
                            BenchmarkPricePoint(
                                price_date=date.fromisoformat(row["price_date"]),
                                adjusted_close=row["adjusted_close"],
                            )
                            for row in rows
                        ],
                    )
                )
        return series

    @staticmethod
    def _portfolio(row: sqlite3.Row) -> PortfolioRecord:
        return PortfolioRecord(
            id=row["id"],
            name=row["name"],
            source_label=row["source_label"],
            snapshot_date=date.fromisoformat(row["snapshot_date"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            is_demo=bool(row["is_demo"]),
        )
