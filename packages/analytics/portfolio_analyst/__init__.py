"""Deterministic portfolio ingestion and analytics."""

from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.analysis.engine import build_dashboard
from portfolio_analyst.ingest.daily_history import (
    parse_cash_flow_candidate_files,
    parse_cash_flow_candidates,
    parse_daily_account_values,
    parse_fidelity_balance_history,
)
from portfolio_analyst.ingest.fidelity import (
    parse_fidelity_position_files,
    parse_fidelity_positions,
)
from portfolio_analyst.ingest.history import parse_monthly_history

__all__ = [
    "build_dashboard",
    "calculate_daily_return_series",
    "parse_cash_flow_candidate_files",
    "parse_cash_flow_candidates",
    "parse_daily_account_values",
    "parse_fidelity_balance_history",
    "parse_fidelity_position_files",
    "parse_fidelity_positions",
    "parse_monthly_history",
]
