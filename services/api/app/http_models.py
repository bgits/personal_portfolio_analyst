from datetime import date, datetime
from typing import Literal

from portfolio_analyst.types import DashboardData
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CashFlowReviewCandidate(BaseModel):
    id: str
    date: date
    amount: str | None
    direction: Literal["deposit", "withdrawal", "unknown"]
    rule: str | None
    reused_resolution: Literal["deposit", "withdrawal", "non_external"] | None = None


class CashFlowReviewPreview(BaseModel):
    input_kind: Literal["fidelity_activity", "reviewed_candidates"]
    total_candidates: int
    accepted_external_flows: int
    resolved_non_external: int
    review_candidates: list[CashFlowReviewCandidate]


class PortfolioDateRange(BaseModel):
    start_date: date | None
    end_date: date | None


class PortfolioUpdatePreview(BaseModel):
    portfolio_id: str
    portfolio_name: str
    current_revision_number: int
    next_revision_number: int
    preview_fingerprint: str
    current_date_range: PortfolioDateRange
    proposed_date_range: PortfolioDateRange
    overlapping_valuation_dates: int
    added_valuation_dates: int
    holdings_added: list[str]
    holdings_removed: list[str]
    holdings_changed: list[str]
    reused_cash_flow_decisions: int
    new_cash_flow_decisions: int
    factor_analysis_invalidated: bool
    passive_replica_invalidated: bool


class PortfolioUpdateResult(BaseModel):
    dashboard: DashboardData
    changes: PortfolioUpdatePreview


class PortfolioRevisionSummary(BaseModel):
    revision_number: int
    snapshot_date: date
    accepted_at: datetime
    current: bool


class ProviderReadiness(BaseModel):
    market_data_configured: bool
    factor_source_configured: bool
    detail: str
    unavailable_capabilities: list[str]


class FrontierCandidateRequest(BaseModel):
    """Replace the candidate assets considered by the Rebalance Lab frontier."""

    model_config = ConfigDict(extra="forbid")

    symbols: list[str] = Field(max_length=12)

    @field_validator("symbols")
    @classmethod
    def normalize_symbols(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []
        for raw in value:
            symbol = raw.strip().upper()
            if not symbol:
                raise ValueError("Candidate symbols must not be blank")
            if symbol not in normalized:
                normalized.append(symbol)
        return normalized


class HistoryWindowRequest(BaseModel):
    """Select the date span a hypothetical demo is simulated over."""

    model_config = ConfigDict(extra="forbid")

    start_date: date
    end_date: date
