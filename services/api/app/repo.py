from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict
from uuid import uuid4

from portfolio_analyst.analysis.passive_replica import (
    passive_replica_comparison_metrics,
    passive_replica_with_derived_volatility_match,
)
from portfolio_analyst.private_paths import (
    PrivatePathError,
    secure_file_mode,
    validate_private_path,
)
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    DailyReturnPoint,
    DailyReturnSeries,
    DashboardData,
    FactorCompilation,
    FactorCompilationIssue,
    FactorCompilationProgress,
    FactorCompilationStage,
    FactorCompilationStatus,
    FactorExposureVector,
    FactorModelEvidence,
    HistoryPeriod,
    Holding,
    PassiveReplicaAnalysis,
    PassiveReplicaCompilation,
    PassiveReplicaCompilationIssue,
    PassiveReplicaCompilationProgress,
    PassiveReplicaCompilationStage,
    PortfolioRecord,
    SecurityFactorProfile,
    SecurityHistoryJob,
    SecurityHistoryJobProgress,
    SecurityPriceSeries,
    ValidationIssue,
)

from app.factor_data.fingerprint import holdings_fingerprint
from app.schema import SCHEMA_SQL
from app.stored_payloads import decode_stored_payload, encode_stored_payload

if TYPE_CHECKING:
    from portfolio_analyst.analysis.factor_public_sources import MarketObservation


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


MarketPriceCacheMetadata = BenchmarkCacheMetadata


class ProviderRequestReservation(TypedDict):
    permitted: bool
    hourly_requests: int
    daily_requests: int
    retry_at: datetime | None


class ProviderQuotaWindow(TypedDict):
    hourly_window_start: datetime
    hourly_requests: int
    daily_window_start: datetime
    daily_requests: int
    blocked_until: datetime | None


@dataclass(frozen=True)
class PortfolioDashboardInputs:
    """Snapshot-bound inputs used to build one dashboard revision."""

    portfolio: PortfolioRecord
    holdings: list[Holding]
    history: list[HistoryPeriod]
    issues: list[ValidationIssue]
    daily_returns: DailyReturnSeries | None
    factor_model: FactorModelEvidence | None
    passive_replica: PassiveReplicaAnalysis | None
    factor_compilation: FactorCompilation | None
    passive_replica_compilation: PassiveReplicaCompilation | None
    security_history_job: SecurityHistoryJob | None
    frontier_candidates: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class StoredDemoHistoryWindow:
    requested_start_date: date
    requested_end_date: date
    start_date: date
    end_date: date


class ActiveFactorCompilationError(RuntimeError):
    """Manual evidence cannot race an active automated replacement."""


class PortfolioRevisionConflictError(RuntimeError):
    """A portfolio changed after an update preflight was prepared."""


class FactorCompilationTransitionError(RuntimeError):
    """A factor job changed state or ownership before an attempted transition."""


class FactorCompilationSnapshotChangedError(RuntimeError):
    """The persisted portfolio no longer matches the job's immutable input snapshot."""


class PassiveReplicaCompilationTransitionError(RuntimeError):
    """A passive-replica run changed state or ownership before a transition."""


class SecurityHistoryJobTransitionError(RuntimeError):
    """A security-history worker lost its durable job or lease."""


FACTOR_COMPILATION_LEASE_SECONDS = 120
PASSIVE_REPLICA_COMPILATION_LEASE_SECONDS = 180
SECURITY_HISTORY_JOB_LEASE_SECONDS = 180
LEASED_FACTOR_COMPILATION_STATUSES = ("queued", "running")
TERMINAL_FACTOR_COMPILATION_STATUSES = ("ready", "blocked", "failed")
LEGACY_ANALYSIS_FACTOR_ISSUE_CODES = {
    "provider_not_configured",
    "tiingo_eod_only",
    "fundamentals_source_unavailable",
    "reference_universe_unavailable",
    "fund_lookthrough_unavailable",
}
LEGACY_REBALANCE_FACTOR_ISSUE_CODES = {"completion_sleeves_unavailable"}
FACTOR_COMPILATION_STAGE_ORDER = {
    "queued": 0,
    "provider_preflight": 1,
    "provider_request": 2,
    "validation": 3,
    "persistence": 4,
    "complete": 5,
}


def _validate_factor_status_transition(
    current: FactorCompilation,
    status: FactorCompilationStatus,
    worker_token: str | None,
    persisted_worker_token: str | None,
    owns_live_lease: bool,
) -> None:
    if current.status in TERMINAL_FACTOR_COMPILATION_STATUSES:
        raise FactorCompilationTransitionError("Terminal factor compilations cannot transition")
    if status == "ready":
        raise FactorCompilationTransitionError(
            "Ready transitions must use atomic factor-model completion"
        )
    if current.status == "queued":
        if status not in {"blocked", "failed"} or worker_token is not None:
            raise FactorCompilationTransitionError(
                "Queued factor compilations must be claimed before running"
            )
        return
    if current.status != "running":
        raise FactorCompilationTransitionError("Unknown factor compilation state")
    if status not in {"running", "blocked", "failed"}:
        raise FactorCompilationTransitionError("Illegal running-job transition")
    if not worker_token or persisted_worker_token != worker_token:
        raise FactorCompilationTransitionError("Factor compilation worker ownership changed")
    if not owns_live_lease:
        raise FactorCompilationTransitionError("Factor compilation lease expired")


def _validate_factor_stage_transition(
    current: FactorCompilation,
    status: FactorCompilationStatus,
    stage: FactorCompilationStage,
) -> None:
    if FACTOR_COMPILATION_STAGE_ORDER[stage] < FACTOR_COMPILATION_STAGE_ORDER[current.stage]:
        raise FactorCompilationTransitionError("Factor compilation stages cannot move backwards")
    if status != "running" and stage == "complete":
        raise FactorCompilationTransitionError(
            "Only a successful atomic completion may use the complete stage"
        )


