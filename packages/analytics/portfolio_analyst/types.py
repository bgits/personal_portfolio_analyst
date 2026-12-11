from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, field_validator, model_validator

from portfolio_analyst.contracts.factors import (  # noqa: F401
    FACTOR_KEYS,
    FactorAnalysis,
    FactorBand,
    FactorBandStatus,
    FactorCompilation,
    FactorCompilationIssue,
    FactorCompilationIssueScope,
    FactorCompilationProgress,
    FactorCompilationStage,
    FactorCompilationStatus,
    FactorCompletionCandidate,
    FactorConstraintCheck,
    FactorCoverage,
    FactorDriver,
    FactorEstimate,
    FactorEvidenceCoverage,
    FactorEvidenceTier,
    FactorExclusion,
    FactorExposure,
    FactorExposureVector,
    FactorGate,
    FactorGroupExposure,
    FactorKey,
    FactorModelEvidence,
    FactorModelOrigin,
    FactorPolicy,
    FactorProfileKind,
    FactorScenarioExposure,
    FactorScoreScope,
    FactorSourceReference,
    FactorTransitionResult,
    FactorWeightTarget,
    InstrumentKind,
    SecurityFactorProfile,
)

Severity = Literal["critical", "high", "medium", "low"]
CashFlowDirection = Literal["deposit", "withdrawal", "unknown"]
CashFlowStatus = Literal[
    "explicit_external_flow",
    "resolved_external_flow",
    "resolved_non_external",
    "needs_review",
]
DailyPointEvidence = Literal[
    "initial_value",
    "daily_valuation",
    "modified_dietz_estimate",
    "hypothetical_historical",
]
DailySeriesEvidence = Literal[
    "unavailable",
    "cash_flow_reviewed",
    "modified_dietz_estimate",
    "hypothetical_historical",
]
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
BenchmarkStressGate = Literal[
    "ready",
    "partial_coverage",
    "insufficient_coverage",
    "missing_benchmark",
    "no_non_cash",
    "invalid_portfolio",
]

ReplicaFactorKey = Literal[
    "market",
    "size",
    "value",
    "profitability",
    "investment",
    "momentum",
]
PassiveLeverageSource = Literal["benchmark", "replica"]
PassiveReplicaGate = Literal[
    "not_generated",
    "ready",
    "missing_daily_returns",
    "insufficient_history",
    "source_unavailable",
    "solver_failed",
]
PassiveReplicaCompilationStatus = Literal[
    "queued",
    "running",
    "paused",
    "ready",
    "blocked",
    "failed",
]
PassiveReplicaCompilationStage = Literal[
    "queued",
    "market_data",
    "factor_alignment",
    "replica_fit",
    "holdout_validation",
    "persistence",
    "complete",
]
SecurityHistoryJobStatus = Literal[
    "queued",
    "running",
    "paused",
    "ready",
    "blocked",
    "failed",
]
AnalysisPreparationStatus = Literal[
    "not_started",
    "queued",
    "running",
    "paused",
    "ready",
    "partial",
    "action_required",
    "failed",
]
AnalysisPreparationTaskKey = Literal[
    "benchmark",
    "passive_replica",
    "style_factors",
    "security_history",
]
AnalysisPreparationTaskStatus = Literal[
    "queued",
    "running",
    "paused",
    "ready",
    "not_eligible",
    "action_required",
    "failed",
]


class Holding(BaseModel):
    symbol: str
    name: str
    quantity: FiniteFloat
    price: FiniteFloat | None = None
    market_value: FiniteFloat
    cost_basis: FiniteFloat | None = None
    security_type: str = "Stock"
    source_security_type: str | None = None
    price_as_of: date | None = None
    supported: bool = True
    exclusion_reason: str | None = None


class HistoryPeriod(BaseModel):
    period_end: date
    beginning_value: FiniteFloat
    ending_value: FiniteFloat
    contributions: FiniteFloat = 0.0
    withdrawals: FiniteFloat = 0.0
    fees: FiniteFloat = 0.0
    benchmark_return: FiniteFloat | None = None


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
    revision_number: int = Field(default=1, ge=1)
    updated_at: datetime | None = None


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
    history_exceptions: list["RiskHistoryException"] = Field(default_factory=list)


class RiskAssetExclusion(BaseModel):
    symbol: str
    reason: str


