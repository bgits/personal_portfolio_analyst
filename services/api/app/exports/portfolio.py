from __future__ import annotations

from portfolio_analyst.contracts.factors import FACTOR_KEYS, FactorModelEvidence
from portfolio_analyst.types import DashboardData, TearSheetMetric

from app.exports.csv_format import CsvCell, build_csv, joined_text

HOLDINGS_HEADERS = [
    "symbol",
    "name",
    "quantity",
    "price",
    "market_value",
    "cost_basis",
    "security_type",
    "source_security_type",
    "price_as_of",
    "supported",
    "exclusion_reason",
    "portfolio_weight",
    "volatility",
    "risk_contribution",
    "modeled_capital_share",
    "risk_share_delta",
    "weighted_average_correlation",
]


def build_holdings_csv(data: DashboardData) -> str:
    return build_csv(
        HOLDINGS_HEADERS,
        [
            [
                item.symbol,
                item.name,
                item.quantity,
                item.price,
                item.market_value,
                item.cost_basis,
                item.security_type,
                item.source_security_type,
                item.price_as_of,
                item.supported,
                item.exclusion_reason,
                item.weight,
                item.volatility,
                item.risk_contribution,
                item.modeled_capital_share,
                item.risk_share_delta,
                item.weighted_average_correlation,
            ]
            for item in data.holdings
        ],
    )


def _portfolio_summary(data: DashboardData) -> str:
    portfolio = data.portfolio
    concentration = data.concentration
    return build_csv(
        [
            "portfolio_id",
            "portfolio_name",
            "source_label",
            "snapshot_date",
            "revision_number",
            "is_demo",
            "created_at",
            "updated_at",
            "analysis_generated_at",
            "total_value",
            "holding_count",
            "largest_symbol",
            "largest_weight",
            "top_five_weight",
            "effective_holdings",
        ],
        [
            [
                portfolio.id,
                portfolio.name,
                portfolio.source_label,
                portfolio.snapshot_date,
                portfolio.revision_number,
                portfolio.is_demo,
                portfolio.created_at,
                portfolio.updated_at,
                data.generated_at,
                concentration.total_value,
                concentration.holding_count,
                concentration.largest_symbol,
                concentration.largest_weight,
                concentration.top_five_weight,
                concentration.effective_holdings,
            ]
        ],
    )


def _allocation(data: DashboardData) -> str:
    return build_csv(
        ["label", "value", "weight"],
        [[item.label, item.value, item.weight] for item in data.allocation],
    )


def _risk_summary(data: DashboardData) -> str:
    risk = data.risk
    evidence = risk.evidence
    matrix = risk.matrix
    return build_csv(
        [
            "available",
            "model",
            "modeled_volatility",
            "effective_risk_contributors",
            "largest_contributor_symbol",
            "largest_contributor_share",
            "largest_contributor_delta",
            "diversification_benefit",
            "coverage",
            "detail",
            "evidence_status",
            "evidence_confidence",
            "provider",
            "estimator",
            "start_date",
            "end_date",
            "security_return_observations",
            "annualization_periods",
            "shrinkage",
            "observed_inputs",
            "assumed_inputs",
            "limitations",
            "matrix_exported_assets",
            "matrix_total_modeled_assets",
            "matrix_exported_value_share",
        ],
        [
            [
                risk.available,
                risk.model,
                risk.modeled_volatility,
                risk.effective_risk_contributors,
                risk.largest_contributor_symbol,
                risk.largest_contributor_share,
                risk.largest_contributor_delta,
                risk.diversification_benefit,
                risk.coverage,
                risk.detail,
                evidence.status,
                evidence.confidence,
                evidence.provider,
                evidence.estimator,
                evidence.start_date,
                evidence.end_date,
                evidence.security_return_observations,
                evidence.annualization_periods,
                evidence.shrinkage,
                joined_text(evidence.observed_inputs),
                joined_text(evidence.assumed_inputs),
                joined_text(evidence.limitations),
                len(matrix.symbols) if matrix else 0,
                matrix.total_modeled_assets if matrix else 0,
                matrix.default_displayed_modeled_value_share if matrix else None,
            ]
        ],
    )


