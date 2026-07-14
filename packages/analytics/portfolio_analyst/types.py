from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "high", "medium", "low"]
CashFlowDirection = Literal["deposit", "withdrawal", "unknown"]
CashFlowStatus = Literal[
    "explicit_external_flow",
    "resolved_external_flow",
    "resolved_non_external",
    "needs_review",
]
DailyPointEvidence = Literal["initial_value", "daily_valuation", "modified_dietz_estimate"]
DailySeriesEvidence = Literal["unavailable", "cash_flow_reviewed", "modified_dietz_estimate"]


class Holding(BaseModel):
    symbol: str
    name: str
    quantity: float
    price: float | None = None
    market_value: float
    cost_basis: float | None = None
    security_type: str = "Stock"
    price_as_of: date | None = None
    supported: bool = True
    exclusion_reason: str | None = None


class HistoryPeriod(BaseModel):
    period_end: date
    beginning_value: float
    ending_value: float
    contributions: float = 0.0
    withdrawals: float = 0.0
    fees: float = 0.0
    benchmark_return: float | None = None


class DailyAccountValue(BaseModel):
    valuation_date: date
    account_value: Decimal


class CashFlowCandidate(BaseModel):
    flow_date: date
    flow_amount: Decimal | None
    direction: CashFlowDirection
    status: CashFlowStatus
    timing_weight: Decimal | None = None
    rule: str | None = None
    source_row: int | None = None


class ValidationIssue(BaseModel):
    code: str
    severity: Severity
    message: str
    field: str | None = None
    row: int | None = None


class PortfolioRecord(BaseModel):
    id: str
    name: str
    source_label: str
    snapshot_date: date
    created_at: datetime
    is_demo: bool = False


class Capability(BaseModel):
    key: str
    label: str
    available: bool
    status: str
    detail: str


class HoldingMetric(Holding):
    weight: float
    volatility: float | None = None
    risk_contribution: float | None = None


class AllocationSlice(BaseModel):
    label: str
    value: float
    weight: float


class ConcentrationSummary(BaseModel):
    total_value: float
    holding_count: int
    largest_symbol: str
    largest_weight: float
    top_five_weight: float
    effective_holdings: float


class RiskSummary(BaseModel):
    available: bool
    model: str
    modeled_volatility: float | None = None
    effective_risk_contributors: float | None = None
    coverage: float
    detail: str


class WeightTarget(BaseModel):
    symbol: str
    current_weight: float
    target_weight: float
    change_weight: float
    change_value: float


class OptimizationResult(BaseModel):
    method: str
    label: str
    modeled_volatility: float
    turnover: float
    solver_success: bool
    solver_message: str
    target_weights: list[WeightTarget]


class PerformancePoint(BaseModel):
    period_end: date
    period_return: float
    cumulative_return: float
    benchmark_cumulative_return: float | None = None


class PerformanceSummary(BaseModel):
    available: bool
    methodology: str
    detail: str
    periods: int = 0
    cumulative_return: float | None = None
    annualized_return: float | None = None
    annualized_volatility: float | None = None
    max_drawdown: float | None = None
    benchmark_return: float | None = None
    points: list[PerformancePoint] = Field(default_factory=list)


class DailyReturnPoint(BaseModel):
    valuation_date: date
    account_value: Decimal
    external_flow: Decimal
    daily_return: float | None = None
    cumulative_return: float
    evidence_status: DailyPointEvidence


class DailyReturnSeries(BaseModel):
    available: bool
    evidence_status: DailySeriesEvidence
    methodology: str
    detail: str
    observations: int = 0
    return_observations: int = 0
    external_flow_dates: int = 0
    start_date: date | None = None
    end_date: date | None = None
    annualized_volatility: float | None = None
    max_drawdown: float | None = None
    points: list[DailyReturnPoint] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)


class DashboardData(BaseModel):
    portfolio: PortfolioRecord
    concentration: ConcentrationSummary
    risk: RiskSummary
    holdings: list[HoldingMetric]
    allocation: list[AllocationSlice]
    optimizations: list[OptimizationResult]
    performance: PerformanceSummary
    daily_returns: DailyReturnSeries
    capabilities: list[Capability]
    validation_issues: list[ValidationIssue]
    generated_at: datetime