class PortfolioRepository:
    def __init__(self, path: str | Path | None = None) -> None:
        configured = path or os.environ.get("PORTFOLIO_DATABASE_PATH", "data/app.sqlite3")
        try:
            self.path = validate_private_path(
                configured,
                label="portfolio_database",
                allow_ignored_sqlite=True,
            )
        except PrivatePathError as exc:
            raise ValueError(str(exc)) from exc
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _secure_database_files(self) -> None:
        secure_file_mode(self.path)
        secure_file_mode(f"{self.path}-wal")
        secure_file_mode(f"{self.path}-shm")

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open a connection that commits on success, rolls back on error and always closes.

        ``sqlite3.Connection`` used directly as a context manager only manages the
        transaction; the connection itself stays open until garbage collection, which
        Python 3.13+ reports as a ResourceWarning that the test suite treats as an error.
        """
        if not self.path.exists():
            descriptor = os.open(self.path, os.O_CREAT | os.O_WRONLY, 0o600)
            os.close(descriptor)
        connection = sqlite3.connect(self.path)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA busy_timeout = 5000")
            self._secure_database_files()
            with connection:
                yield connection
        finally:
            connection.close()

    @staticmethod
    def _worker_owns_live_lease(
        row: sqlite3.Row,
        worker_token: str,
        now: datetime,
    ) -> bool:
        lease_expires_at = (
            datetime.fromisoformat(row["lease_expires_at"]) if row["lease_expires_at"] else None
        )
        return (
            row["status"] == "running"
            and row["worker_token"] == worker_token
            and lease_expires_at is not None
            and lease_expires_at > now
        )

    def ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(SCHEMA_SQL)
            self._ensure_column(
                connection,
                "portfolios",
                "current_revision_number",
                "INTEGER NOT NULL DEFAULT 1",
            )
            self._ensure_column(connection, "portfolios", "updated_at", "TEXT")
            connection.execute(
                "UPDATE portfolios SET updated_at = created_at WHERE updated_at IS NULL"
            )
            self._ensure_column(
                connection,
                "factor_profiles",
                "instrument_kind",
                "TEXT NOT NULL DEFAULT 'unknown'",
            )
            self._ensure_column(connection, "holdings", "source_security_type", "TEXT")
            self._ensure_column(
                connection,
                "factor_profiles",
                "factor_estimates_json",
                "TEXT NOT NULL DEFAULT '[]'",
            )
            for column, declaration in (
                ("origin", "TEXT NOT NULL DEFAULT 'manual_upload'"),
                ("compilation_id", "TEXT"),
                ("formula_version", "TEXT"),
                ("generated_at", "TEXT"),
                ("provider", "TEXT"),
                ("schema_version", "INTEGER NOT NULL DEFAULT 1"),
                ("source_manifest_json", "TEXT NOT NULL DEFAULT '[]'"),
            ):
                self._ensure_column(connection, "factor_models", column, declaration)
            for column in ("lease_expires_at", "worker_token", "next_retry_at"):
                self._ensure_column(connection, "factor_compilations", column, "TEXT")
            connection.execute("DROP INDEX IF EXISTS factor_compilations_active_idx")
            connection.execute(
                """
                CREATE UNIQUE INDEX factor_compilations_active_idx
                    ON factor_compilations(portfolio_id)
                    WHERE status IN ('queued', 'running', 'paused')
                """
            )
            self._ensure_column(
                connection,
                "passive_replica_compilations",
                "progress_json",
                "TEXT NOT NULL DEFAULT '{}'",
            )
            self._ensure_column(
                connection,
                "passive_replica_compilations",
                "next_retry_at",
                "TEXT",
            )
            connection.execute("DROP INDEX IF EXISTS passive_replica_compilations_active_idx")
            connection.execute(
                """
                CREATE UNIQUE INDEX passive_replica_compilations_active_idx
                    ON passive_replica_compilations(portfolio_id)
                    WHERE status IN ('queued', 'running', 'paused')
                """
            )
            connection.execute("DROP INDEX IF EXISTS security_history_jobs_active_idx")
            connection.execute(
                """
                CREATE UNIQUE INDEX security_history_jobs_active_idx
                    ON security_history_jobs(portfolio_id)
                    WHERE status IN ('queued', 'running', 'paused')
                """
            )
            applied_at = datetime.now(UTC).isoformat()
            connection.executemany(
                """
                INSERT OR IGNORE INTO schema_migrations (version, name, applied_at)
                VALUES (?, ?, ?)
                """,
                [
                    (1, "normalized_portfolio_schema", applied_at),
                    (2, "durable_workflow_leases_and_progress", applied_at),
                    (3, "raw_security_type_lineage", applied_at),
                    (4, "durable_security_history_jobs", applied_at),
                    (5, "frontier_candidate_assets", applied_at),
                    (6, "demo_history_windows", applied_at),
                ],
            )
            connection.execute("PRAGMA user_version = 6")

    @staticmethod
    def _ensure_column(
        connection: sqlite3.Connection,
        table: str,
        column: str,
        declaration: str,
    ) -> None:
        columns = {
            row["name"] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {declaration}")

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
        cash_flow_resolutions: dict[str, str] | None = None,
    ) -> PortfolioRecord:
        record = PortfolioRecord(
            id=str(uuid4()),
            name=name.strip() or "Imported Fidelity account",
            source_label=source_label,
            snapshot_date=snapshot_date,
            created_at=datetime.now(UTC),
            is_demo=is_demo,
            revision_number=1,
        )
        record = record.model_copy(update={"updated_at": record.created_at})
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO portfolios (
                    id, name, source_label, snapshot_date, created_at, is_demo,
                    current_revision_number, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.name,
                    record.source_label,
                    record.snapshot_date.isoformat(),
                    record.created_at.isoformat(),
                    int(record.is_demo),
                    record.revision_number,
                    record.updated_at.isoformat(),
                ),
            )
            self._insert_portfolio_inputs(
                connection,
                record.id,
                holdings,
                history,
                issues,
                daily_returns,
            )
            if cash_flow_resolutions:
                self._upsert_cash_flow_resolutions(
                    connection,
                    record.id,
                    cash_flow_resolutions,
                    record.created_at,
                )
        return record

    @staticmethod
    def _insert_portfolio_inputs(
        connection: sqlite3.Connection,
        portfolio_id: str,
        holdings: list[Holding],
        history: list[HistoryPeriod],
        issues: list[ValidationIssue],
        daily_returns: DailyReturnSeries | None,
    ) -> None:
        connection.executemany(
            """
                INSERT INTO holdings (
                    portfolio_id, symbol, name, quantity, price, market_value, cost_basis,
                    security_type, source_security_type, price_as_of, supported, exclusion_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
            [
                (
                    portfolio_id,
                    item.symbol,
                    item.name,
                    item.quantity,
                    item.price,
                    item.market_value,
                    item.cost_basis,
                    item.security_type,
                    item.source_security_type,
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
                    portfolio_id,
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
                (portfolio_id, item.code, item.severity, item.message, item.field, item.row)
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
                    portfolio_id,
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
                        portfolio_id,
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

    def update_portfolio(
        self,
        portfolio_id: str,
        *,
        expected_revision_number: int,
        name: str,
        source_label: str,
        snapshot_date: date,
        holdings: list[Holding],
        history: list[HistoryPeriod],
        issues: list[ValidationIssue],
        daily_returns: DailyReturnSeries,
        prior_dashboard: DashboardData,
        cash_flow_resolutions: dict[str, str],
    ) -> PortfolioRecord:
        accepted_at = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM portfolios WHERE id = ?", (portfolio_id,)
            ).fetchone()
            if row is None:
                raise KeyError("Portfolio not found")
            if row["current_revision_number"] != expected_revision_number:
                raise PortfolioRevisionConflictError(
                    "Portfolio changed after preview. Review the latest data before applying again."
                )
            connection.execute(
                """
                INSERT INTO portfolio_revisions (
                    portfolio_id, revision_number, snapshot_date, accepted_at, dashboard_json
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    portfolio_id,
                    expected_revision_number,
                    row["snapshot_date"],
                    row["updated_at"],
                    encode_stored_payload(
                        "portfolio_revision_dashboard",
                        prior_dashboard.model_dump(mode="json"),
                    ),
                ),
            )

            for table in (
                "passive_replicas",
                "passive_replica_compilations",
                "security_history_jobs",
                "factor_profiles",
                "factor_models",
                "factor_compilations",
                "daily_return_points",
                "daily_return_series",
                "validation_issues",
                "history_periods",
                "holdings",
            ):
                connection.execute(f"DELETE FROM {table} WHERE portfolio_id = ?", (portfolio_id,))

            next_revision = expected_revision_number + 1
            connection.execute(
                """
                UPDATE portfolios SET name = ?, source_label = ?, snapshot_date = ?,
                    current_revision_number = ?, updated_at = ?, is_demo = 0
                WHERE id = ?
                """,
                (
                    name.strip() or row["name"],
                    source_label,
                    snapshot_date.isoformat(),
                    next_revision,
                    accepted_at.isoformat(),
                    portfolio_id,
                ),
            )
            self._insert_portfolio_inputs(
                connection,
                portfolio_id,
                holdings,
                history,
                issues,
                daily_returns,
            )
            held_symbols = [holding.symbol.upper() for holding in holdings]
            if held_symbols:
                connection.execute(
                    "DELETE FROM frontier_candidates WHERE portfolio_id = ? AND symbol IN ("
                    + ",".join("?" for _ in held_symbols)
                    + ")",
                    (portfolio_id, *held_symbols),
                )
            self._upsert_cash_flow_resolutions(
                connection,
                portfolio_id,
                cash_flow_resolutions,
                accepted_at,
            )
            updated = connection.execute(
                "SELECT * FROM portfolios WHERE id = ?", (portfolio_id,)
            ).fetchone()
        if updated is None:
            raise KeyError("Portfolio not found")
        return self._portfolio(updated)

    def get_cash_flow_resolutions(self, portfolio_id: str) -> dict[str, str]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT candidate_fingerprint, resolution
                FROM portfolio_cash_flow_resolutions WHERE portfolio_id = ?
                """,
                (portfolio_id,),
            ).fetchall()
        return {row["candidate_fingerprint"]: row["resolution"] for row in rows}

    def upsert_cash_flow_resolutions(
        self,
        portfolio_id: str,
        resolutions: dict[str, str],
    ) -> None:
        with self._connect() as connection:
            self._upsert_cash_flow_resolutions(
                connection,
                portfolio_id,
                resolutions,
                datetime.now(UTC),
            )

    @staticmethod
    def _upsert_cash_flow_resolutions(
        connection: sqlite3.Connection,
        portfolio_id: str,
        resolutions: dict[str, str],
        reviewed_at: datetime,
    ) -> None:
        connection.executemany(
            """
            INSERT INTO portfolio_cash_flow_resolutions (
                portfolio_id, candidate_fingerprint, resolution, reviewed_at
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT(portfolio_id, candidate_fingerprint) DO UPDATE SET
                resolution = excluded.resolution,
                reviewed_at = excluded.reviewed_at
            """,
            [
                (portfolio_id, fingerprint, resolution, reviewed_at.isoformat())
                for fingerprint, resolution in resolutions.items()
            ],
        )

    def list_portfolio_revision_rows(self, portfolio_id: str) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return connection.execute(
                """
                SELECT revision_number, snapshot_date, accepted_at
                FROM portfolio_revisions WHERE portfolio_id = ?
                ORDER BY revision_number DESC
                """,
                (portfolio_id,),
            ).fetchall()

    def get_portfolio_revision_dashboard(
        self,
        portfolio_id: str,
        revision_number: int,
    ) -> DashboardData | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT dashboard_json FROM portfolio_revisions
                WHERE portfolio_id = ? AND revision_number = ?
                """,
                (portfolio_id, revision_number),
            ).fetchone()
        return (
            DashboardData.model_validate(
                decode_stored_payload(
                    row["dashboard_json"],
                    "portfolio_revision_dashboard",
                )
            )
            if row
            else None
        )

    def replace_factor_model(self, portfolio_id: str, evidence: FactorModelEvidence) -> None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            exists = connection.execute(
                "SELECT 1 FROM portfolios WHERE id = ?", (portfolio_id,)
            ).fetchone()
            if exists is None:
                raise KeyError("Portfolio not found")
            self._recover_expired_factor_compilations(
                connection,
                datetime.now(UTC),
                portfolio_id=portfolio_id,
            )
            active = connection.execute(
                """
                SELECT 1 FROM factor_compilations
                WHERE portfolio_id = ? AND status IN ('queued', 'running', 'paused')
                """,
                (portfolio_id,),
            ).fetchone()
            if active is not None:
                raise ActiveFactorCompilationError(
                    "Wait for the active factor compilation to finish before attaching "
                    "manual evidence."
                )
            self._replace_factor_model(connection, portfolio_id, evidence)

    @staticmethod
    def _replace_factor_model(
        connection: sqlite3.Connection,
        portfolio_id: str,
        evidence: FactorModelEvidence,
    ) -> None:
        connection.execute("DELETE FROM factor_profiles WHERE portfolio_id = ?", (portfolio_id,))
        connection.execute("DELETE FROM factor_models WHERE portfolio_id = ?", (portfolio_id,))
        connection.execute(
            """
            INSERT INTO factor_models (
                portfolio_id, model_id, source_label, as_of_date, benchmark, centering,
                origin, compilation_id, formula_version, generated_at, provider,
                schema_version, source_manifest_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                portfolio_id,
                evidence.model_id,
                evidence.source_label,
                evidence.as_of_date.isoformat(),
                evidence.benchmark,
                evidence.centering,
                evidence.origin,
                evidence.compilation_id,
                evidence.formula_version,
                evidence.generated_at.isoformat() if evidence.generated_at else None,
                evidence.provider,
                evidence.schema_version,
                json.dumps(
                    [reference.model_dump(mode="json") for reference in evidence.source_manifest],
                    sort_keys=True,
                ),
            ),
        )
        connection.executemany(
            """
            INSERT INTO factor_profiles (
                portfolio_id, symbol, name, profile_kind, instrument_kind, sector, theme,
                country, exposures_json, factor_estimates_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    portfolio_id,
                    profile.symbol,
                    profile.name,
                    profile.profile_kind,
                    profile.instrument_kind,
                    profile.sector,
                    profile.theme,
                    profile.country,
                    json.dumps(
                        profile.exposures.model_dump() if profile.exposures is not None else {},
                        sort_keys=True,
                    ),
                    json.dumps(
                        [estimate.model_dump(mode="json") for estimate in profile.factor_estimates],
                        sort_keys=True,
                    ),
                )
                for profile in evidence.profiles
            ],
        )

    def get_factor_model(self, portfolio_id: str) -> FactorModelEvidence | None:
        with self._connect() as connection:
            return self._get_factor_model(connection, portfolio_id)

    @staticmethod
    def _get_factor_model(
        connection: sqlite3.Connection,
        portfolio_id: str,
    ) -> FactorModelEvidence | None:
        model = connection.execute(
            "SELECT * FROM factor_models WHERE portfolio_id = ?", (portfolio_id,)
        ).fetchone()
        if model is None:
            return None
        profiles = connection.execute(
            """
            SELECT * FROM factor_profiles
            WHERE portfolio_id = ? ORDER BY profile_kind, symbol
            """,
            (portfolio_id,),
        ).fetchall()
        return FactorModelEvidence(
            model_id=model["model_id"],
            source_label=model["source_label"],
            as_of_date=date.fromisoformat(model["as_of_date"]),
            benchmark=model["benchmark"],
            centering=model["centering"],
            origin=model["origin"],
            compilation_id=model["compilation_id"],
            formula_version=model["formula_version"],
            generated_at=(
                datetime.fromisoformat(model["generated_at"]) if model["generated_at"] else None
            ),
            provider=model["provider"],
            schema_version=model["schema_version"],
            source_manifest=json.loads(model["source_manifest_json"]),
            profiles=[
                SecurityFactorProfile(
                    symbol=row["symbol"],
                    name=row["name"],
                    profile_kind=row["profile_kind"],
                    instrument_kind=row["instrument_kind"],
                    sector=row["sector"],
                    theme=row["theme"],
                    country=row["country"],
                    exposures=(
                        FactorExposureVector(**values)
                        if (values := json.loads(row["exposures_json"]))
                        else None
                    ),
                    factor_estimates=json.loads(row["factor_estimates_json"]),
                )
                for row in profiles
            ],
        )

    def create_factor_compilation(
        self,
        portfolio_id: str,
        *,
        provider: str,
        model_id: str,
        formula_version: str,
        snapshot_fingerprint: str,
        progress: FactorCompilationProgress,
        analysis_ready: bool,
        rebalance_ready: bool,
    ) -> FactorCompilation:
        compilation, _ = self.create_or_get_factor_compilation(
            portfolio_id,
            provider=provider,
            model_id=model_id,
            formula_version=formula_version,
            snapshot_fingerprint=snapshot_fingerprint,
            progress=progress,
            analysis_ready=analysis_ready,
            rebalance_ready=rebalance_ready,
        )
        return compilation

    def create_or_get_factor_compilation(
        self,
        portfolio_id: str,
        *,
        provider: str,
        model_id: str,
        formula_version: str,
        snapshot_fingerprint: str,
        progress: FactorCompilationProgress,
        analysis_ready: bool,
        rebalance_ready: bool,
    ) -> tuple[FactorCompilation, bool]:
        """Atomically reap an expired lease, or return the still-live active job."""

        compilation_id = str(uuid4())
        requested_at = datetime.now(UTC)
        lease_expires_at = requested_at + timedelta(seconds=FACTOR_COMPILATION_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._recover_expired_factor_compilations(
                connection,
                requested_at,
                portfolio_id=portfolio_id,
            )
            active = connection.execute(
                """
                SELECT * FROM factor_compilations
                WHERE portfolio_id = ? AND status IN ('queued', 'running', 'paused')
                ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            if active is not None:
                return self._factor_compilation(active), False
            connection.execute(
                """
                INSERT INTO factor_compilations (
                    id, portfolio_id, status, stage, provider, model_id, formula_version,
                    snapshot_fingerprint, requested_at, started_at, completed_at,
                    progress_json, issues_json, analysis_ready, rebalance_ready,
                    previous_model_preserved, next_retry_at, lease_expires_at, worker_token
                ) VALUES (
                    ?, ?, 'queued', 'queued', ?, ?, ?, ?, ?, NULL, NULL, ?, '[]', ?, ?, 0,
                    NULL, ?, NULL
                )
                """,
                (
                    compilation_id,
                    portfolio_id,
                    provider,
                    model_id,
                    formula_version,
                    snapshot_fingerprint,
                    requested_at.isoformat(),
                    progress.model_dump_json(),
                    int(analysis_ready),
                    int(rebalance_ready),
                    lease_expires_at.isoformat(),
                ),
            )
        result = self.get_factor_compilation(compilation_id)
        if result is None:
            raise RuntimeError("Factor compilation was not persisted")
        return result, True

    def set_factor_compilation_state(
        self,
        compilation_id: str,
        *,
        status: FactorCompilationStatus,
        stage: FactorCompilationStage,
        progress: FactorCompilationProgress | None = None,
        issues: list[FactorCompilationIssue] | None = None,
        analysis_ready: bool | None = None,
        rebalance_ready: bool | None = None,
        previous_model_preserved: bool | None = None,
        worker_token: str | None = None,
    ) -> FactorCompilation:
        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM factor_compilations WHERE id = ?", (compilation_id,)
            ).fetchone()
            if row is None:
                raise KeyError("Factor compilation not found")
            current = self._factor_compilation(row)
            current_status = current.status
            owns_live_lease = current_status != "running" or self._worker_owns_live_lease(
                row, worker_token or "", now
            )
            _validate_factor_status_transition(
                current,
                status,
                worker_token,
                row["worker_token"],
                owns_live_lease,
            )
            _validate_factor_stage_transition(current, status, stage)

            started_at = current.started_at
            if status == "running" and started_at is None:
                started_at = now
            completed_at = now if status in {"blocked", "failed"} else None
            next_lease = (
                now + timedelta(seconds=FACTOR_COMPILATION_LEASE_SECONDS)
                if status == "running"
                else None
            )
            next_worker_token = worker_token if status == "running" else None
            cursor = connection.execute(
                """
                UPDATE factor_compilations SET
                    status = ?, stage = ?, started_at = ?, completed_at = ?,
                    progress_json = ?, issues_json = ?, analysis_ready = ?,
                    rebalance_ready = ?, previous_model_preserved = ?,
                    next_retry_at = NULL, lease_expires_at = ?, worker_token = ?
                WHERE id = ? AND status = ?
                    AND COALESCE(worker_token, '') = COALESCE(?, '')
                """,
                (
                    status,
                    stage,
                    started_at.isoformat() if started_at else None,
                    completed_at.isoformat() if completed_at else None,
                    (current.progress if progress is None else progress).model_dump_json(),
                    json.dumps(
                        [
                            item.model_dump(mode="json")
                            for item in (current.issues if issues is None else issues)
                        ],
                        sort_keys=True,
                    ),
                    int(current.analysis_ready if analysis_ready is None else analysis_ready),
                    int(current.rebalance_ready if rebalance_ready is None else rebalance_ready),
                    int(
                        current.previous_model_preserved
                        if previous_model_preserved is None
                        else previous_model_preserved
                    ),
                    next_lease.isoformat() if next_lease else None,
                    next_worker_token,
                    compilation_id,
                    current_status,
                    row["worker_token"],
                ),
            )
            if cursor.rowcount != 1:
                raise FactorCompilationTransitionError(
                    "Factor compilation changed before the transition committed"
                )
        result = self.get_factor_compilation(compilation_id)
        if result is None:
            raise RuntimeError("Factor compilation disappeared after update")
        return result

    def claim_factor_compilation(self, compilation_id: str) -> str | None:
        """Atomically claim queued or due paused work so workers cannot fan out."""

        now = datetime.now(UTC)
        worker_token = str(uuid4())
        lease_expires_at = now + timedelta(seconds=FACTOR_COMPILATION_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE factor_compilations SET status = 'running',
                    started_at = COALESCE(started_at, ?), worker_token = ?,
                    lease_expires_at = ?, next_retry_at = NULL, issues_json = '[]'
                WHERE id = ? AND worker_token IS NULL AND (
                    (status = 'queued' AND lease_expires_at IS NOT NULL
                        AND lease_expires_at > ?)
                    OR (status = 'paused' AND next_retry_at IS NOT NULL
                        AND next_retry_at <= ?)
                )
                """,
                (
                    now.isoformat(),
                    worker_token,
                    lease_expires_at.isoformat(),
                    compilation_id,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
        return worker_token if cursor.rowcount == 1 else None

    def set_factor_compilation_progress(
        self,
        compilation_id: str,
        progress: FactorCompilationProgress,
        *,
        worker_token: str,
    ) -> FactorCompilation:
        now = datetime.now(UTC)
        lease_expires_at = now + timedelta(seconds=FACTOR_COMPILATION_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE factor_compilations SET progress_json = ?, lease_expires_at = ?
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    progress.model_dump_json(),
                    lease_expires_at.isoformat(),
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise FactorCompilationTransitionError(
                    "Factor-compilation progress changed before the checkpoint committed"
                )
        result = self.get_factor_compilation(compilation_id)
        if result is None:
            raise RuntimeError("Factor compilation disappeared after progress update")
        return result

    def pause_factor_compilation(
        self,
        compilation_id: str,
        issue: FactorCompilationIssue,
        progress: FactorCompilationProgress,
        *,
        retry_at: datetime,
        worker_token: str,
    ) -> FactorCompilation:
        now = datetime.now(UTC)
        if retry_at <= now:
            retry_at = now + timedelta(seconds=1)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT portfolio_id FROM factor_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if row is None:
                raise KeyError("Factor compilation not found")
            prior = connection.execute(
                "SELECT 1 FROM factor_models WHERE portfolio_id = ?",
                (row["portfolio_id"],),
            ).fetchone()
            cursor = connection.execute(
                """
                UPDATE factor_compilations SET status = 'paused', stage = ?,
                    completed_at = NULL, progress_json = ?, issues_json = ?,
                    previous_model_preserved = ?, next_retry_at = ?,
                    lease_expires_at = NULL, worker_token = NULL
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    issue.stage,
                    progress.model_dump_json(),
                    json.dumps([issue.model_dump(mode="json")], sort_keys=True),
                    int(prior is not None),
                    retry_at.isoformat(),
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise FactorCompilationTransitionError(
                    "Factor compilation changed before the pause committed"
                )
        result = self.get_factor_compilation(compilation_id)
        if result is None:
            raise RuntimeError("Factor compilation disappeared after pause")
        return result

    def complete_factor_compilation(
        self,
        compilation_id: str,
        evidence: FactorModelEvidence,
        progress: FactorCompilationProgress,
        *,
        worker_token: str,
        issues: list[FactorCompilationIssue] | None = None,
    ) -> FactorCompilation:
        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM factor_compilations WHERE id = ?", (compilation_id,)
            ).fetchone()
            if row is None:
                raise KeyError("Factor compilation not found")
            if (
                row["status"] != "running"
                or row["stage"] != "persistence"
                or row["worker_token"] != worker_token
            ):
                raise FactorCompilationTransitionError(
                    "Factor compilation is not persistence-ready for this worker"
                )
            if not self._worker_owns_live_lease(row, worker_token, now):
                raise FactorCompilationTransitionError("Factor compilation lease expired")
            portfolio_id = row["portfolio_id"]
            portfolio_row = connection.execute(
                "SELECT * FROM portfolios WHERE id = ?",
                (portfolio_id,),
            ).fetchone()
            holding_rows = connection.execute(
                "SELECT * FROM holdings WHERE portfolio_id = ? ORDER BY market_value DESC",
                (portfolio_id,),
            ).fetchall()
            if (
                portfolio_row is None
                or holdings_fingerprint(
                    self._portfolio(portfolio_row),
                    [self._holding(holding_row) for holding_row in holding_rows],
                )
                != row["snapshot_fingerprint"]
            ):
                raise FactorCompilationSnapshotChangedError(
                    "The portfolio changed before factor evidence could be committed"
                )
            self._replace_factor_model(connection, portfolio_id, evidence)
            complete_factor_values = all(
                profile.exposures is not None
                or (
                    profile.factor_estimates
                    and all(estimate.value is not None for estimate in profile.factor_estimates)
                )
                for profile in evidence.profiles
            )
            cursor = connection.execute(
                """
                UPDATE factor_compilations SET
                    status = 'ready', stage = 'complete', completed_at = ?,
                    progress_json = ?, issues_json = ?, analysis_ready = 1,
                    rebalance_ready = ?, previous_model_preserved = 0,
                    formula_version = ?, next_retry_at = NULL,
                    lease_expires_at = NULL, worker_token = NULL
                WHERE id = ? AND status = 'running' AND stage = 'persistence'
                    AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    now.isoformat(),
                    progress.model_dump_json(),
                    json.dumps(
                        [issue.model_dump(mode="json") for issue in (issues or [])],
                        sort_keys=True,
                    ),
                    int(
                        complete_factor_values
                        and any(
                            profile.profile_kind == "completion_sleeve"
                            for profile in evidence.profiles
                        )
                    ),
                    evidence.formula_version,
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise FactorCompilationTransitionError(
                    "Factor compilation changed before completion committed"
                )
        result = self.get_factor_compilation(compilation_id)
        if result is None:
            raise RuntimeError("Factor compilation disappeared after completion")
        return result

    def get_factor_compilation(self, compilation_id: str) -> FactorCompilation | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM factor_compilations WHERE id = ?", (compilation_id,)
            ).fetchone()
            now = datetime.now(UTC)
            if self._expired_active_factor_compilation(row, now):
                connection.execute("BEGIN IMMEDIATE")
                self._recover_expired_factor_compilations(
                    connection,
                    now,
                    portfolio_id=row["portfolio_id"],
                )
                row = connection.execute(
                    "SELECT * FROM factor_compilations WHERE id = ?", (compilation_id,)
                ).fetchone()
            current = (
                connection.execute(
                    "SELECT 1 FROM factor_models WHERE compilation_id = ?", (compilation_id,)
                ).fetchone()
                if row
                else None
            )
        return (
            self._factor_compilation(row).model_copy(update={"current_model": current is not None})
            if row
            else None
        )

    def get_latest_factor_compilation(self, portfolio_id: str) -> FactorCompilation | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM factor_compilations
                WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            now = datetime.now(UTC)
            if self._expired_active_factor_compilation(row, now):
                connection.execute("BEGIN IMMEDIATE")
                self._recover_expired_factor_compilations(
                    connection,
                    now,
                    portfolio_id=portfolio_id,
                )
                row = connection.execute(
                    """
                    SELECT * FROM factor_compilations
                    WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                    """,
                    (portfolio_id,),
                ).fetchone()
            current = (
                connection.execute(
                    "SELECT 1 FROM factor_models WHERE compilation_id = ?", (row["id"],)
                ).fetchone()
                if row
                else None
            )
        return (
            self._factor_compilation(row).model_copy(update={"current_model": current is not None})
            if row
            else None
        )

    def get_active_factor_compilation(self, portfolio_id: str) -> FactorCompilation | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT * FROM factor_compilations
                WHERE portfolio_id = ? AND status IN ('queued', 'running', 'paused')
                ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            now = datetime.now(UTC)
            if self._expired_active_factor_compilation(row, now):
                connection.execute("BEGIN IMMEDIATE")
                self._recover_expired_factor_compilations(
                    connection,
                    now,
                    portfolio_id=portfolio_id,
                )
                row = connection.execute(
                    """
                    SELECT * FROM factor_compilations
                    WHERE portfolio_id = ? AND status IN ('queued', 'running', 'paused')
                    ORDER BY requested_at DESC LIMIT 1
                    """,
                    (portfolio_id,),
                ).fetchone()
            current = (
                connection.execute(
                    "SELECT 1 FROM factor_models WHERE compilation_id = ?", (row["id"],)
                ).fetchone()
                if row
                else None
            )
        return (
            self._factor_compilation(row).model_copy(update={"current_model": current is not None})
            if row
            else None
        )

    def list_due_factor_compilation_ids(
        self,
        *,
        now: datetime | None = None,
    ) -> list[str]:
        current = now or datetime.now(UTC)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id FROM factor_compilations
                WHERE status = 'paused' AND next_retry_at IS NOT NULL
                    AND next_retry_at <= ?
                ORDER BY next_retry_at, requested_at
                """,
                (current.isoformat(),),
            ).fetchall()
        return [row["id"] for row in rows]

    def recover_stale_factor_compilations(self) -> int:
        """Fail only abandoned jobs whose lease is absent or has expired."""

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            return self._recover_expired_factor_compilations(
                connection,
                datetime.now(UTC),
            )

    @staticmethod
    def _expired_active_factor_compilation(
        row: sqlite3.Row | None,
        now: datetime,
    ) -> bool:
        if row is None or row["status"] not in LEASED_FACTOR_COMPILATION_STATUSES:
            return False
        lease_expires_at = row["lease_expires_at"]
        return lease_expires_at is None or datetime.fromisoformat(lease_expires_at) <= now

    @staticmethod
    def _recover_expired_factor_compilations(
        connection: sqlite3.Connection,
        now: datetime,
        *,
        portfolio_id: str | None = None,
    ) -> int:
        parameters: list[str] = [now.isoformat()]
        portfolio_clause = ""
        if portfolio_id is not None:
            portfolio_clause = " AND portfolio_id = ?"
            parameters.append(portfolio_id)
        rows = connection.execute(
            f"""
            SELECT * FROM factor_compilations
            WHERE status IN ('queued', 'running')
                AND (lease_expires_at IS NULL OR lease_expires_at <= ?)
                {portfolio_clause}
            """,
            parameters,
        ).fetchall()
        recovered = 0
        for row in rows:
            existing_model = connection.execute(
                "SELECT 1 FROM factor_models WHERE portfolio_id = ?",
                (row["portfolio_id"],),
            ).fetchone()
            issue = FactorCompilationIssue(
                code="worker_lease_expired",
                message=(
                    "The factor-compilation worker lease expired before completion; "
                    "retry generation."
                ),
                stage=row["stage"],
                retryable=True,
            )
            cursor = connection.execute(
                """
                UPDATE factor_compilations SET status = 'failed',
                    completed_at = ?, issues_json = ?, previous_model_preserved = ?,
                    next_retry_at = NULL, lease_expires_at = NULL, worker_token = NULL
                WHERE id = ? AND status IN ('queued', 'running')
                    AND (lease_expires_at IS NULL OR lease_expires_at <= ?)
                """,
                (
                    now.isoformat(),
                    json.dumps([issue.model_dump(mode="json")], sort_keys=True),
                    int(existing_model is not None),
                    row["id"],
                    now.isoformat(),
                ),
            )
            recovered += cursor.rowcount
        return recovered

    def get_dashboard_inputs(self, portfolio_id: str) -> PortfolioDashboardInputs | None:
        """Load all portfolio-revision-bound dashboard inputs in one SQLite snapshot."""

        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._recover_expired_factor_compilations(
                connection,
                now,
                portfolio_id=portfolio_id,
            )
            self._recover_expired_passive_replica_compilations(
                connection,
                now,
                portfolio_id=portfolio_id,
            )
            self._recover_expired_security_history_jobs(
                connection,
                now,
                portfolio_id=portfolio_id,
            )
            portfolio_row = connection.execute(
                "SELECT * FROM portfolios WHERE id = ?",
                (portfolio_id,),
            ).fetchone()
            if portfolio_row is None:
                return None
            holding_rows = connection.execute(
                "SELECT * FROM holdings WHERE portfolio_id = ? ORDER BY market_value DESC",
                (portfolio_id,),
            ).fetchall()
            history_rows = connection.execute(
                "SELECT * FROM history_periods WHERE portfolio_id = ? ORDER BY period_end",
                (portfolio_id,),
            ).fetchall()
            issue_rows = connection.execute(
                "SELECT * FROM validation_issues WHERE portfolio_id = ? ORDER BY id",
                (portfolio_id,),
            ).fetchall()
            candidate_rows = connection.execute(
                "SELECT symbol FROM frontier_candidates WHERE portfolio_id = ? ORDER BY symbol",
                (portfolio_id,),
            ).fetchall()
            factor_compilation_row = connection.execute(
                """
                SELECT * FROM factor_compilations
                WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            passive_compilation_row = connection.execute(
                """
                SELECT * FROM passive_replica_compilations
                WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            security_history_job_row = connection.execute(
                """
                SELECT * FROM security_history_jobs
                WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            factor_compilation = None
            if factor_compilation_row is not None:
                current_model = connection.execute(
                    "SELECT 1 FROM factor_models WHERE compilation_id = ?",
                    (factor_compilation_row["id"],),
                ).fetchone()
                factor_compilation = self._factor_compilation(factor_compilation_row).model_copy(
                    update={"current_model": current_model is not None}
                )

            return PortfolioDashboardInputs(
                portfolio=self._portfolio(portfolio_row),
                frontier_candidates=[row["symbol"] for row in candidate_rows],
                holdings=[self._holding(row) for row in holding_rows],
                history=[
                    HistoryPeriod(
                        period_end=date.fromisoformat(row["period_end"]),
                        beginning_value=row["beginning_value"],
                        ending_value=row["ending_value"],
                        contributions=row["contributions"],
                        withdrawals=row["withdrawals"],
                        fees=row["fees"],
                        benchmark_return=row["benchmark_return"],
                    )
                    for row in history_rows
                ],
                issues=[
                    ValidationIssue(
                        code=row["code"],
                        severity=row["severity"],
                        message=row["message"],
                        field=row["field"],
                        row=row["row_number"],
                    )
                    for row in issue_rows
                ],
                daily_returns=self._get_daily_returns(connection, portfolio_id),
                factor_model=self._get_factor_model(connection, portfolio_id),
                passive_replica=self._get_passive_replica(connection, portfolio_id),
                factor_compilation=factor_compilation,
                passive_replica_compilation=(
                    self._passive_replica_compilation(connection, passive_compilation_row)
                    if passive_compilation_row is not None
                    else None
                ),
                security_history_job=(
                    self._security_history_job(security_history_job_row)
                    if security_history_job_row is not None
                    else None
                ),
            )

    def list_portfolios(self) -> list[PortfolioRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM portfolios ORDER BY is_demo ASC, created_at DESC"
            ).fetchall()
        return [self._portfolio(row) for row in rows]

    def rename_seeded_demo(self, previous_name: str, next_name: str) -> int:
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE portfolios SET name = ? WHERE is_demo = 1 AND name = ?",
                (next_name, previous_name),
            )
        return cursor.rowcount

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
        return [self._holding(row) for row in rows]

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
            return self._get_daily_returns(connection, portfolio_id)

    @staticmethod
    def _get_daily_returns(
        connection: sqlite3.Connection,
        portfolio_id: str,
    ) -> DailyReturnSeries | None:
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

    def upsert_market_prices(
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

    def upsert_benchmark_prices(
        self,
        symbol: str,
        provider: str,
        points: list[BenchmarkPricePoint],
    ) -> None:
        self.upsert_market_prices(symbol, provider, points)

    def get_market_prices(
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

    def get_benchmark_prices(
        self,
        symbol: str,
        provider: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        return self.get_market_prices(symbol, provider, start_date, end_date)

    def get_market_price_cache_metadata(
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

    def upsert_factor_market_prices(
        self,
        symbol: str,
        provider: str,
        points: list[MarketObservation],
    ) -> None:
        fetched_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.executemany(
                """
                INSERT INTO factor_market_prices (
                    symbol, provider, price_date, close, adjusted_close, volume,
                    dividend_cash, split_factor, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, provider, price_date) DO UPDATE SET
                    close = excluded.close,
                    adjusted_close = excluded.adjusted_close,
                    volume = excluded.volume,
                    dividend_cash = excluded.dividend_cash,
                    split_factor = excluded.split_factor,
                    fetched_at = excluded.fetched_at
                """,
                [
                    (
                        symbol,
                        provider,
                        point.observation_date.isoformat(),
                        point.close,
                        point.adjusted_close,
                        point.volume,
                        point.dividend_cash,
                        point.split_factor,
                        fetched_at,
                    )
                    for point in points
                ],
            )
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
                        point.observation_date.isoformat(),
                        point.adjusted_close,
                        fetched_at,
                    )
                    for point in points
                ],
            )

    def get_factor_market_prices(
        self,
        symbol: str,
        provider: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketObservation]:
        from portfolio_analyst.analysis.factor_public_sources import MarketObservation

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT price_date, close, adjusted_close, volume, dividend_cash, split_factor
                FROM factor_market_prices
                WHERE symbol = ? AND provider = ? AND price_date BETWEEN ? AND ?
                ORDER BY price_date
                """,
                (symbol, provider, start_date.isoformat(), end_date.isoformat()),
            ).fetchall()
        return [
            MarketObservation(
                observation_date=date.fromisoformat(row["price_date"]),
                close=row["close"],
                adjusted_close=row["adjusted_close"],
                volume=row["volume"],
                dividend_cash=row["dividend_cash"],
                split_factor=row["split_factor"],
            )
            for row in rows
        ]

    def get_factor_market_price_cache_metadata(
        self,
        symbol: str,
        provider: str,
    ) -> BenchmarkCacheMetadata | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS observations, MIN(price_date) AS start_date,
                    MAX(price_date) AS end_date, MAX(fetched_at) AS fetched_at
                FROM factor_market_prices WHERE symbol = ? AND provider = ?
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

    def reserve_provider_request(
        self,
        provider: str,
        *,
        hourly_window_start: datetime,
        daily_window_start: datetime,
        next_hourly_window: datetime,
        next_daily_window: datetime,
        hourly_limit: int,
        daily_limit: int,
        now: datetime,
    ) -> ProviderRequestReservation:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM provider_quota_windows WHERE provider = ?",
                (provider,),
            ).fetchone()
            hourly_requests = 0
            daily_requests = 0
            blocked_until: datetime | None = None
            if row is not None:
                if datetime.fromisoformat(row["hourly_window_start"]) == hourly_window_start:
                    hourly_requests = row["hourly_requests"]
                if datetime.fromisoformat(row["daily_window_start"]) == daily_window_start:
                    daily_requests = row["daily_requests"]
                if row["blocked_until"]:
                    candidate = datetime.fromisoformat(row["blocked_until"])
                    if candidate > now:
                        blocked_until = candidate

            retry_at = blocked_until
            if retry_at is None and hourly_requests >= hourly_limit:
                retry_at = next_hourly_window
            if daily_requests >= daily_limit:
                retry_at = max(retry_at or next_daily_window, next_daily_window)
            permitted = retry_at is None
            if permitted:
                hourly_requests += 1
                daily_requests += 1
            connection.execute(
                """
                INSERT INTO provider_quota_windows (
                    provider, hourly_window_start, hourly_requests, daily_window_start,
                    daily_requests, blocked_until, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    hourly_window_start = excluded.hourly_window_start,
                    hourly_requests = excluded.hourly_requests,
                    daily_window_start = excluded.daily_window_start,
                    daily_requests = excluded.daily_requests,
                    blocked_until = excluded.blocked_until,
                    updated_at = excluded.updated_at
                """,
                (
                    provider,
                    hourly_window_start.isoformat(),
                    hourly_requests,
                    daily_window_start.isoformat(),
                    daily_requests,
                    retry_at.isoformat() if retry_at else None,
                    now.isoformat(),
                ),
            )
        return ProviderRequestReservation(
            permitted=permitted,
            hourly_requests=hourly_requests,
            daily_requests=daily_requests,
            retry_at=retry_at,
        )

    def get_provider_quota_window(self, provider: str) -> ProviderQuotaWindow | None:
        """Read persisted provider usage without reserving request capacity."""

        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM provider_quota_windows WHERE provider = ?",
                (provider,),
            ).fetchone()
        if row is None:
            return None
        return ProviderQuotaWindow(
            hourly_window_start=datetime.fromisoformat(row["hourly_window_start"]),
            hourly_requests=row["hourly_requests"],
            daily_window_start=datetime.fromisoformat(row["daily_window_start"]),
            daily_requests=row["daily_requests"],
            blocked_until=(
                datetime.fromisoformat(row["blocked_until"]) if row["blocked_until"] else None
            ),
        )

    def defer_provider_requests(
        self,
        provider: str,
        retry_at: datetime,
        *,
        now: datetime,
    ) -> None:
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM provider_quota_windows WHERE provider = ?",
                (provider,),
            ).fetchone()
            if row is None:
                connection.execute(
                    """
                    INSERT INTO provider_quota_windows (
                        provider, hourly_window_start, hourly_requests, daily_window_start,
                        daily_requests, blocked_until, updated_at
                    ) VALUES (?, ?, 0, ?, 0, ?, ?)
                    """,
                    (
                        provider,
                        now.isoformat(),
                        now.isoformat(),
                        retry_at.isoformat(),
                        now.isoformat(),
                    ),
                )
                return
            existing = (
                datetime.fromisoformat(row["blocked_until"]) if row["blocked_until"] else None
            )
            blocked_until = max(existing or retry_at, retry_at)
            connection.execute(
                """
                UPDATE provider_quota_windows SET blocked_until = ?, updated_at = ?
                WHERE provider = ?
                """,
                (blocked_until.isoformat(), now.isoformat(), provider),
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
            rows = [
                (
                    symbol,
                    provider_symbol,
                    provider,
                    point.price_date.isoformat(),
                    point.adjusted_close,
                    fetched_at,
                )
                for point in points
            ]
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
                rows,
            )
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
                    (symbol, provider, price_date, adjusted_close, fetched)
                    for symbol, _, provider, price_date, adjusted_close, fetched in rows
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

    def get_demo_history_window(self, portfolio_id: str) -> StoredDemoHistoryWindow | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM demo_history_windows WHERE portfolio_id = ?",
                (portfolio_id,),
            ).fetchone()
        if row is None:
            return None
        return StoredDemoHistoryWindow(
            requested_start_date=date.fromisoformat(row["requested_start_date"]),
            requested_end_date=date.fromisoformat(row["requested_end_date"]),
            start_date=date.fromisoformat(row["start_date"]),
            end_date=date.fromisoformat(row["end_date"]),
        )

    def set_demo_history_window(
        self,
        portfolio_id: str,
        window: StoredDemoHistoryWindow,
        *,
        snapshot_date: date,
    ) -> None:
        updated_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO demo_history_windows (
                    portfolio_id, requested_start_date, requested_end_date,
                    start_date, end_date, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(portfolio_id) DO UPDATE SET
                    requested_start_date = excluded.requested_start_date,
                    requested_end_date = excluded.requested_end_date,
                    start_date = excluded.start_date,
                    end_date = excluded.end_date,
                    updated_at = excluded.updated_at
                """,
                (
                    portfolio_id,
                    window.requested_start_date.isoformat(),
                    window.requested_end_date.isoformat(),
                    window.start_date.isoformat(),
                    window.end_date.isoformat(),
                    updated_at,
                ),
            )
            connection.execute(
                "UPDATE portfolios SET snapshot_date = ?, updated_at = ?"
                " WHERE id = ? AND is_demo = 1",
                (snapshot_date.isoformat(), updated_at, portfolio_id),
            )

    def clear_demo_history_window(self, portfolio_id: str, *, snapshot_date: date) -> None:
        updated_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM demo_history_windows WHERE portfolio_id = ?",
                (portfolio_id,),
            )
            connection.execute(
                "UPDATE portfolios SET snapshot_date = ?, updated_at = ?"
                " WHERE id = ? AND is_demo = 1",
                (snapshot_date.isoformat(), updated_at, portfolio_id),
            )

    def list_frontier_candidates(self, portfolio_id: str) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT symbol FROM frontier_candidates WHERE portfolio_id = ? ORDER BY symbol",
                (portfolio_id,),
            ).fetchall()
        return [row["symbol"] for row in rows]

    def replace_frontier_candidates(self, portfolio_id: str, symbols: list[str]) -> None:
        added_at = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM frontier_candidates WHERE portfolio_id = ?",
                (portfolio_id,),
            )
            connection.executemany(
                """
                INSERT OR IGNORE INTO frontier_candidates (portfolio_id, symbol, added_at)
                VALUES (?, ?, ?)
                """,
                [(portfolio_id, symbol, added_at) for symbol in symbols],
            )

    def price_cache_stamp(self) -> str:
        """A cheap token that changes whenever any cached price row is added or refreshed.

        Loaded price inputs are memoized under this stamp, so a sync or a new fetch is
        picked up on the next read without re-reading the tables every time.
        """

        with self._connect() as connection:
            parts = []
            for table in ("benchmark_prices", "security_prices", "security_price_syncs"):
                row = connection.execute(
                    f"SELECT COUNT(*), MAX(fetched_at) FROM {table}"  # noqa: S608 - fixed names
                ).fetchone()
                parts.append(f"{table}:{row[0]}:{row[1]}")
        return "|".join(parts)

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

    def create_or_get_security_history_job(
        self,
        portfolio_id: str,
        *,
        provider: str,
        input_fingerprint: str,
        requested_start: date,
        requested_end: date,
        progress: SecurityHistoryJobProgress,
    ) -> tuple[SecurityHistoryJob, bool]:
        job_id = str(uuid4())
        requested_at = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._recover_expired_security_history_jobs(
                connection,
                requested_at,
                portfolio_id=portfolio_id,
            )
            active = connection.execute(
                """
                SELECT * FROM security_history_jobs
                WHERE portfolio_id = ? AND status IN ('queued', 'running', 'paused')
                ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            if active is not None:
                return self._security_history_job(active), False
            connection.execute(
                """
                INSERT INTO security_history_jobs (
                    id, portfolio_id, status, provider, input_fingerprint,
                    requested_start, requested_end, requested_at, started_at, completed_at,
                    progress_json, issue_code, issue_detail, next_retry_at,
                    lease_expires_at, worker_token
                ) VALUES (?, ?, 'queued', ?, ?, ?, ?, ?, NULL, NULL, ?, NULL, NULL, NULL,
                    NULL, NULL)
                """,
                (
                    job_id,
                    portfolio_id,
                    provider,
                    input_fingerprint,
                    requested_start.isoformat(),
                    requested_end.isoformat(),
                    requested_at.isoformat(),
                    progress.model_dump_json(),
                ),
            )
            row = connection.execute(
                "SELECT * FROM security_history_jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Security-history job disappeared after creation")
            return self._security_history_job(row), True

    def claim_security_history_job(
        self,
        job_id: str,
        *,
        now: datetime | None = None,
    ) -> str | None:
        current = now or datetime.now(UTC)
        worker_token = str(uuid4())
        lease_expires_at = current + timedelta(seconds=SECURITY_HISTORY_JOB_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE security_history_jobs SET status = 'running',
                    started_at = COALESCE(started_at, ?), issue_code = NULL,
                    issue_detail = NULL, next_retry_at = NULL, worker_token = ?,
                    lease_expires_at = ?
                WHERE id = ? AND (
                    status = 'queued'
                    OR (status = 'paused' AND next_retry_at IS NOT NULL
                        AND next_retry_at <= ?)
                )
                """,
                (
                    current.isoformat(),
                    worker_token,
                    lease_expires_at.isoformat(),
                    job_id,
                    current.isoformat(),
                ),
            )
        return worker_token if cursor.rowcount == 1 else None

    def set_security_history_job_progress(
        self,
        job_id: str,
        progress: SecurityHistoryJobProgress,
        *,
        worker_token: str,
    ) -> SecurityHistoryJob:
        now = datetime.now(UTC)
        lease_expires_at = now + timedelta(seconds=SECURITY_HISTORY_JOB_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE security_history_jobs SET progress_json = ?, lease_expires_at = ?
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    progress.model_dump_json(),
                    lease_expires_at.isoformat(),
                    job_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise SecurityHistoryJobTransitionError(
                    "Security-history progress changed before the checkpoint committed"
                )
            row = connection.execute(
                "SELECT * FROM security_history_jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Security-history job disappeared")
            return self._security_history_job(row)

    def pause_security_history_job(
        self,
        job_id: str,
        progress: SecurityHistoryJobProgress,
        *,
        issue_code: str,
        issue_detail: str,
        retry_at: datetime,
        worker_token: str,
    ) -> SecurityHistoryJob:
        now = datetime.now(UTC)
        if retry_at <= now:
            retry_at = now + timedelta(seconds=1)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE security_history_jobs SET status = 'paused', progress_json = ?,
                    issue_code = ?, issue_detail = ?, next_retry_at = ?,
                    lease_expires_at = NULL, worker_token = NULL
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    progress.model_dump_json(),
                    issue_code,
                    issue_detail,
                    retry_at.isoformat(),
                    job_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise SecurityHistoryJobTransitionError(
                    "Security-history job changed before the pause committed"
                )
            row = connection.execute(
                "SELECT * FROM security_history_jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Security-history job disappeared")
            return self._security_history_job(row)

    def block_queued_security_history_job(
        self,
        job_id: str,
        *,
        issue_code: str,
        issue_detail: str,
    ) -> SecurityHistoryJob:
        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE security_history_jobs SET status = 'blocked', completed_at = ?,
                    issue_code = ?, issue_detail = ?, lease_expires_at = NULL,
                    worker_token = NULL, next_retry_at = NULL
                WHERE id = ? AND status = 'queued'
                """,
                (now.isoformat(), issue_code, issue_detail, job_id),
            )
            if cursor.rowcount != 1:
                raise SecurityHistoryJobTransitionError(
                    "Security-history job changed before it was blocked"
                )
            row = connection.execute(
                "SELECT * FROM security_history_jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Security-history job disappeared")
            return self._security_history_job(row)

    def finish_security_history_job(
        self,
        job_id: str,
        progress: SecurityHistoryJobProgress,
        *,
        status: str,
        worker_token: str,
        issue_code: str | None = None,
        issue_detail: str | None = None,
    ) -> SecurityHistoryJob:
        if status not in {"ready", "blocked", "failed"}:
            raise ValueError("Security-history jobs may finish only ready, blocked, or failed")
        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE security_history_jobs SET status = ?, completed_at = ?,
                    progress_json = ?, issue_code = ?, issue_detail = ?,
                    lease_expires_at = NULL, worker_token = NULL, next_retry_at = NULL
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    status,
                    now.isoformat(),
                    progress.model_dump_json(),
                    issue_code,
                    issue_detail,
                    job_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise SecurityHistoryJobTransitionError(
                    "Security-history job changed before completion committed"
                )
            row = connection.execute(
                "SELECT * FROM security_history_jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Security-history job disappeared")
            return self._security_history_job(row)

    def get_security_history_job(self, job_id: str) -> SecurityHistoryJob | None:
        with self._connect() as connection:
            self._recover_expired_security_history_jobs(connection, datetime.now(UTC))
            row = connection.execute(
                "SELECT * FROM security_history_jobs WHERE id = ?",
                (job_id,),
            ).fetchone()
        return self._security_history_job(row) if row is not None else None

    def get_latest_security_history_job(
        self,
        portfolio_id: str,
    ) -> SecurityHistoryJob | None:
        with self._connect() as connection:
            self._recover_expired_security_history_jobs(
                connection,
                datetime.now(UTC),
                portfolio_id=portfolio_id,
            )
            row = connection.execute(
                """
                SELECT * FROM security_history_jobs
                WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
        return self._security_history_job(row) if row is not None else None

    def list_runnable_security_history_job_ids(
        self,
        *,
        now: datetime | None = None,
    ) -> list[str]:
        current = now or datetime.now(UTC)
        with self._connect() as connection:
            self._recover_expired_security_history_jobs(connection, current)
            rows = connection.execute(
                """
                SELECT id FROM security_history_jobs
                WHERE status = 'queued'
                    OR (status = 'paused' AND next_retry_at IS NOT NULL
                        AND next_retry_at <= ?)
                ORDER BY requested_at
                """,
                (current.isoformat(),),
            ).fetchall()
        return [row["id"] for row in rows]

    def recover_stale_security_history_jobs(self) -> None:
        with self._connect() as connection:
            self._recover_expired_security_history_jobs(connection, datetime.now(UTC))

    def _recover_expired_security_history_jobs(
        self,
        connection: sqlite3.Connection,
        now: datetime,
        *,
        portfolio_id: str | None = None,
    ) -> None:
        query = (
            "SELECT id FROM security_history_jobs WHERE status = 'running' "
            "AND lease_expires_at IS NOT NULL AND lease_expires_at <= ?"
        )
        parameters: list[str] = [now.isoformat()]
        if portfolio_id is not None:
            query += " AND portfolio_id = ?"
            parameters.append(portfolio_id)
        rows = connection.execute(query, parameters).fetchall()
        retry_at = now + timedelta(seconds=1)
        for row in rows:
            connection.execute(
                """
                UPDATE security_history_jobs SET status = 'paused',
                    issue_code = 'worker_lease_expired',
                    issue_detail = ?, next_retry_at = ?, lease_expires_at = NULL,
                    worker_token = NULL WHERE id = ? AND status = 'running'
                """,
                (
                    "Security-history preparation stopped unexpectedly and will resume "
                    "from its completed securities.",
                    retry_at.isoformat(),
                    row["id"],
                ),
            )

    @staticmethod
    def _security_history_job(row: sqlite3.Row) -> SecurityHistoryJob:
        return SecurityHistoryJob(
            id=row["id"],
            portfolio_id=row["portfolio_id"],
            status=row["status"],
            provider=row["provider"],
            input_fingerprint=row["input_fingerprint"],
            requested_start=date.fromisoformat(row["requested_start"]),
            requested_end=date.fromisoformat(row["requested_end"]),
            requested_at=datetime.fromisoformat(row["requested_at"]),
            started_at=(datetime.fromisoformat(row["started_at"]) if row["started_at"] else None),
            completed_at=(
                datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None
            ),
            progress=SecurityHistoryJobProgress.model_validate_json(row["progress_json"]),
            issue_code=row["issue_code"],
            issue_detail=row["issue_detail"],
            next_retry_at=(
                datetime.fromisoformat(row["next_retry_at"]) if row["next_retry_at"] else None
            ),
        )

    def get_benchmark_cache_metadata(
        self,
        symbol: str,
        provider: str,
    ) -> BenchmarkCacheMetadata | None:
        return self.get_market_price_cache_metadata(symbol, provider)

    def get_passive_replica(self, portfolio_id: str) -> PassiveReplicaAnalysis | None:
        with self._connect() as connection:
            return self._get_passive_replica(connection, portfolio_id)

    @staticmethod
    def _get_passive_replica(
        connection: sqlite3.Connection,
        portfolio_id: str,
    ) -> PassiveReplicaAnalysis | None:
        row = connection.execute(
            "SELECT payload_json FROM passive_replicas WHERE portfolio_id = ?",
            (portfolio_id,),
        ).fetchone()
        if row is None:
            return None
        analysis = PassiveReplicaAnalysis.model_validate(
            decode_stored_payload(row["payload_json"], "passive_replica_analysis")
        )
        if analysis.available and not analysis.comparison_metrics:
            analysis = analysis.model_copy(
                update={"comparison_metrics": passive_replica_comparison_metrics(analysis.points)}
            )
        return passive_replica_with_derived_volatility_match(analysis)

    def create_or_get_passive_replica_compilation(
        self,
        portfolio_id: str,
        *,
        provider: str,
        catalog_version: str,
        input_fingerprint: str,
        progress: PassiveReplicaCompilationProgress,
    ) -> tuple[PassiveReplicaCompilation, bool]:
        compilation_id = str(uuid4())
        requested_at = datetime.now(UTC)
        lease_expires_at = requested_at + timedelta(
            seconds=PASSIVE_REPLICA_COMPILATION_LEASE_SECONDS
        )
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._recover_expired_passive_replica_compilations(
                connection,
                requested_at,
                portfolio_id=portfolio_id,
            )
            active = connection.execute(
                """
                SELECT * FROM passive_replica_compilations
                WHERE portfolio_id = ? AND status IN ('queued', 'running', 'paused')
                ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            if active is not None:
                return self._passive_replica_compilation(connection, active), False
            connection.execute(
                """
                INSERT INTO passive_replica_compilations (
                    id, portfolio_id, status, stage, provider, catalog_version,
                    input_fingerprint, requested_at, started_at, completed_at, issue_json,
                    progress_json, next_retry_at, prior_result_preserved, lease_expires_at,
                    worker_token
                ) VALUES (
                    ?, ?, 'queued', 'queued', ?, ?, ?, ?, NULL, NULL, NULL, ?, NULL, 0, ?, NULL
                )
                """,
                (
                    compilation_id,
                    portfolio_id,
                    provider,
                    catalog_version,
                    input_fingerprint,
                    requested_at.isoformat(),
                    progress.model_dump_json(),
                    lease_expires_at.isoformat(),
                ),
            )
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Passive-replica compilation was not persisted")
            return self._passive_replica_compilation(connection, row), True

    def claim_passive_replica_compilation(self, compilation_id: str) -> str | None:
        now = datetime.now(UTC)
        worker_token = str(uuid4())
        lease_expires_at = now + timedelta(seconds=PASSIVE_REPLICA_COMPILATION_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE passive_replica_compilations SET status = 'running',
                    started_at = COALESCE(started_at, ?), worker_token = ?, lease_expires_at = ?,
                    next_retry_at = NULL, issue_json = NULL
                WHERE id = ? AND worker_token IS NULL AND (
                    (status = 'queued' AND lease_expires_at IS NOT NULL AND lease_expires_at > ?)
                    OR (status = 'paused' AND next_retry_at IS NOT NULL AND next_retry_at <= ?)
                )
                """,
                (
                    now.isoformat(),
                    worker_token,
                    lease_expires_at.isoformat(),
                    compilation_id,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
        return worker_token if cursor.rowcount == 1 else None

    def set_passive_replica_compilation_stage(
        self,
        compilation_id: str,
        stage: PassiveReplicaCompilationStage,
        *,
        worker_token: str,
    ) -> PassiveReplicaCompilation:
        if stage in {"queued", "complete"}:
            raise PassiveReplicaCompilationTransitionError(
                "Running passive-replica work cannot transition to queued or complete directly"
            )
        now = datetime.now(UTC)
        lease_expires_at = now + timedelta(seconds=PASSIVE_REPLICA_COMPILATION_LEASE_SECONDS)
        stage_order = {
            "queued": 0,
            "market_data": 1,
            "factor_alignment": 2,
            "replica_fit": 3,
            "holdout_validation": 4,
            "persistence": 5,
            "complete": 6,
        }
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if row is None:
                raise KeyError("Passive-replica compilation not found")
            if not self._worker_owns_live_lease(row, worker_token, now):
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica compilation is not owned by a live worker lease"
                )
            if stage_order[stage] < stage_order[row["stage"]]:
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica compilation stages cannot move backwards"
                )
            cursor = connection.execute(
                """
                UPDATE passive_replica_compilations SET stage = ?, lease_expires_at = ?
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    stage,
                    lease_expires_at.isoformat(),
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica stage changed before the transition committed"
                )
            updated = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if updated is None:
                raise RuntimeError("Passive-replica compilation disappeared")
            return self._passive_replica_compilation(connection, updated)

    def set_passive_replica_compilation_progress(
        self,
        compilation_id: str,
        progress: PassiveReplicaCompilationProgress,
        *,
        worker_token: str,
    ) -> PassiveReplicaCompilation:
        now = datetime.now(UTC)
        lease_expires_at = now + timedelta(seconds=PASSIVE_REPLICA_COMPILATION_LEASE_SECONDS)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                UPDATE passive_replica_compilations SET progress_json = ?, lease_expires_at = ?
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    progress.model_dump_json(),
                    lease_expires_at.isoformat(),
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica progress changed before the checkpoint committed"
                )
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Passive-replica compilation disappeared")
            return self._passive_replica_compilation(connection, row)

    def pause_passive_replica_compilation(
        self,
        compilation_id: str,
        issue: PassiveReplicaCompilationIssue,
        progress: PassiveReplicaCompilationProgress,
        *,
        retry_at: datetime,
        worker_token: str,
    ) -> PassiveReplicaCompilation:
        now = datetime.now(UTC)
        if retry_at <= now:
            retry_at = now + timedelta(seconds=1)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            prior = connection.execute(
                "SELECT 1 FROM passive_replicas WHERE portfolio_id = "
                "(SELECT portfolio_id FROM passive_replica_compilations WHERE id = ?)",
                (compilation_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                UPDATE passive_replica_compilations SET status = 'paused', stage = ?,
                    completed_at = NULL, issue_json = ?, progress_json = ?, next_retry_at = ?,
                    prior_result_preserved = ?, lease_expires_at = NULL, worker_token = NULL
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    issue.stage,
                    issue.model_dump_json(),
                    progress.model_dump_json(),
                    retry_at.isoformat(),
                    int(prior is not None),
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica compilation changed before the pause committed"
                )
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Passive-replica compilation disappeared")
            return self._passive_replica_compilation(connection, row)

    def fail_passive_replica_compilation(
        self,
        compilation_id: str,
        issue: PassiveReplicaCompilationIssue,
        *,
        blocked: bool,
        worker_token: str,
    ) -> PassiveReplicaCompilation:
        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            prior = connection.execute(
                "SELECT 1 FROM passive_replicas WHERE portfolio_id = "
                "(SELECT portfolio_id FROM passive_replica_compilations WHERE id = ?)",
                (compilation_id,),
            ).fetchone()
            cursor = connection.execute(
                """
                UPDATE passive_replica_compilations SET status = ?, stage = ?, completed_at = ?,
                    issue_json = ?, prior_result_preserved = ?, lease_expires_at = NULL,
                    worker_token = NULL, next_retry_at = NULL
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (
                    "blocked" if blocked else "failed",
                    issue.stage,
                    now.isoformat(),
                    issue.model_dump_json(),
                    int(prior is not None),
                    compilation_id,
                    worker_token,
                    now.isoformat(),
                ),
            )
            if cursor.rowcount != 1:
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica compilation changed before failure committed"
                )
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Passive-replica compilation disappeared")
            return self._passive_replica_compilation(connection, row)

    def complete_passive_replica_compilation(
        self,
        compilation_id: str,
        analysis: PassiveReplicaAnalysis,
        *,
        worker_token: str,
    ) -> PassiveReplicaCompilation:
        if not analysis.available or analysis.compilation_id != compilation_id:
            raise ValueError("Only the matching ready passive replica can complete a run")
        now = datetime.now(UTC)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if (
                row is None
                or row["stage"] != "persistence"
                or not self._worker_owns_live_lease(row, worker_token, now)
            ):
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica compilation is not persistence-ready for this worker"
                )
            connection.execute(
                """
                INSERT INTO passive_replicas (
                    portfolio_id, compilation_id, payload_json, updated_at
                ) VALUES (?, ?, ?, ?)
                ON CONFLICT(portfolio_id) DO UPDATE SET
                    compilation_id = excluded.compilation_id,
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (
                    row["portfolio_id"],
                    compilation_id,
                    encode_stored_payload(
                        "passive_replica_analysis",
                        analysis.model_dump(mode="json"),
                    ),
                    now.isoformat(),
                ),
            )
            cursor = connection.execute(
                """
                UPDATE passive_replica_compilations SET status = 'ready', stage = 'complete',
                    completed_at = ?, issue_json = NULL, prior_result_preserved = 0,
                    lease_expires_at = NULL, worker_token = NULL, next_retry_at = NULL
                WHERE id = ? AND status = 'running' AND worker_token = ?
                    AND lease_expires_at IS NOT NULL AND lease_expires_at > ?
                """,
                (now.isoformat(), compilation_id, worker_token, now.isoformat()),
            )
            if cursor.rowcount != 1:
                raise PassiveReplicaCompilationTransitionError(
                    "Passive-replica completion changed before it committed"
                )
            updated = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            if updated is None:
                raise RuntimeError("Passive-replica compilation disappeared")
            return self._passive_replica_compilation(connection, updated)

    def get_passive_replica_compilation(
        self,
        compilation_id: str,
    ) -> PassiveReplicaCompilation | None:
        with self._connect() as connection:
            self._recover_expired_passive_replica_compilations(connection, datetime.now(UTC))
            row = connection.execute(
                "SELECT * FROM passive_replica_compilations WHERE id = ?",
                (compilation_id,),
            ).fetchone()
            return self._passive_replica_compilation(connection, row) if row else None

    def list_due_passive_replica_compilation_ids(
        self,
        *,
        now: datetime | None = None,
    ) -> list[str]:
        current = now or datetime.now(UTC)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id FROM passive_replica_compilations
                WHERE status = 'paused' AND next_retry_at IS NOT NULL AND next_retry_at <= ?
                ORDER BY next_retry_at, requested_at
                """,
                (current.isoformat(),),
            ).fetchall()
        return [row["id"] for row in rows]

    def get_latest_passive_replica_compilation(
        self,
        portfolio_id: str,
    ) -> PassiveReplicaCompilation | None:
        with self._connect() as connection:
            self._recover_expired_passive_replica_compilations(
                connection,
                datetime.now(UTC),
                portfolio_id=portfolio_id,
            )
            row = connection.execute(
                """
                SELECT * FROM passive_replica_compilations
                WHERE portfolio_id = ? ORDER BY requested_at DESC LIMIT 1
                """,
                (portfolio_id,),
            ).fetchone()
            return self._passive_replica_compilation(connection, row) if row else None

    def recover_stale_passive_replica_compilations(self) -> None:
        with self._connect() as connection:
            self._recover_expired_passive_replica_compilations(connection, datetime.now(UTC))

    def _recover_expired_passive_replica_compilations(
        self,
        connection: sqlite3.Connection,
        now: datetime,
        *,
        portfolio_id: str | None = None,
    ) -> None:
        query = (
            "SELECT * FROM passive_replica_compilations "
            "WHERE status IN ('queued', 'running') AND lease_expires_at <= ?"
        )
        parameters: list[str] = [now.isoformat()]
        if portfolio_id is not None:
            query += " AND portfolio_id = ?"
            parameters.append(portfolio_id)
        rows = connection.execute(query, parameters).fetchall()
        for row in rows:
            stage = row["stage"]
            issue = PassiveReplicaCompilationIssue(
                code="worker_lease_expired",
                message=(
                    "Passive-replica generation stopped before completion; retry the explicit "
                    "generation action."
                ),
                stage=stage,
                retryable=True,
            )
            prior = connection.execute(
                "SELECT 1 FROM passive_replicas WHERE portfolio_id = ?",
                (row["portfolio_id"],),
            ).fetchone()
            connection.execute(
                """
                UPDATE passive_replica_compilations SET status = 'failed', completed_at = ?,
                    issue_json = ?, prior_result_preserved = ?, lease_expires_at = NULL,
                    worker_token = NULL WHERE id = ? AND status IN ('queued', 'running')
                """,
                (
                    now.isoformat(),
                    issue.model_dump_json(),
                    int(prior is not None),
                    row["id"],
                ),
            )

    @staticmethod
    def _passive_replica_compilation(
        connection: sqlite3.Connection,
        row: sqlite3.Row,
    ) -> PassiveReplicaCompilation:
        issue = (
            PassiveReplicaCompilationIssue.model_validate_json(row["issue_json"])
            if row["issue_json"]
            else None
        )
        progress = PassiveReplicaCompilationProgress.model_validate_json(
            row["progress_json"] or "{}"
        )
        current = connection.execute(
            "SELECT 1 FROM passive_replicas WHERE portfolio_id = ? AND compilation_id = ?",
            (row["portfolio_id"], row["id"]),
        ).fetchone()
        return PassiveReplicaCompilation(
            id=row["id"],
            portfolio_id=row["portfolio_id"],
            status=row["status"],
            stage=row["stage"],
            provider=row["provider"],
            catalog_version=row["catalog_version"],
            input_fingerprint=row["input_fingerprint"],
            requested_at=datetime.fromisoformat(row["requested_at"]),
            started_at=(datetime.fromisoformat(row["started_at"]) if row["started_at"] else None),
            completed_at=(
                datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None
            ),
            issue=issue,
            progress=progress,
            next_retry_at=(
                datetime.fromisoformat(row["next_retry_at"]) if row["next_retry_at"] else None
            ),
            prior_result_preserved=bool(row["prior_result_preserved"]),
            current_result=current is not None,
        )

    @staticmethod
    def _portfolio(row: sqlite3.Row) -> PortfolioRecord:
        return PortfolioRecord(
            id=row["id"],
            name=row["name"],
            source_label=row["source_label"],
            snapshot_date=date.fromisoformat(row["snapshot_date"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            is_demo=bool(row["is_demo"]),
            revision_number=row["current_revision_number"],
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    @staticmethod
    def _holding(row: sqlite3.Row) -> Holding:
        return Holding(
            symbol=row["symbol"],
            name=row["name"],
            quantity=row["quantity"],
            price=row["price"],
            market_value=row["market_value"],
            cost_basis=row["cost_basis"],
            security_type=row["security_type"],
            source_security_type=row["source_security_type"],
            price_as_of=date.fromisoformat(row["price_as_of"]) if row["price_as_of"] else None,
            supported=bool(row["supported"]),
            exclusion_reason=row["exclusion_reason"],
        )

    @staticmethod
    def _factor_compilation(row: sqlite3.Row) -> FactorCompilation:
        issues = json.loads(row["issues_json"])
        for issue in issues:
            if "scope" in issue:
                continue
            if issue.get("code") in LEGACY_ANALYSIS_FACTOR_ISSUE_CODES:
                issue["scope"] = "analysis"
            elif issue.get("code") in LEGACY_REBALANCE_FACTOR_ISSUE_CODES:
                issue["scope"] = "rebalance"
        return FactorCompilation(
            id=row["id"],
            portfolio_id=row["portfolio_id"],
            status=row["status"],
            stage=row["stage"],
            provider=row["provider"],
            model_id=row["model_id"],
            formula_version=row["formula_version"],
            snapshot_fingerprint=row["snapshot_fingerprint"],
            requested_at=datetime.fromisoformat(row["requested_at"]),
            started_at=datetime.fromisoformat(row["started_at"]) if row["started_at"] else None,
            completed_at=(
                datetime.fromisoformat(row["completed_at"]) if row["completed_at"] else None
            ),
            next_retry_at=(
                datetime.fromisoformat(row["next_retry_at"]) if row["next_retry_at"] else None
            ),
            progress=FactorCompilationProgress.model_validate_json(row["progress_json"]),
            issues=[FactorCompilationIssue.model_validate(item) for item in issues],
            analysis_ready=bool(row["analysis_ready"]),
            rebalance_ready=bool(row["rebalance_ready"]),
            previous_model_preserved=bool(row["previous_model_preserved"]),
        )
