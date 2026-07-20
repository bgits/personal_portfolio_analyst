from __future__ import annotations

from portfolio_analyst.types import DashboardData

from app.exports.csv_format import CsvCell, build_csv, joined_text


def _factor_compilation_files(data: DashboardData) -> dict[str, str]:
    compilation = data.factor_compilation
    summary_rows: list[list[CsvCell]] = []
    coverage_rows: list[list[CsvCell]] = []
    issue_rows: list[list[CsvCell]] = []
    if compilation is not None:
        progress = compilation.progress
        summary_rows.append(
            [
                compilation.id,
                compilation.portfolio_id,
                compilation.status,
                compilation.stage,
                compilation.provider,
                compilation.model_id,
                compilation.formula_version,
                compilation.snapshot_fingerprint,
                compilation.requested_at,
                compilation.started_at,
                compilation.completed_at,
                compilation.next_retry_at,
                compilation.analysis_ready,
                compilation.rebalance_ready,
                compilation.previous_model_preserved,
                compilation.current_model,
                progress.total_holdings,
                progress.completed_holdings,
                progress.covered_holdings,
                progress.coverage,
                progress.direct_estimates,
                progress.returns_based_estimates,
                progress.provided_estimates,
                progress.unavailable_estimates,
                progress.cached_holdings,
                progress.fetched_holdings,
                joined_text(progress.completed_symbol_ids),
            ]
        )
        coverage_rows.extend(
            [
                item.key,
                item.available,
                item.gate,
                item.coverage.covered_weight,
                item.coverage.direct_weight,
                item.coverage.returns_based_weight,
                item.coverage.provided_weight,
                item.coverage.unavailable_weight,
                item.coverage.direct_holdings,
                item.coverage.returns_based_holdings,
                item.coverage.provided_holdings,
                item.coverage.unavailable_holdings,
            ]
            for item in progress.factor_coverage
        )
        issue_rows.extend(
            [
                item.code,
                item.message,
                item.stage,
                item.retryable,
                item.symbol,
                item.scope,
            ]
            for item in compilation.issues
        )
    return {
        "factor_compilation.csv": build_csv(
            [
                "compilation_id",
                "portfolio_id",
                "status",
                "stage",
                "provider",
                "model_id",
                "formula_version",
                "snapshot_fingerprint",
                "requested_at",
                "started_at",
                "completed_at",
                "next_retry_at",
                "analysis_ready",
                "rebalance_ready",
                "previous_model_preserved",
                "current_model",
                "total_holdings",
                "completed_holdings",
                "covered_holdings",
                "coverage",
                "direct_estimates",
                "returns_based_estimates",
                "provided_estimates",
                "unavailable_estimates",
                "cached_holdings",
                "fetched_holdings",
                "completed_symbols",
            ],
            summary_rows,
        ),
        "factor_compilation_coverage.csv": build_csv(
            [
                "factor_key",
                "available",
                "gate",
                "covered_weight",
                "direct_weight",
                "returns_based_weight",
                "provided_weight",
                "unavailable_weight",
                "direct_holdings",
                "returns_based_holdings",
                "provided_holdings",
                "unavailable_holdings",
            ],
            coverage_rows,
        ),
        "factor_compilation_issues.csv": build_csv(
            ["code", "message", "stage", "retryable", "symbol", "scope"],
            issue_rows,
        ),
    }


def _passive_replica_compilation_files(data: DashboardData) -> dict[str, str]:
    compilation = data.passive_replica_compilation
    summary_rows: list[list[CsvCell]] = []
    issue_rows: list[list[CsvCell]] = []
    if compilation is not None:
        progress = compilation.progress
        summary_rows.append(
            [
                compilation.id,
                compilation.portfolio_id,
                compilation.status,
                compilation.stage,
                compilation.provider,
                compilation.catalog_version,
                compilation.input_fingerprint,
                compilation.requested_at,
                compilation.started_at,
                compilation.completed_at,
                compilation.next_retry_at,
                compilation.prior_result_preserved,
                compilation.current_result,
                progress.total_symbols,
                progress.completed_symbols,
                progress.cached_symbols,
                progress.fetched_symbols,
                progress.active_symbol,
                joined_text(progress.completed_symbol_ids),
            ]
        )
        if compilation.issue is not None:
            issue_rows.append(
                [
                    compilation.issue.code,
                    compilation.issue.message,
                    compilation.issue.stage,
                    compilation.issue.retryable,
                ]
            )
    return {
        "passive_replica_compilation.csv": build_csv(
            [
                "compilation_id",
                "portfolio_id",
                "status",
                "stage",
                "provider",
                "catalog_version",
                "input_fingerprint",
                "requested_at",
                "started_at",
                "completed_at",
                "next_retry_at",
                "prior_result_preserved",
                "current_result",
                "total_symbols",
                "completed_symbols",
                "cached_symbols",
                "fetched_symbols",
                "active_symbol",
                "completed_symbol_ids",
            ],
            summary_rows,
        ),
        "passive_replica_compilation_issues.csv": build_csv(
            ["code", "message", "stage", "retryable"],
            issue_rows,
        ),
    }


def build_status_files(data: DashboardData) -> dict[str, str]:
    preparation = data.analysis_preparation
    preparation_rows: list[list[CsvCell]] = []
    task_rows: list[list[CsvCell]] = []
    if preparation is not None:
        preparation_rows.append(
            [
                preparation.status,
                preparation.detail,
                preparation.market_data_configured,
                preparation.factor_source_configured,
                preparation.requested_at,
                preparation.estimated_ready_at,
                preparation.estimate_detail,
            ]
        )
        task_rows.extend(
            [
                item.key,
                item.label,
                item.status,
                item.detail,
                item.completed_units,
                item.total_units,
                item.cached_units,
                item.fetched_units,
                item.next_retry_at,
                item.estimated_ready_at,
            ]
            for item in preparation.tasks
        )
    files = {
        "capabilities.csv": build_csv(
            ["capability_key", "label", "available", "status", "detail"],
            [
                [item.key, item.label, item.available, item.status, item.detail]
                for item in data.capabilities
            ],
        ),
        "validation_issues.csv": build_csv(
            ["code", "severity", "message", "field", "row"],
            [
                [item.code, item.severity, item.message, item.field, item.row]
                for item in data.validation_issues
            ],
        ),
        "analysis_preparation.csv": build_csv(
            [
                "status",
                "detail",
                "market_data_configured",
                "factor_source_configured",
                "requested_at",
                "estimated_ready_at",
                "estimate_detail",
            ],
            preparation_rows,
        ),
        "analysis_preparation_tasks.csv": build_csv(
            [
                "task_key",
                "label",
                "status",
                "detail",
                "completed_units",
                "total_units",
                "cached_units",
                "fetched_units",
                "next_retry_at",
                "estimated_ready_at",
            ],
            task_rows,
        ),
    }
    files.update(_factor_compilation_files(data))
    files.update(_passive_replica_compilation_files(data))
    return files