def _risk_matrix(data: DashboardData) -> str:
    matrix = data.risk.matrix
    rows: list[list[CsvCell]] = []
    if matrix is not None:
        for row_index, row_symbol in enumerate(matrix.symbols):
            for column_index, column_symbol in enumerate(matrix.symbols):
                rows.append(
                    [
                        row_symbol,
                        column_symbol,
                        matrix.correlation[row_index][column_index],
                        matrix.covariance[row_index][column_index],
                    ]
                )
    return build_csv(["symbol_a", "symbol_b", "correlation", "covariance"], rows)


def _risk_exclusions(data: DashboardData) -> str:
    rows: list[list[CsvCell]] = [
        ["asset_exclusion", item.symbol, item.reason, None, None, None, None]
        for item in data.risk.evidence.exclusions
    ]
    rows.extend(
        [
            "history_exception",
            item.symbol,
            item.reason,
            item.portfolio_weight,
            item.price_observations,
            item.standard_price_observations,
            item.shared_price_observations,
        ]
        for item in data.risk.evidence.history_exceptions
    )
    return build_csv(
        [
            "record_type",
            "symbol",
            "reason",
            "portfolio_weight",
            "price_observations",
            "standard_price_observations",
            "shared_price_observations",
        ],
        rows,
    )


def _stress_scenarios(data: DashboardData) -> str:
    return build_csv(
        [
            "scenario_key",
            "label",
            "kind",
            "shock",
            "affected_symbols",
            "affected_weight",
            "portfolio_impact",
            "value_impact",
            "ending_value",
            "detail",
        ],
        [
            [
                item.key,
                item.label,
                item.kind,
                item.shock,
                joined_text(item.affected_symbols),
                item.affected_weight,
                item.portfolio_impact,
                item.value_impact,
                item.ending_value,
                item.detail,
            ]
            for item in data.risk.stress_scenarios
        ],
    )


def _benchmark_stress_files(data: DashboardData) -> dict[str, str]:
    stress = data.risk.benchmark_stress
    summary_rows: list[list[CsvCell]] = []
    holding_rows: list[list[CsvCell]] = []
    exclusion_rows: list[list[CsvCell]] = []
    if stress is not None:
        summary_rows.append(
            [
                stress.available,
                stress.gate,
                stress.benchmark_symbol,
                stress.benchmark_name,
                stress.benchmark_provider,
                stress.shock,
                stress.methodology,
                stress.detail,
                stress.beta_coverage,
                stress.modeled_weight,
                stress.unchanged_weight,
                stress.cash_weight,
                stress.portfolio_beta,
                stress.portfolio_impact,
                stress.relative_impact,
                stress.value_impact,
                stress.ending_value,
                stress.minimum_observations,
                joined_text(stress.limitations),
            ]
        )
        holding_rows.extend(
            [
                item.symbol,
                item.name,
                item.market_value,
                item.portfolio_weight,
                item.beta,
                item.estimated_return,
                item.value_impact,
                item.portfolio_impact,
                item.observations,
                item.observation_start_date,
                item.observation_end_date,
                item.loss_floor_applied,
            ]
            for item in stress.drivers
        )
        exclusion_rows.extend(
            [item.symbol, item.name, item.portfolio_weight, item.reason]
            for item in stress.exclusions
        )
    return {
        "benchmark_stress_summary.csv": build_csv(
            [
                "available",
                "gate",
                "benchmark_symbol",
                "benchmark_name",
                "benchmark_provider",
                "shock",
                "methodology",
                "detail",
                "beta_coverage",
                "modeled_weight",
                "unchanged_weight",
                "cash_weight",
                "portfolio_beta",
                "portfolio_impact",
                "relative_impact",
                "value_impact",
                "ending_value",
                "minimum_observations",
                "limitations",
            ],
            summary_rows,
        ),
        "benchmark_stress_holdings.csv": build_csv(
            [
                "symbol",
                "name",
                "market_value",
                "portfolio_weight",
                "beta",
                "estimated_return",
                "value_impact",
                "portfolio_impact",
                "observations",
                "observation_start_date",
                "observation_end_date",
                "loss_floor_applied",
            ],
            holding_rows,
        ),
        "benchmark_stress_exclusions.csv": build_csv(
            ["symbol", "name", "portfolio_weight", "reason"],
            exclusion_rows,
        ),
    }


