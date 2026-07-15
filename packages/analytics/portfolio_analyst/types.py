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
TearSheetMetricFormat = Literal["percent", "ratio", "count", "days"]
TearSheetMetricStatus = Literal[
    "available",
    "insufficient_history",
    "missing_benchmark",
    "missing_risk_free",
    "missing_target",
    "not_derivable",
]
RiskConfidence = Literal["low", "medium", "high"]
RiskEvidenceStatus = Literal[
    "unavailable",
    "assumption_based_proxy",
    "historical_adjusted_returns",
]
RiskStressScenarioKind = Literal["instantaneous_shock"]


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
    modeled_capital_share: float | None = None
    risk_share_delta: float | None = None
    weighted_average_correlation: float | None = None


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


class RiskEvidence(BaseModel):
    status: RiskEvidenceStatus
    confidence: RiskConfidence | None
    security_return_observations: int
    provider: str | None = None
    estimator: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    annualization_periods: int | None = None
    shrinkage: float | None = None
    observed_inputs: list[str] = Field(default_factory=list)
    assumed_inputs: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    exclusions: list["RiskAssetExclusion"] = Field(default_factory=list)


class RiskAssetExclusion(BaseModel):
    symbol: str
    reason: str


class RiskStressScenario(BaseModel):
    key: str
    label: str
    kind: RiskStressScenarioKind = "instantaneous_shock"
    shock: float
    affected_symbols: list[str]
    affected_weight: float
    portfolio_impact: float
    value_impact: float
    ending_value: float
    detail: str


class RiskMatrix(BaseModel):
    symbols: list[str]
    correlation: list[list[float]]
    covariance: list[list[float]]
    total_modeled_assets: int
    default_display_asset_count: int
    default_displayed_modeled_value_share: float


class RiskSummary(BaseModel):
    available: bool
    model: str
    modeled_volatility: float | None = None
    effective_risk_contributors: float | None = None
    largest_contributor_symbol: str | None = None
    largest_contributor_share: float | None = None
    largest_contributor_delta: float | None = None
    diversification_benefit: float | None = None
    coverage: float
    detail: str
    evidence: RiskEvidence
    matrix: RiskMatrix | None = None
    stress_scenarios: list[RiskStressScenario] = Field(default_factory=list)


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


class BenchmarkPricePoint(BaseModel):
    price_date: date
    adjusted_close: float


class SecurityPriceSeries(BaseModel):
    symbol: str
    provider_symbol: str
    provider: str
    points: list[BenchmarkPricePoint] = Field(default_factory=list)


class BenchmarkReturnPoint(BaseModel):
    valuation_date: date
    price_as_of: date
    daily_return: float | None = None
    cumulative_return: float


class BenchmarkSeries(BaseModel):
    available: bool
    symbol: str
    name: str
    provider: str
    methodology: str
    detail: str
    observations: int = 0
    return_observations: int = 0
    start_date: date | None = None
    end_date: date | None = None
    points: list[BenchmarkReturnPoint] = Field(default_factory=list)


class TearSheetMetric(BaseModel):
    key: str
    label: str
    group: str
    value: float | None = None
    format: TearSheetMetricFormat
    status: TearSheetMetricStatus
    detail: str


class TearSheetTrailingReturn(BaseModel):
    key: str
    label: str
    start_date: date | None = None
    end_date: date | None = None
    return_value: float | None = None
    observations: int = 0
    annualized: bool = False
    status: TearSheetMetricStatus
    detail: str


class TearSheetDailyPoint(BaseModel):
    valuation_date: date
    cumulative_return: float
    drawdown: float
    benchmark_cumulative_return: float | None = None
    benchmark_drawdown: float | None = None
    active_daily_return: float | None = None
    cumulative_active_return: float | None = None
    volatility_matched_cumulative_return: float | None = None
    rolling_beta_126: float | None = None
    rolling_beta_252: float | None = None
    rolling_return_252: float | None = None
    rolling_volatility_63: float | None = None
    rolling_volatility_126: float | None = None
    benchmark_rolling_volatility_126: float | None = None
    rolling_sharpe_126: float | None = None
    benchmark_rolling_sharpe_126: float | None = None


