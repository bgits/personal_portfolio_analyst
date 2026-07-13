import os
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

from portfolio_analyst.types import HistoryPeriod, Holding, PortfolioRecord, ValidationIssue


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
                CREATE INDEX IF NOT EXISTS holdings_portfolio_idx ON holdings(portfolio_id);
                CREATE INDEX IF NOT EXISTS history_portfolio_idx ON history_periods(portfolio_id);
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
