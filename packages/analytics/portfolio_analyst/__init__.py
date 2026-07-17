"""Deterministic portfolio ingestion and analytics."""

from portfolio_analyst.analysis.benchmark import align_benchmark_prices
from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.analysis.engine import build_dashboard
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.ingest.daily_history import (
    parse_cash_flow_candidate_files,
    parse_cash_flow_candidates,
    parse_daily_account_values,
    parse_fidelity_balance_history,
)
from portfolio_analyst.ingest.factors import parse_factor_profiles
from portfolio_analyst.ingest.fidelity import (
    parse_fidelity_position_files,
    parse_fidelity_positions,
)
from portfolio_analyst.ingest.fidelity_activity import (
    apply_cash_flow_resolutions,
    cash_flow_candidate_fingerprint,
    cash_flow_candidate_id,
    parse_cash_flow_evidence_files,
)
from portfolio_analyst.ingest.history import parse_monthly_history

__all__ = [
    "build_dashboard",
    "align_benchmark_prices",
    "calculate_daily_return_series",
    "calculate_strategy_tear_sheet",
    "apply_cash_flow_resolutions",
    "cash_flow_candidate_fingerprint",
    "cash_flow_candidate_id",
    "parse_cash_flow_candidate_files",
    "parse_cash_flow_candidates",
    "parse_daily_account_values",
    "parse_fidelity_balance_history",
    "parse_cash_flow_evidence_files",
    "parse_fidelity_position_files",
    "parse_fidelity_positions",
    "parse_factor_profiles",
    "parse_monthly_history",
]