class TearSheetCalendarReturn(BaseModel):
    period_end: date
    year: int
    month: int | None = None
    return_value: float
    observations: int
    is_partial: bool


class TearSheetDrawdownPeriod(BaseModel):
    started: date
    trough: date
    recovered: date | None = None
    depth: float
    days_to_trough: int
    recovery_days: int | None = None
    total_days: int
    ongoing: bool


class TearSheetDistribution(BaseModel):
    horizon: str
    label: str
    observations: int
    status: Literal["available", "insufficient_history"]
    detail: str
    minimum: float | None = None
    q1: float | None = None
    median: float | None = None
    q3: float | None = None
    maximum: float | None = None


class TearSheetHistogramBin(BaseModel):
    lower_bound: float
    upper_bound: float
    count: int


class TearSheetComparisonHistogramBin(BaseModel):
    lower_bound: float
    upper_bound: float
    strategy_count: int
    benchmark_count: int


class TearSheetCalendarComparison(BaseModel):
    period_end: date
    year: int
    month: int | None = None
    strategy_return: float
    benchmark_return: float
    arithmetic_active_return: float
    geometric_active_return: float
    multiplier: float | None = None
    outcome: Literal["won", "lost", "tied"]
    observations: int
    is_partial: bool


class TearSheetExtreme(BaseModel):
    horizon: str
    direction: Literal["best", "worst"]
    period_end: date
    return_value: float
    is_partial: bool


class TearSheetGate(BaseModel):
    key: str
    label: str
    available: bool
    detail: str
    affected_metrics: list[str] = Field(default_factory=list)


class StrategyTearSheet(BaseModel):
    available: bool
    evidence_status: DailySeriesEvidence
    methodology: str
    detail: str
    start_date: date | None = None
    end_date: date | None = None
    observations: int = 0
    metrics: list[TearSheetMetric] = Field(default_factory=list)
    trailing_returns: list[TearSheetTrailingReturn] = Field(default_factory=list)
    daily_points: list[TearSheetDailyPoint] = Field(default_factory=list)
    monthly_returns: list[TearSheetCalendarReturn] = Field(default_factory=list)
    annual_returns: list[TearSheetCalendarReturn] = Field(default_factory=list)
    worst_drawdowns: list[TearSheetDrawdownPeriod] = Field(default_factory=list)
    distributions: list[TearSheetDistribution] = Field(default_factory=list)
    monthly_histogram: list[TearSheetHistogramBin] = Field(default_factory=list)
    extremes: list[TearSheetExtreme] = Field(default_factory=list)
    gates: list[TearSheetGate] = Field(default_factory=list)
    comparison_available: bool = False
    comparison_detail: str = "No aligned daily total-return benchmark is attached."
    benchmark_metrics: list[TearSheetMetric] = Field(default_factory=list)
    benchmark_trailing_returns: list[TearSheetTrailingReturn] = Field(default_factory=list)
    monthly_comparisons: list[TearSheetCalendarComparison] = Field(default_factory=list)
    annual_comparisons: list[TearSheetCalendarComparison] = Field(default_factory=list)
    comparison_monthly_histogram: list[TearSheetComparisonHistogramBin] = Field(
        default_factory=list
    )


class DashboardData(BaseModel):
    portfolio: PortfolioRecord
    concentration: ConcentrationSummary
    risk: RiskSummary
    holdings: list[HoldingMetric]
    allocation: list[AllocationSlice]
    optimizations: list[OptimizationResult]
    performance: PerformanceSummary
    daily_returns: DailyReturnSeries
    benchmark: BenchmarkSeries
    tear_sheet: StrategyTearSheet
    capabilities: list[Capability]
    validation_issues: list[ValidationIssue]
    generated_at: datetime