class RiskHistoryException(BaseModel):
    symbol: str
    reason: str
    portfolio_weight: float
    price_observations: int
    standard_price_observations: int
    shared_price_observations: int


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


class BenchmarkStressRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    shock: float = Field(ge=-0.60, le=-0.01)


class BenchmarkStressHolding(BaseModel):
    symbol: str
    name: str
    market_value: FiniteFloat = Field(gt=0)
    portfolio_weight: float = Field(gt=0, le=1)
    beta: FiniteFloat = Field(ge=-5, le=5)
    estimated_return: FiniteFloat = Field(ge=-1)
    value_impact: FiniteFloat
    portfolio_impact: FiniteFloat
    observations: int = Field(ge=126, le=252)
    observation_start_date: date
    observation_end_date: date
    loss_floor_applied: bool = False


class BenchmarkStressExclusion(BaseModel):
    symbol: str
    name: str
    portfolio_weight: float = Field(gt=0, le=1)
    reason: str


class BenchmarkStressAnalysis(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    available: bool
    gate: BenchmarkStressGate
    benchmark_symbol: str
    benchmark_name: str
    benchmark_provider: str
    shock: float = Field(ge=-0.60, le=-0.01)
    methodology: str
    detail: str
    beta_coverage: float = Field(ge=0, le=1)
    modeled_weight: float = Field(ge=0, le=1)
    unchanged_weight: float = Field(ge=0, le=1)
    cash_weight: float = Field(ge=0, le=1)
    portfolio_beta: FiniteFloat | None = None
    portfolio_impact: FiniteFloat | None = None
    relative_impact: FiniteFloat | None = None
    value_impact: FiniteFloat | None = None
    ending_value: FiniteFloat | None = Field(default=None, ge=0)
    minimum_observations: int = Field(default=0, ge=0, le=252)
    drivers: list[BenchmarkStressHolding] = Field(default_factory=list)
    exclusions: list[BenchmarkStressExclusion] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_available_result(self) -> "BenchmarkStressAnalysis":
        required = (
            self.portfolio_beta,
            self.portfolio_impact,
            self.relative_impact,
            self.value_impact,
            self.ending_value,
        )
        if self.available:
            if self.gate not in {"ready", "partial_coverage"}:
                raise ValueError("Available benchmark stress requires a ready coverage gate")
            if any(value is None for value in required) or not self.drivers:
                raise ValueError("Available benchmark stress requires complete modeled results")
            return self
        if self.gate in {"ready", "partial_coverage"}:
            raise ValueError("Unavailable benchmark stress cannot use a ready coverage gate")
        if any(value is not None for value in required):
            raise ValueError("Unavailable benchmark stress cannot include portfolio results")
        return self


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
    benchmark_stress: BenchmarkStressAnalysis | None = None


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


class EfficientFrontierPoint(BaseModel):
    id: str
    kind: Literal["frontier", "feasible"]
    volatility: float
    annual_return: float
    sharpe_ratio: float | None
    turnover: float
    weights: list[float]


class EfficientFrontierPortfolio(BaseModel):
    method: Literal["current", "minimum_variance", "maximum_sharpe", "risk_parity"]
    label: str
    modeled_volatility: float
    annual_return: float
    sharpe_ratio: float | None
    turnover: float
    solver_success: bool
    solver_message: str
    target_weights: list[WeightTarget]


class EfficientFrontierAnalysis(BaseModel):
    available: bool
    gate: Literal[
        "ready",
        "missing_historical_returns",
        "insufficient_return_dispersion",
        "solver_failed",
        "risk_unavailable",
    ]
    detail: str
    return_methodology: str
    risk_free_rate: float
    weight_cap: float | None = None
    start_date: date | None = None
    end_date: date | None = None
    observations: int = 0
    model: str | None = None
    symbols: list[str] = Field(default_factory=list)
    current_weights: list[float] = Field(default_factory=list)
    modeled_value: float = 0
    points: list[EfficientFrontierPoint] = Field(default_factory=list)
    feasible_portfolios: list[EfficientFrontierPoint] = Field(default_factory=list)
    portfolios: list[EfficientFrontierPortfolio] = Field(default_factory=list)
    candidate_symbols: list[str] = Field(default_factory=list)
    candidate_exclusions: list[RiskAssetExclusion] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_selectable_weights(self) -> "EfficientFrontierAnalysis":
        if not self.available:
            return self
        if len(self.symbols) < 2 or len(self.current_weights) != len(self.symbols):
            raise ValueError("Available frontier analysis requires an aligned symbol axis")
        if self.modeled_value <= 0:
            raise ValueError("Available frontier analysis requires positive modeled value")
        for point in [*self.points, *self.feasible_portfolios]:
            if len(point.weights) != len(self.symbols):
                raise ValueError("Selectable frontier weights must align with the symbol axis")
        if any(symbol not in self.symbols for symbol in self.candidate_symbols):
            raise ValueError("Candidate symbols must be part of the frontier symbol axis")
        return self


class BlackLittermanView(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    expected_return: float = Field(ge=-1, le=3)
    confidence: float = Field(default=0.60, ge=0.01, le=0.99)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("View symbol is required")
        return normalized


class BlackLittermanRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    views: list[BlackLittermanView] = Field(min_length=1, max_length=100)

    @field_validator("views")
    @classmethod
    def validate_unique_symbols(
        cls,
        value: list[BlackLittermanView],
    ) -> list[BlackLittermanView]:
        symbols = [view.symbol for view in value]
        if len(symbols) != len(set(symbols)):
            raise ValueError("Black-Litterman view symbols must be unique")
        return value


class BlackLittermanAllocationRow(BaseModel):
    symbol: str
    current_weight: float
    prior_return: float
    view_return: float | None = None
    confidence: float | None = None
    posterior_return: float
    target_weight: float
    change_weight: float
    change_value: float


class BlackLittermanAnalysis(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    available: bool
    gate: Literal[
        "ready",
        "missing_historical_returns",
        "insufficient_view_signal",
        "solver_failed",
    ]
    detail: str
    methodology: str
    risk_free_rate: float
    tau: float
    weight_cap: float | None = None
    start_date: date | None = None
    end_date: date | None = None
    observations: int = 0
    model: str | None = None
    modeled_value: float = 0
    view_count: int = 0
    posterior_expected_return: float | None = None
    modeled_volatility: float | None = None
    sharpe_ratio: float | None = None
    turnover: float = 0
    solver_success: bool = False
    solver_message: str
    frontier: EfficientFrontierAnalysis | None = None
    allocations: list[BlackLittermanAllocationRow] = Field(default_factory=list)
    exclusions: list[RiskAssetExclusion] = Field(default_factory=list)
    history_exceptions: list[RiskHistoryException] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_available_result(self) -> "BlackLittermanAnalysis":
        if not self.available:
            if self.allocations or self.frontier is not None:
                raise ValueError(
                    "Unavailable Black-Litterman analysis cannot include allocations or a frontier"
                )
            return self
        if (
            not self.solver_success
            or not self.allocations
            or self.modeled_value <= 0
            or self.frontier is None
            or not self.frontier.available
        ):
            raise ValueError("Available Black-Litterman analysis requires a solved allocation")
        return self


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
    adjusted_close: FiniteFloat = Field(gt=0)


class SecurityPriceSeries(BaseModel):
    symbol: str
    provider_symbol: str
    provider: str
    points: list[BenchmarkPricePoint] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_price_dates(self) -> "SecurityPriceSeries":
        price_dates = [point.price_date for point in self.points]
        if len(price_dates) != len(set(price_dates)):
            raise ValueError("Security price dates must be unique")
        return self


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


class PassiveReplicaCatalogItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(pattern=r"^[A-Z][A-Z0-9.-]{0,14}$")
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    sponsor: str = Field(min_length=1, max_length=80)
    tracked_exposure: str = Field(min_length=1, max_length=160)
    official_url: str = Field(pattern=r"^https://", max_length=500)


class PassiveReplicaWeight(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    symbol: str
    name: str
    category: str
    weight: float = Field(gt=0, le=1)
    official_url: str


class PassiveReplicaFactorLoading(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    key: ReplicaFactorKey
    label: str
    portfolio_loading: float
    replica_loading: float
    difference: float


class PassiveReplicaPoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    observation_date: date
    portfolio_cumulative_return: float
    replica_cumulative_return: float
    benchmark_cumulative_return: float | None = None
    portfolio_volatility_matched_to_replica_cumulative_return: float | None = None


class PassiveReplicaDiagnostics(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    training_tracking_error: float = Field(ge=0)
    holdout_tracking_error: float = Field(ge=0)
    holdout_correlation: float = Field(ge=-1, le=1)
    holdout_r_squared: float
    holdout_portfolio_return: float
    holdout_replica_return: float
    holdout_residual_return: float
    factor_loading_rmse: float = Field(ge=0)


class PassiveReplicaComparisonMetric(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    key: Literal[
        "cumulative_return",
        "annualized_volatility",
        "maximum_drawdown",
        "correlation_to_portfolio",
    ]
    label: str
    format: Literal["percent", "ratio"]
    benchmark_value: float | None = None
    replica_value: float | None = None
    portfolio_value: float | None = None
    detail: str


class PassiveReplicaAnalysis(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    available: bool
    gate: PassiveReplicaGate
    methodology: str
    detail: str
    model_id: str = "historical_factor_replica_v1"
    formula_version: str = "ff6_holdout_subset_v1"
    catalog_version: str = "us_equity_index_proxies_v1"
    compilation_id: str | None = None
    generated_at: datetime | None = None
    as_of_date: date | None = None
    evidence_status: DailySeriesEvidence = "unavailable"
    source_label: str = "ETF proxies with public factor returns"
    factor_source_version: str | None = None
    training_start_date: date | None = None
    training_end_date: date | None = None
    training_observations: int = Field(default=0, ge=0)
    holdout_start_date: date | None = None
    holdout_end_date: date | None = None
    holdout_observations: int = Field(default=0, ge=0)
    full_start_date: date | None = None
    full_end_date: date | None = None
    full_observations: int = Field(default=0, ge=0)
    return_convention: Literal["constant_weight_daily_rebalanced"] = (
        "constant_weight_daily_rebalanced"
    )
    weights: list[PassiveReplicaWeight] = Field(default_factory=list)
    factor_loadings: list[PassiveReplicaFactorLoading] = Field(default_factory=list)
    diagnostics: PassiveReplicaDiagnostics | None = None
    comparison_metrics: list[PassiveReplicaComparisonMetric] = Field(default_factory=list)
    points: list[PassiveReplicaPoint] = Field(default_factory=list)
    full_period_metrics: list[TearSheetMetric] = Field(default_factory=list)
    full_period_portfolio_metrics: list[TearSheetMetric] = Field(default_factory=list)
    full_period_benchmark_metrics: list[TearSheetMetric] = Field(default_factory=list)
    full_points: list[PassiveReplicaPoint] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_ready_replica(self) -> "PassiveReplicaAnalysis":
        if not self.available:
            if self.gate == "ready":
                raise ValueError("Unavailable passive replicas cannot use the ready gate")
            return self
        if self.gate != "ready":
            raise ValueError("Available passive replicas require the ready gate")
        self._validate_ready_lineage()
        self._validate_ready_evidence()
        self._validate_full_path()
        self._validate_formula_path()
        return self

    def _validate_ready_lineage(self) -> None:
        if self.compilation_id is None or self.generated_at is None or self.as_of_date is None:
            raise ValueError("Ready passive replicas require compilation and generation lineage")

    def _validate_ready_evidence(self) -> None:
        if self.training_observations < 1 or self.holdout_observations < 1:
            raise ValueError("Ready passive replicas require training and holdout observations")
        if not self.weights or len(self.weights) > 5:
            raise ValueError("Ready passive replicas require one to five proxy weights")
        if abs(sum(item.weight for item in self.weights) - 1.0) > 1e-8:
            raise ValueError("Passive replica weights must sum to one")
        if not self.factor_loadings or self.diagnostics is None or not self.points:
            raise ValueError("Ready passive replicas require loadings, diagnostics, and points")

    def _validate_full_path(self) -> None:
        if not self.full_points:
            return
        if self.full_start_date is None or self.full_end_date is None:
            raise ValueError("Full replica paths require explicit start and end dates")
        if len(self.full_points) != self.full_observations + 1:
            raise ValueError("Full replica path length must match its return observations")
        if not all(
            (
                self.full_period_metrics,
                self.full_period_portfolio_metrics,
                self.full_period_benchmark_metrics,
            )
        ):
            raise ValueError("Full replica paths require same-interval metric catalogs")

    def _validate_formula_path(self) -> None:
        if (
            self.formula_version in {"ff6_frozen_path_v2", "ff6_frozen_path_v3"}
            and not self.full_points
        ):
            raise ValueError(
                "Full-path passive replica formulas require a complete comparison path"
            )
        if self.formula_version == "ff6_frozen_path_v3" and not all(
            point.portfolio_volatility_matched_to_replica_cumulative_return is not None
            for point in self.full_points
        ):
            raise ValueError(
                "The V3 passive replica formula requires "
                "replica-volatility-matched portfolio points"
            )


class PassiveLeverageRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    source: PassiveLeverageSource
    exposure: float = Field(ge=0.25, le=3.0)
    annual_margin_rate: float = Field(ge=0, le=0.30)


class PassiveLeveragePoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    observation_date: date
    portfolio_cumulative_return: float = Field(gt=-1)
    source_cumulative_return: float = Field(gt=-1)
    scenario_cumulative_return: float = Field(gt=-1)


class PassiveLeverageAnalysis(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    source: PassiveLeverageSource
    source_symbol: str = Field(min_length=1, max_length=24)
    source_name: str = Field(min_length=1, max_length=120)
    source_scope: Literal["observed_proxy", "mixed_backcast_holdout"]
    exposure: float = Field(ge=0.25, le=3.0)
    annual_margin_rate: float = Field(ge=0, le=0.30)
    borrowed_share: float = Field(ge=0, le=2.0)
    portfolio_volatility: float = Field(gt=0)
    source_volatility: float = Field(gt=0)
    scenario_volatility: float = Field(gt=0)
    volatility_match_exposure: float = Field(ge=0.25, le=3.0)
    volatility_match_limited: bool
    portfolio_cumulative_return: float = Field(gt=-1)
    source_cumulative_return: float = Field(gt=-1)
    scenario_cumulative_return: float = Field(gt=-1)
    financing_drag: float = Field(ge=0)
    portfolio_minus_scenario_return: float
    maximum_drawdown: float = Field(ge=-1, le=0)
    annualized_tracking_error: float = Field(ge=0)
    start_date: date
    end_date: date
    observations: int = Field(ge=20)
    phase_boundary_date: date | None = None
    formula_version: Literal["constant_exposure_margin_v1"] = "constant_exposure_margin_v1"
    methodology: str
    detail: str
    limitations: list[str]
    points: list[PassiveLeveragePoint]

    @model_validator(mode="after")
    def validate_path(self) -> "PassiveLeverageAnalysis":
        if len(self.points) != self.observations + 1:
            raise ValueError("Passive leverage path must match its return observations")
        expected_borrowing = max(self.exposure - 1.0, 0.0)
        if abs(self.borrowed_share - expected_borrowing) > 1e-10:
            raise ValueError("Borrowed share must equal exposure above 100%")
        if self.source == "replica" and self.phase_boundary_date is None:
            raise ValueError("Replica leverage paths require the frozen-weight boundary")
        if self.source == "benchmark" and self.phase_boundary_date is not None:
            raise ValueError("Benchmark leverage paths cannot use a replica phase boundary")
        return self


class PassiveReplicaCompilationIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=500)
    stage: PassiveReplicaCompilationStage
    retryable: bool = False


class PassiveReplicaCompilationProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_symbols: int = Field(default=0, ge=0, le=50)
    completed_symbols: int = Field(default=0, ge=0, le=50)
    cached_symbols: int = Field(default=0, ge=0, le=50)
    fetched_symbols: int = Field(default=0, ge=0, le=50)
    active_symbol: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9.-]{0,14}$")
    completed_symbol_ids: list[str] = Field(default_factory=list, max_length=50)

    @model_validator(mode="after")
    def validate_progress(self) -> "PassiveReplicaCompilationProgress":
        if len(self.completed_symbol_ids) != len(set(self.completed_symbol_ids)):
            raise ValueError("Passive-replica progress cannot contain duplicate symbols")
        if self.completed_symbols != len(self.completed_symbol_ids):
            raise ValueError("Passive-replica completed count must match its symbol checkpoint")
        if self.cached_symbols + self.fetched_symbols != self.completed_symbols:
            raise ValueError("Passive-replica cache and fetch counts must equal completed symbols")
        if self.completed_symbols > self.total_symbols:
            raise ValueError("Passive-replica progress cannot exceed the proxy catalog")
        return self


class PassiveReplicaCompilation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    portfolio_id: str
    status: PassiveReplicaCompilationStatus
    stage: PassiveReplicaCompilationStage
    provider: str = "tiingo_french_public"
    catalog_version: str = "us_equity_index_proxies_v1"
    input_fingerprint: str
    requested_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    issue: PassiveReplicaCompilationIssue | None = None
    progress: PassiveReplicaCompilationProgress = Field(
        default_factory=PassiveReplicaCompilationProgress
    )
    next_retry_at: datetime | None = None
    prior_result_preserved: bool = False
    current_result: bool = False


class SecurityHistoryJobProgress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_symbols: int = Field(default=0, ge=0, le=500)
    completed_symbols: int = Field(default=0, ge=0, le=500)
    cached_symbols: int = Field(default=0, ge=0, le=500)
    fetched_symbols: int = Field(default=0, ge=0, le=500)
    failed_symbols: int = Field(default=0, ge=0, le=500)
    active_symbol: str | None = Field(default=None, pattern=r"^[A-Z0-9][A-Z0-9.^_-]{0,23}$")
    processed_symbol_ids: list[str] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def validate_progress(self) -> "SecurityHistoryJobProgress":
        if len(self.processed_symbol_ids) != len(set(self.processed_symbol_ids)):
            raise ValueError("Security-history progress cannot contain duplicate symbols")
        if self.completed_symbols != self.cached_symbols + self.fetched_symbols:
            raise ValueError("Security-history completed count must equal cache and fetch counts")
        if self.completed_symbols + self.failed_symbols != len(self.processed_symbol_ids):
            raise ValueError("Security-history processed count must match its symbol checkpoint")
        if len(self.processed_symbol_ids) > self.total_symbols:
            raise ValueError("Security-history progress cannot exceed the eligible universe")
        return self


class SecurityHistoryJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    portfolio_id: str
    status: SecurityHistoryJobStatus
    provider: str
    input_fingerprint: str
    requested_start: date
    requested_end: date
    requested_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    progress: SecurityHistoryJobProgress = Field(default_factory=SecurityHistoryJobProgress)
    issue_code: str | None = None
    issue_detail: str | None = None
    next_retry_at: datetime | None = None


class AnalysisPreparationTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: AnalysisPreparationTaskKey
    label: str
    status: AnalysisPreparationTaskStatus
    detail: str
    completed_units: int = Field(default=0, ge=0)
    total_units: int = Field(default=0, ge=0)
    cached_units: int = Field(default=0, ge=0)
    fetched_units: int = Field(default=0, ge=0)
    next_retry_at: datetime | None = None
    estimated_ready_at: datetime | None = None

    @model_validator(mode="after")
    def validate_progress(self) -> "AnalysisPreparationTask":
        if self.completed_units > self.total_units:
            raise ValueError("Preparation task progress cannot exceed total work")
        if self.cached_units + self.fetched_units > self.completed_units:
            raise ValueError("Preparation task provenance cannot exceed completed work")
        return self


class AnalysisPreparation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: AnalysisPreparationStatus
    detail: str
    market_data_configured: bool
    factor_source_configured: bool
    requested_at: datetime | None = None
    estimated_ready_at: datetime | None = None
    estimate_detail: str
    tasks: list[AnalysisPreparationTask] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_tasks(self) -> "AnalysisPreparation":
        keys = [task.key for task in self.tasks]
        if len(keys) != len(set(keys)):
            raise ValueError("Preparation tasks must have unique keys")
        return self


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


class WhatIfMixWeight(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    weight: float = Field(ge=0, le=1)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()


class WhatIfMixRequest(BaseModel):
    """An ephemeral set of starting weights to re-simulate a hypothetical demo with."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    weights: list[WhatIfMixWeight] = Field(min_length=1, max_length=40)
    exposure: float = Field(default=1.0, ge=0.25, le=3.0)
    annual_margin_rate: float = Field(default=0.06, ge=0, le=0.30)

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, value: list[WhatIfMixWeight]) -> list[WhatIfMixWeight]:
        symbols = [item.symbol for item in value]
        if len(set(symbols)) != len(symbols):
            raise ValueError("Each symbol may appear once")
        total = sum(item.weight for item in value)
        if abs(total - 1.0) > 1e-4:
            raise ValueError(f"Weights must sum to 100%, not {total * 100:.2f}%")
        positive = [item for item in value if item.weight > 0]
        if not positive:
            raise ValueError("At least one weight must be above zero")
        return positive


class WhatIfMixResult(BaseModel):
    """A re-simulated hypothetical path for user-chosen weights; never persisted."""

    available: bool
    detail: str
    start_date: date | None = None
    end_date: date | None = None
    observations: int = 0
    initial_value: float = 0
    weights: list[WhatIfMixWeight] = Field(default_factory=list)
    exposure: float = 1.0
    annual_margin_rate: float = 0.0
    borrowed_share: float = 0.0
    effective_weights: list[WhatIfMixWeight] = Field(default_factory=list)
    unfinanced_cumulative_return: float | None = None
    financing_drag: float | None = None
    benchmark_outcome: "WhatIfMixOutcome | None" = None
    tear_sheet: StrategyTearSheet


class WhatIfMixOptimizeRequest(BaseModel):
    """Search assumptions for the lowest-ulcer-index mix over the active window."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    objective: Literal["minimum_ulcer", "return_per_ulcer"] = "minimum_ulcer"
    weight_cap: float = Field(default=0.6, ge=0.05, le=1.0)


class WhatIfMixOutcome(BaseModel):
    """Drawdown-focused outcome figures for one mix over the window."""

    ulcer_index: float | None = None
    return_per_ulcer: float | None = None
    cagr: float | None = None
    max_drawdown: float | None = None
    annualized_volatility: float | None = None


class WhatIfMixStability(BaseModel):
    """The same search re-run on the most recent half of the window; nothing is fetched."""

    start_date: date
    end_date: date
    weights: list[WhatIfMixWeight] = Field(default_factory=list)
    ulcer_index: float | None = None
    largest_weight_shift: float | None = None


class WhatIfMixFrontierPoint(BaseModel):
    """Where the found mix sits on the Rebalance frontier's own return and risk model."""

    symbols: list[str] = Field(default_factory=list)
    weights: list[float] = Field(default_factory=list)
    modeled_volatility: float
    annual_return: float
    sharpe_ratio: float | None = None
    turnover: float
    frontier_annual_return_at_volatility: float | None = None
    frontier_ulcer_index_at_volatility: float | None = None


class WhatIfMixOptimizeResult(BaseModel):
    available: bool
    detail: str
    objective: Literal["minimum_ulcer", "return_per_ulcer"]
    weight_cap: float
    searched_symbols: list[str] = Field(default_factory=list)
    left_out: list[RiskAssetExclusion] = Field(default_factory=list)
    starts: int = 0
    evaluations: int = 0
    converged: bool = False
    weights: list[WhatIfMixWeight] = Field(default_factory=list)
    found: WhatIfMixOutcome | None = None
    stored: WhatIfMixOutcome | None = None
    stability: WhatIfMixStability | None = None
    frontier: WhatIfMixFrontierPoint | None = None
    mix: WhatIfMixResult | None = None


class HistoryWindow(BaseModel):
    """The date span a hypothetical demo is simulated over and whether it can change."""

    adjustable: bool
    is_default: bool
    start_date: date | None
    end_date: date | None
    default_start_date: date
    default_end_date: date
    requested_start_date: date | None = None
    requested_end_date: date | None = None
    observations: int = 0
    detail: str


class DashboardData(BaseModel):
    portfolio: PortfolioRecord
    history_window: HistoryWindow | None = None
    concentration: ConcentrationSummary
    risk: RiskSummary
    holdings: list[HoldingMetric]
    allocation: list[AllocationSlice]
    optimizations: list[OptimizationResult]
    efficient_frontier: EfficientFrontierAnalysis
    factor_analysis: FactorAnalysis
    factor_compilation: FactorCompilation | None = None
    performance: PerformanceSummary
    daily_returns: DailyReturnSeries
    benchmark: BenchmarkSeries
    passive_replica: PassiveReplicaAnalysis
    passive_replica_compilation: PassiveReplicaCompilation | None = None
    passive_replica_catalog: list[PassiveReplicaCatalogItem] = Field(default_factory=list)
    analysis_preparation: AnalysisPreparation | None = None
    tear_sheet: StrategyTearSheet
    capabilities: list[Capability]
    validation_issues: list[ValidationIssue]
    generated_at: datetime
