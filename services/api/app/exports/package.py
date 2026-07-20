from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime

from portfolio_analyst.contracts.factors import FactorModelEvidence
from portfolio_analyst.types import DashboardData

from app.exports.csv_format import CsvCell, build_csv
from app.exports.performance import build_performance_files
from app.exports.portfolio import build_portfolio_files
from app.exports.status import build_status_files

ANALYSIS_EXPORT_SCHEMA_VERSION = 1


def _manifest_csv(
    data: DashboardData,
    file_names: list[str],
    *,
    export_generated_at: datetime,
    factor_profiles_included: bool,
) -> str:
    portfolio = data.portfolio
    rows: list[list[CsvCell]] = [
        ["export_schema_version", ANALYSIS_EXPORT_SCHEMA_VERSION],
        ["portfolio_id", portfolio.id],
        ["portfolio_name", portfolio.name],
        ["portfolio_source_label", portfolio.source_label],
        ["portfolio_snapshot_date", portfolio.snapshot_date],
        ["portfolio_revision_number", portfolio.revision_number],
        ["portfolio_is_demo", portfolio.is_demo],
        ["export_generated_at", export_generated_at],
        ["analysis_generated_at", data.generated_at],
        ["daily_returns_available", data.daily_returns.available],
        ["daily_returns_evidence_status", data.daily_returns.evidence_status],
        ["daily_returns_methodology", data.daily_returns.methodology],
        ["daily_returns_start_date", data.daily_returns.start_date],
        ["daily_returns_end_date", data.daily_returns.end_date],
        ["benchmark_available", data.benchmark.available],
        ["benchmark_symbol", data.benchmark.symbol],
        ["benchmark_provider", data.benchmark.provider],
        ["benchmark_methodology", data.benchmark.methodology],
        ["risk_available", data.risk.available],
        ["risk_model", data.risk.model],
        ["risk_evidence_status", data.risk.evidence.status],
        ["factor_analysis_available", data.factor_analysis.available],
        ["factor_analysis_gate", data.factor_analysis.gate],
        ["factor_model_id", data.factor_analysis.model_id],
        ["factor_source_label", data.factor_analysis.source_label],
        ["factor_as_of_date", data.factor_analysis.as_of_date],
        ["factor_profiles_included", factor_profiles_included],
        ["passive_replica_available", data.passive_replica.available],
        ["passive_replica_gate", data.passive_replica.gate],
        ["passive_replica_model_id", data.passive_replica.model_id],
        ["passive_replica_formula_version", data.passive_replica.formula_version],
        ["passive_replica_catalog_version", data.passive_replica.catalog_version],
        ["performance_comparison_available", data.tear_sheet.comparison_available],
        [
            "risk_matrix_scope",
            (
                "unavailable"
                if data.risk.matrix is None
                else (
                    "full_modeled_universe"
                    if len(data.risk.matrix.symbols) == data.risk.matrix.total_modeled_assets
                    else "stored_dashboard_projection"
                )
            ),
        ],
        ["included_file_count", len(file_names) + 1],
        [
            "export_boundary",
            (
                "Normalized local analysis only; excludes raw brokerage uploads, account "
                "identifiers, provider response bodies, credentials, and unsaved scenarios."
            ),
        ],
    ]
    rows.extend(["included_file", file_name] for file_name in ["manifest.csv", *file_names])
    return build_csv(["field", "value"], rows)


def _zip_info(file_name: str, generated_at: datetime) -> zipfile.ZipInfo:
    year = max(1980, min(2107, generated_at.year))
    info = zipfile.ZipInfo(
        file_name,
        date_time=(
            year,
            generated_at.month,
            generated_at.day,
            generated_at.hour,
            generated_at.minute,
            generated_at.second,
        ),
    )
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o600 << 16
    return info


def build_analysis_export_zip(
    data: DashboardData,
    factor_model: FactorModelEvidence | None = None,
) -> bytes:
    export_generated_at = datetime.now(UTC)
    files = build_portfolio_files(data, factor_model)
    files.update(build_performance_files(data))
    files.update(build_status_files(data))
    ordered_names = sorted(files)
    manifest = _manifest_csv(
        data,
        ordered_names,
        export_generated_at=export_generated_at,
        factor_profiles_included=factor_model is not None,
    )
    output = io.BytesIO()
    with zipfile.ZipFile(output, mode="w") as archive:
        archive.writestr(
            _zip_info("manifest.csv", export_generated_at),
            manifest.encode("utf-8"),
        )
        for file_name in ordered_names:
            archive.writestr(
                _zip_info(file_name, export_generated_at),
                files[file_name].encode("utf-8"),
            )
    return output.getvalue()