def _factor_files(data: DashboardData, factor_model: FactorModelEvidence | None) -> dict[str, str]:
    analysis = data.factor_analysis
    exposure_rows: list[list[CsvCell]] = []
    driver_rows: list[list[CsvCell]] = []
    for exposure in analysis.exposures:
        coverage = exposure.coverage
        exposure_rows.append(
            [
                exposure.key,
                exposure.label,
                exposure.direction,
                exposure.available,
                exposure.gate,
                exposure.score,
                exposure.score_scope,
                exposure.lower_bound,
                exposure.upper_bound,
                exposure.status,
                coverage.covered_weight,
                coverage.direct_weight,
                coverage.returns_based_weight,
                coverage.provided_weight,
                coverage.unavailable_weight,
                coverage.direct_holdings,
                coverage.returns_based_holdings,
                coverage.provided_holdings,
                coverage.unavailable_holdings,
            ]
        )
        for direction, drivers in (
            ("positive", exposure.positive_drivers),
            ("negative", exposure.negative_drivers),
        ):
            driver_rows.extend(
                [
                    exposure.key,
                    direction,
                    item.symbol,
                    item.name,
                    item.portfolio_weight,
                    item.security_exposure,
                    item.contribution,
                    item.evidence_kind,
                ]
                for item in drivers
            )
    group_rows = [
        [group_type, item.label, item.weight]
        for group_type, items in (
            ("sector", analysis.sectors),
            ("theme", analysis.themes),
            ("country", analysis.countries),
        )
        for item in items
    ]
    source_rows = [
        [item.source_label, item.source_version, item.as_of_date, item.retrieved_at]
        for item in analysis.source_manifest
    ]
    candidate_rows = [
        [
            item.symbol,
            item.name,
            item.profile_kind,
            item.instrument_kind,
            item.current_weight,
            item.approval_kind,
            joined_text(item.available_factor_keys),
        ]
        for item in analysis.completion_candidates
    ]
    policy = analysis.default_policy
    policy_rows = [
        [
            policy.label,
            policy.max_position_weight,
            policy.max_sector_weight,
            policy.max_theme_weight,
            policy.min_completion_weight,
            policy.max_completion_sleeve_weight,
            policy.turnover_limit,
            joined_text(policy.enabled_factor_keys),
            joined_text(policy.completion_destination_symbols),
            policy.sector_constraint_enabled,
            policy.theme_constraint_enabled,
        ]
    ]
    band_rows = [
        [item.key, item.label, item.direction, item.lower_bound, item.upper_bound]
        for item in policy.factor_bands
    ]
    profile_rows: list[list[CsvCell]] = []
    if factor_model is not None:
        for profile in factor_model.profiles:
            if profile.factor_estimates:
                profile_rows.extend(
                    [
                        profile.symbol,
                        profile.name,
                        profile.profile_kind,
                        profile.instrument_kind,
                        profile.sector,
                        profile.theme,
                        profile.country,
                        estimate.key,
                        estimate.value,
                        estimate.tier,
                        estimate.source_label,
                        estimate.source_version,
                        estimate.as_of_date,
                        estimate.observation_start_date,
                        estimate.observation_end_date,
                        estimate.observation_count,
                        estimate.minimum_observation_count,
                        estimate.formula_version,
                        estimate.reason_code,
                        estimate.reason,
                    ]
                    for estimate in profile.factor_estimates
                )
            elif profile.exposures is not None:
                profile_rows.extend(
                    [
                        profile.symbol,
                        profile.name,
                        profile.profile_kind,
                        profile.instrument_kind,
                        profile.sector,
                        profile.theme,
                        profile.country,
                        key,
                        getattr(profile.exposures, key),
                        "provided_model",
                        factor_model.source_label,
                        None,
                        factor_model.as_of_date,
                        None,
                        None,
                        None,
                        None,
                        factor_model.formula_version,
                        None,
                        None,
                    ]
                    for key in FACTOR_KEYS
                )
    return {
        "factor_exposures.csv": build_csv(
            [
                "factor_key",
                "label",
                "direction",
                "available",
                "gate",
                "score",
                "score_scope",
                "lower_bound",
                "upper_bound",
                "status",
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
            exposure_rows,
        ),
        "factor_drivers.csv": build_csv(
            [
                "factor_key",
                "direction",
                "symbol",
                "name",
                "portfolio_weight",
                "security_exposure",
                "contribution",
                "evidence_kind",
            ],
            driver_rows,
        ),
        "factor_groups.csv": build_csv(["group_type", "label", "weight"], group_rows),
        "factor_exclusions.csv": build_csv(
            ["symbol", "name", "weight", "reason"],
            [[item.symbol, item.name, item.weight, item.reason] for item in analysis.exclusions],
        ),
        "factor_source_manifest.csv": build_csv(
            ["source_label", "source_version", "as_of_date", "retrieved_at"],
            source_rows,
        ),
        "factor_completion_candidates.csv": build_csv(
            [
                "symbol",
                "name",
                "profile_kind",
                "instrument_kind",
                "current_weight",
                "approval_kind",
                "available_factor_keys",
            ],
            candidate_rows,
        ),
        "factor_policy.csv": build_csv(
            [
                "label",
                "max_position_weight",
                "max_sector_weight",
                "max_theme_weight",
                "min_completion_weight",
                "max_completion_sleeve_weight",
                "turnover_limit",
                "enabled_factor_keys",
                "completion_destination_symbols",
                "sector_constraint_enabled",
                "theme_constraint_enabled",
            ],
            policy_rows,
        ),
        "factor_policy_bands.csv": build_csv(
            ["factor_key", "label", "direction", "lower_bound", "upper_bound"],
            band_rows,
        ),
        "factor_profiles.csv": build_csv(
            [
                "symbol",
                "name",
                "profile_kind",
                "instrument_kind",
                "sector",
                "theme",
                "country",
                "factor_key",
                "factor_value",
                "evidence_tier",
                "source_label",
                "source_version",
                "as_of_date",
                "observation_start_date",
                "observation_end_date",
                "observation_count",
                "minimum_observation_count",
                "formula_version",
                "reason_code",
                "reason",
            ],
            profile_rows,
        ),
    }


def _passive_replica_files(data: DashboardData) -> dict[str, str]:
    replica = data.passive_replica
    diagnostics = replica.diagnostics
    summary = build_csv(
        [
            "available",
            "gate",
            "methodology",
            "detail",
            "model_id",
            "formula_version",
            "catalog_version",
            "compilation_id",
            "generated_at",
            "as_of_date",
            "evidence_status",
            "source_label",
            "factor_source_version",
            "training_start_date",
            "training_end_date",
            "training_observations",
            "holdout_start_date",
            "holdout_end_date",
            "holdout_observations",
            "full_start_date",
            "full_end_date",
            "full_observations",
            "return_convention",
            "training_tracking_error",
            "holdout_tracking_error",
            "holdout_correlation",
            "holdout_r_squared",
            "holdout_portfolio_return",
            "holdout_replica_return",
            "holdout_residual_return",
            "factor_loading_rmse",
        ],
        [
            [
                replica.available,
                replica.gate,
                replica.methodology,
                replica.detail,
                replica.model_id,
                replica.formula_version,
                replica.catalog_version,
                replica.compilation_id,
                replica.generated_at,
                replica.as_of_date,
                replica.evidence_status,
                replica.source_label,
                replica.factor_source_version,
                replica.training_start_date,
                replica.training_end_date,
                replica.training_observations,
                replica.holdout_start_date,
                replica.holdout_end_date,
                replica.holdout_observations,
                replica.full_start_date,
                replica.full_end_date,
                replica.full_observations,
                replica.return_convention,
                diagnostics.training_tracking_error if diagnostics else None,
                diagnostics.holdout_tracking_error if diagnostics else None,
                diagnostics.holdout_correlation if diagnostics else None,
                diagnostics.holdout_r_squared if diagnostics else None,
                diagnostics.holdout_portfolio_return if diagnostics else None,
                diagnostics.holdout_replica_return if diagnostics else None,
                diagnostics.holdout_residual_return if diagnostics else None,
                diagnostics.factor_loading_rmse if diagnostics else None,
            ]
        ],
    )
    metrics: list[list[CsvCell]] = [
        [
            "holdout_comparison",
            item.key,
            item.label,
            item.format,
            item.portfolio_value,
            item.replica_value,
            item.benchmark_value,
            "available",
            item.detail,
        ]
        for item in replica.comparison_metrics
    ]
    for scope, items in (
        ("full_replica", replica.full_period_metrics),
        ("full_portfolio", replica.full_period_portfolio_metrics),
        ("full_benchmark", replica.full_period_benchmark_metrics),
    ):
        metrics.extend(_passive_metric_rows(scope, items))
    path_points = replica.full_points or replica.points
    path_scope = "full" if replica.full_points else "holdout"
    return {
        "passive_replica_summary.csv": summary,
        "passive_replica_weights.csv": build_csv(
            ["symbol", "name", "category", "weight", "official_url"],
            [
                [item.symbol, item.name, item.category, item.weight, item.official_url]
                for item in replica.weights
            ],
        ),
        "passive_replica_factor_loadings.csv": build_csv(
            ["factor_key", "label", "portfolio_loading", "replica_loading", "difference"],
            [
                [
                    item.key,
                    item.label,
                    item.portfolio_loading,
                    item.replica_loading,
                    item.difference,
                ]
                for item in replica.factor_loadings
            ],
        ),
        "passive_replica_metrics.csv": build_csv(
            [
                "scope",
                "metric_key",
                "label",
                "format",
                "portfolio_value",
                "replica_value",
                "benchmark_value",
                "status",
                "detail",
            ],
            metrics,
        ),
        "passive_replica_path.csv": build_csv(
            [
                "path_scope",
                "observation_date",
                "portfolio_cumulative_return",
                "replica_cumulative_return",
                "benchmark_cumulative_return",
                "portfolio_volatility_matched_to_replica_cumulative_return",
            ],
            [
                [
                    path_scope,
                    item.observation_date,
                    item.portfolio_cumulative_return,
                    item.replica_cumulative_return,
                    item.benchmark_cumulative_return,
                    item.portfolio_volatility_matched_to_replica_cumulative_return,
                ]
                for item in path_points
            ],
        ),
        "passive_replica_catalog.csv": build_csv(
            ["symbol", "name", "category", "sponsor", "tracked_exposure", "official_url"],
            [
                [
                    item.symbol,
                    item.name,
                    item.category,
                    item.sponsor,
                    item.tracked_exposure,
                    item.official_url,
                ]
                for item in data.passive_replica_catalog
            ],
        ),
    }


def _passive_metric_rows(scope: str, metrics: list[TearSheetMetric]) -> list[list[CsvCell]]:
    value_index = {
        "full_portfolio": 4,
        "full_replica": 5,
        "full_benchmark": 6,
    }[scope]
    rows: list[list[CsvCell]] = []
    for item in metrics:
        values: list[CsvCell] = [None, None, None]
        values[value_index - 4] = item.value
        rows.append(
            [
                scope,
                item.key,
                item.label,
                item.format,
                *values,
                item.status,
                item.detail,
            ]
        )
    return rows


def _optimization_files(data: DashboardData) -> dict[str, str]:
    summaries: list[list[CsvCell]] = []
    targets: list[list[CsvCell]] = []
    for item in data.optimizations:
        summaries.append(
            [
                "snapshot_optimization",
                item.method,
                item.label,
                item.modeled_volatility,
                None,
                None,
                item.turnover,
                item.solver_success,
                item.solver_message,
            ]
        )
        targets.extend(
            [
                "snapshot_optimization",
                item.method,
                target.symbol,
                target.current_weight,
                target.target_weight,
                target.change_weight,
                target.change_value,
            ]
            for target in item.target_weights
        )
    for item in data.efficient_frontier.portfolios:
        summaries.append(
            [
                "efficient_frontier_portfolio",
                item.method,
                item.label,
                item.modeled_volatility,
                item.annual_return,
                item.sharpe_ratio,
                item.turnover,
                item.solver_success,
                item.solver_message,
            ]
        )
        targets.extend(
            [
                "efficient_frontier_portfolio",
                item.method,
                target.symbol,
                target.current_weight,
                target.target_weight,
                target.change_weight,
                target.change_value,
            ]
            for target in item.target_weights
        )
    frontier = data.efficient_frontier
    points = [*frontier.points, *frontier.feasible_portfolios]
    point_rows = [
        [item.id, item.kind, item.volatility, item.annual_return, item.sharpe_ratio, item.turnover]
        for item in points
    ]
    candidate_symbols = set(frontier.candidate_symbols)
    weight_rows = [
        [item.id, item.kind, symbol, weight, symbol in candidate_symbols]
        for item in points
        for symbol, weight in zip(frontier.symbols, item.weights, strict=True)
    ]
    return {
        "optimization_summary.csv": build_csv(
            [
                "source",
                "method",
                "label",
                "modeled_volatility",
                "annual_return",
                "sharpe_ratio",
                "turnover",
                "solver_success",
                "solver_message",
            ],
            summaries,
        ),
        "optimization_targets.csv": build_csv(
            [
                "source",
                "method",
                "symbol",
                "current_weight",
                "target_weight",
                "change_weight",
                "change_value",
            ],
            targets,
        ),
        "efficient_frontier_summary.csv": build_csv(
            [
                "available",
                "gate",
                "detail",
                "return_methodology",
                "risk_free_rate",
                "weight_cap",
                "start_date",
                "end_date",
                "observations",
                "model",
                "modeled_value",
                "symbols",
                "current_weights",
            ],
            [
                [
                    frontier.available,
                    frontier.gate,
                    frontier.detail,
                    frontier.return_methodology,
                    frontier.risk_free_rate,
                    frontier.weight_cap,
                    frontier.start_date,
                    frontier.end_date,
                    frontier.observations,
                    frontier.model,
                    frontier.modeled_value,
                    joined_text(frontier.symbols),
                    joined_text(frontier.current_weights),
                ]
            ],
        ),
        "efficient_frontier_points.csv": build_csv(
            ["point_id", "kind", "volatility", "annual_return", "sharpe_ratio", "turnover"],
            point_rows,
        ),
        "efficient_frontier_weights.csv": build_csv(
            ["point_id", "kind", "symbol", "weight", "candidate_asset"],
            weight_rows,
        ),
    }


def build_portfolio_files(
    data: DashboardData,
    factor_model: FactorModelEvidence | None = None,
) -> dict[str, str]:
    files = {
        "portfolio_summary.csv": _portfolio_summary(data),
        "holdings.csv": build_holdings_csv(data),
        "allocation.csv": _allocation(data),
        "risk_summary.csv": _risk_summary(data),
        "risk_matrix.csv": _risk_matrix(data),
        "risk_exclusions.csv": _risk_exclusions(data),
        "stress_scenarios.csv": _stress_scenarios(data),
    }
    files.update(_benchmark_stress_files(data))
    files.update(_factor_files(data, factor_model))
    files.update(_passive_replica_files(data))
    files.update(_optimization_files(data))
    return files
