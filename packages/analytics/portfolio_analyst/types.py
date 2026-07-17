from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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
FactorKey = Literal[
    "beta",
    "size",
    "momentum",
    "residual_volatility",
    "liquidity",
    "value",
    "growth",
    "quality",
    "leverage",
    "dividend_yield",
]
FactorProfileKind = Literal["holding", "completion_sleeve"]
InstrumentKind = Literal[
    "equity",
    "fund",
    "cash",
    "fixed_income",
    "derivative",
    "unknown",
]
FactorBandStatus = Literal["inside_band", "above_band", "below_band"]
FactorGate = Literal[
    "ready",
    "partial_coverage",
    "missing_evidence",
    "incomplete_coverage",
    "stale_evidence",
    "long_only_scope",
    "invalid_portfolio",
]
FACTOR_KEYS: tuple[FactorKey, ...] = (
    "beta",
    "size",
    "momentum",
    "residual_volatility",
    "liquidity",
    "value",
    "growth",
    "quality",
    "leverage",
    "dividend_yield",
)
FactorModelOrigin = Literal["manual_upload", "compiled_provider", "synthetic_demo"]
FactorEvidenceTier = Literal[
    "direct_characteristic",
    "returns_based",
    "unavailable",
    "provided_model",
]
FactorScoreScope = Literal["full_portfolio", "covered_holdings_only", "unavailable"]
FactorCompilationIssueScope = Literal["analysis", "rebalance", "run"]
FactorCompilationStatus = Literal[
    "queued",
    "running",
    "paused",
    "ready",
    "blocked",
    "failed",
]
FactorCompilationStage = Literal[
    "queued",
    "provider_preflight",
    "provider_request",
    "validation",
    "persistence",
    "complete",
]
ReplicaFactorKey = Literal[
    "market",
    "size",
    "value",
    "profitability",
    "investment",
    "momentum",
]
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


class FactorExposureVector(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    beta: float = Field(ge=-5, le=5)
    size: float = Field(ge=-5, le=5)
    momentum: float = Field(ge=-5, le=5)
    residual_volatility: float = Field(ge=-5, le=5)
    liquidity: float = Field(ge=-5, le=5)
    value: float = Field(ge=-5, le=5)
    growth: float = Field(ge=-5, le=5)
    quality: float = Field(ge=-5, le=5)
    leverage: float = Field(ge=-5, le=5)
    dividend_yield: float = Field(ge=-5, le=5)


class FactorEstimate(BaseModel):
    """One factor estimate plus enough lineage to audit how it was obtained."""

    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    key: FactorKey
    value: float | None = Field(default=None, ge=-5, le=5)
    tier: FactorEvidenceTier
    source_label: str = Field(min_length=1, max_length=200)
    source_version: str = Field(min_length=1, max_length=100)
    as_of_date: date | None = None
    observation_start_date: date | None = None
    observation_end_date: date | None = None
    observation_count: int = Field(default=0, ge=0, le=100_000)
    minimum_observation_count: int | None = Field(default=None, ge=1, le=100_000)
    formula_version: str = Field(min_length=1, max_length=100)
    reason_code: str | None = Field(default=None, min_length=1, max_length=100)
    reason: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_tier_lineage(self) -> "FactorEstimate":
        if (self.observation_start_date is None) != (self.observation_end_date is None):
            raise ValueError("Factor-estimate observation dates must be supplied together")
        if self.observation_start_date is not None and self.observation_end_date is not None:
            if self.observation_end_date < self.observation_start_date:
                raise ValueError("Factor-estimate observation dates are inverted")
            if self.as_of_date is not None and self.observation_end_date > self.as_of_date:
                raise ValueError("Factor-estimate observations cannot extend beyond the as-of date")
        if self.tier == "unavailable":
            if self.value is not None:
                raise ValueError("Unavailable factor estimates cannot contain a value")
            if self.reason_code is None or self.reason is None:
                raise ValueError("Unavailable factor estimates require a reason code and reason")
            return self

        if self.value is None:
            raise ValueError("Available factor estimates require a value")
        if self.as_of_date is None:
            raise ValueError("Available factor estimates require an as-of date")
        if self.observation_count < 1:
            raise ValueError("Available factor estimates require at least one observation")
        if (
            self.minimum_observation_count is not None
            and self.observation_count < self.minimum_observation_count
        ):
            raise ValueError("Available factor estimates must meet their observation minimum")
        if self.tier == "returns_based" and (
            self.observation_start_date is None or self.observation_end_date is None
        ):
            raise ValueError("Returns-based estimates require an observation date range")
        return self


class FactorSourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_label: str = Field(min_length=1, max_length=200)
    source_version: str = Field(min_length=1, max_length=100)
    as_of_date: date | None = None
    retrieved_at: datetime | None = None


class SecurityFactorProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    name: str
    profile_kind: FactorProfileKind
    instrument_kind: InstrumentKind = "unknown"
    sector: str
    theme: str
    country: str
    exposures: FactorExposureVector | None = None
    factor_estimates: list[FactorEstimate] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_factor_values(self) -> "SecurityFactorProfile":
        if self.exposures is None and not self.factor_estimates:
            raise ValueError("Factor profiles require exposures or factor estimates")
        if not self.factor_estimates:
            return self

        keys = [estimate.key for estimate in self.factor_estimates]
        if len(set(keys)) != len(keys):
            raise ValueError("Factor profiles cannot contain duplicate factor estimates")
        missing = [key for key in FACTOR_KEYS if key not in set(keys)]
        if missing:
            raise ValueError(
                "Estimate-backed factor profiles require every factor key; missing "
                + ", ".join(missing)
            )
        if self.exposures is not None:
            unavailable = [
                estimate.key for estimate in self.factor_estimates if estimate.value is None
            ]
            if unavailable:
                raise ValueError(
                    "A complete exposure vector cannot accompany unavailable estimates"
                )
            for estimate in self.factor_estimates:
                if abs(getattr(self.exposures, estimate.key) - float(estimate.value)) > 1e-10:
                    raise ValueError(
                        f"Factor estimate {estimate.key} does not match the complete "
                        "exposure vector"
                    )
        return self


class FactorModelEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    source_label: str
    as_of_date: date
    benchmark: str
    centering: str
    profiles: list[SecurityFactorProfile]
    origin: FactorModelOrigin = "manual_upload"
    compilation_id: str | None = None
    formula_version: str | None = None
    generated_at: datetime | None = None
    provider: str | None = None
    schema_version: int = Field(default=1, ge=1, le=100)
    source_manifest: list[FactorSourceReference] = Field(default_factory=list)


class FactorEvidenceCoverage(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    covered_weight: float = Field(default=0.0, ge=0, le=1)
    direct_weight: float = Field(default=0.0, ge=0, le=1)
    returns_based_weight: float = Field(default=0.0, ge=0, le=1)
    provided_weight: float = Field(default=0.0, ge=0, le=1)
    unavailable_weight: float = Field(default=1.0, ge=0, le=1)
    direct_holdings: int = Field(default=0, ge=0, le=250)
    returns_based_holdings: int = Field(default=0, ge=0, le=250)
    provided_holdings: int = Field(default=0, ge=0, le=250)
    unavailable_holdings: int = Field(default=0, ge=0, le=250)

    @model_validator(mode="after")
    def validate_weight_partition(self) -> "FactorEvidenceCoverage":
        available = self.direct_weight + self.returns_based_weight + self.provided_weight
        if abs(self.covered_weight - available) > 1e-8:
            raise ValueError("Covered factor weight must equal the available tier weights")
        if abs(self.covered_weight + self.unavailable_weight - 1.0) > 1e-8:
            raise ValueError(
                "Available and unavailable factor weights must partition the portfolio"
            )
        return self


class FactorCoverage(BaseModel):
    key: FactorKey
    available: bool = False
    gate: FactorGate = "missing_evidence"
    coverage: FactorEvidenceCoverage = Field(default_factory=FactorEvidenceCoverage)


class FactorCompilationProgress(BaseModel):
    total_holdings: int = Field(default=0, ge=0, le=250)
    completed_holdings: int = Field(default=0, ge=0, le=250)
    covered_holdings: int = Field(default=0, ge=0, le=250)
    coverage: float = Field(default=0.0, ge=0, le=1)
    direct_estimates: int = Field(default=0, ge=0, le=2_500)
    returns_based_estimates: int = Field(default=0, ge=0, le=2_500)
    unavailable_estimates: int = Field(default=0, ge=0, le=2_500)
    provided_estimates: int = Field(default=0, ge=0, le=2_500)
    factor_coverage: list[FactorCoverage] = Field(default_factory=list)
    cached_holdings: int = Field(default=0, ge=0, le=250)
    fetched_holdings: int = Field(default=0, ge=0, le=250)
    completed_symbol_ids: list[str] = Field(default_factory=list, max_length=250)

    @model_validator(mode="after")
    def validate_price_progress(self) -> "FactorCompilationProgress":
        if len(self.completed_symbol_ids) != len(set(self.completed_symbol_ids)):
            raise ValueError("Factor-compilation progress cannot contain duplicate symbols")
        if len(self.completed_symbol_ids) > self.completed_holdings:
            raise ValueError("Factor price checkpoints cannot exceed completed holdings")
        if self.cached_holdings + self.fetched_holdings > self.completed_holdings:
            raise ValueError("Factor cache and fetch counts cannot exceed completed holdings")
        if self.completed_holdings > self.total_holdings:
            raise ValueError("Factor-compilation progress cannot exceed total holdings")
        return self


class FactorCompilationIssue(BaseModel):
    code: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=500)
    stage: FactorCompilationStage
    retryable: bool = False
    symbol: str | None = Field(default=None, max_length=32)
    scope: FactorCompilationIssueScope = "run"


class FactorCompilation(BaseModel):
    id: str
    portfolio_id: str
    status: FactorCompilationStatus
    stage: FactorCompilationStage
    provider: str
    model_id: str
    formula_version: str
    snapshot_fingerprint: str
    requested_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    next_retry_at: datetime | None = None
    progress: FactorCompilationProgress
    issues: list[FactorCompilationIssue] = Field(default_factory=list)
    analysis_ready: bool = False
    rebalance_ready: bool = False
    previous_model_preserved: bool = False
    current_model: bool = False


class FactorBand(BaseModel):
    key: FactorKey
    label: str
    direction: str
    lower_bound: float = Field(ge=-5, le=5)
    upper_bound: float = Field(ge=-5, le=5)


class FactorDriver(BaseModel):
    symbol: str
    name: str
    portfolio_weight: float
    security_exposure: float
    contribution: float
    evidence_kind: FactorEvidenceTier = "provided_model"


class FactorExposure(BaseModel):
    key: FactorKey
    label: str
    direction: str
    available: bool = True
    gate: FactorGate = "ready"
    score: float | None
    score_scope: FactorScoreScope = "full_portfolio"
    lower_bound: float
    upper_bound: float
    status: FactorBandStatus | None
    coverage: FactorEvidenceCoverage = Field(default_factory=FactorEvidenceCoverage)
    positive_drivers: list[FactorDriver] = Field(default_factory=list)
    negative_drivers: list[FactorDriver] = Field(default_factory=list)


class FactorGroupExposure(BaseModel):
    label: str
    weight: float


class FactorExclusion(BaseModel):
    symbol: str
    name: str
    weight: float
    reason: str


class FactorCompletionCandidate(BaseModel):
    symbol: str
    name: str
    profile_kind: FactorProfileKind
    instrument_kind: InstrumentKind
    current_weight: float = Field(default=0.0, ge=0, le=1)
    approval_kind: Literal["current_holding", "reviewed_completion_profile"]
    available_factor_keys: list[FactorKey] = Field(default_factory=list)


class FactorPolicy(BaseModel):
    label: str = "Illustrative policy bands"
    max_position_weight: float = Field(default=0.05, gt=0, le=1)
    max_sector_weight: float = Field(default=0.20, gt=0, le=1)
    max_theme_weight: float = Field(default=0.15, gt=0, le=1)
    min_completion_weight: float = Field(default=0.25, ge=0, le=1)
    max_completion_sleeve_weight: float = Field(default=0.25, gt=0, le=1)
    turnover_limit: float = Field(default=0.50, gt=0, le=1)
    enabled_factor_keys: list[FactorKey] = Field(default_factory=lambda: list(FACTOR_KEYS))
    completion_destination_symbols: list[str] = Field(default_factory=list, max_length=25)
    sector_constraint_enabled: bool = True
    theme_constraint_enabled: bool = True
    factor_bands: list[FactorBand] = Field(default_factory=list)

    @field_validator("enabled_factor_keys")
    @classmethod
    def validate_enabled_factor_keys(cls, value: list[FactorKey]) -> list[FactorKey]:
        if len(value) != len(set(value)):
            raise ValueError("Enabled factor keys must be unique")
        return value

    @field_validator("completion_destination_symbols")
    @classmethod
    def normalize_completion_destinations(cls, value: list[str]) -> list[str]:
        normalized = [symbol.strip().upper() for symbol in value]
        if any(not symbol or len(symbol) > 32 for symbol in normalized):
            raise ValueError("Completion destination symbols must be 1 to 32 characters")
        if len(normalized) != len(set(normalized)):
            raise ValueError("Completion destination symbols must be unique")
        return normalized


class FactorAnalysis(BaseModel):
    available: bool
    gate: FactorGate
    model_id: str
    methodology: str
    detail: str
    source_label: str
    as_of_date: date | None = None
    benchmark: str
    centering: str
    coverage: float
    profile_count: int = 0
    completion_sleeves: int = 0
    rebalance_ready: bool = False
    rebalance_detail: str = (
        "Factor rebalancing requires complete current-holding evidence, governed instrument "
        "types, and at least one completion sleeve."
    )
    scenario_configurable: bool = False
    scenario_detail: str = (
        "A scoped scenario requires at least one fully covered factor and one eligible "
        "user-approved destination."
    )
    sector_constraint_available: bool = False
    theme_constraint_available: bool = False
    completion_candidates: list[FactorCompletionCandidate] = Field(default_factory=list)
    source_manifest: list[FactorSourceReference] = Field(default_factory=list)
    exposures: list[FactorExposure] = Field(default_factory=list)
    sectors: list[FactorGroupExposure] = Field(default_factory=list)
    themes: list[FactorGroupExposure] = Field(default_factory=list)
    countries: list[FactorGroupExposure] = Field(default_factory=list)
    exclusions: list[FactorExclusion] = Field(default_factory=list)
    risk_attribution_available: bool = False
    risk_attribution_detail: str
    default_policy: FactorPolicy


class FactorWeightTarget(BaseModel):
    symbol: str
    name: str
    profile_kind: FactorProfileKind
    current_weight: float
    target_weight: float
    change_weight: float
    change_value: float
    estimated_gain: float | None


class FactorScenarioExposure(BaseModel):
    key: FactorKey
    label: str
    current_score: float
    target_score: float
    lower_bound: float
    upper_bound: float
    status: FactorBandStatus


class FactorConstraintCheck(BaseModel):
    key: str
    label: str
    target_value: float
    limit: float
    relation: Literal["at_most", "at_least"]
    passed: bool


class FactorTransitionResult(BaseModel):
    available: bool
    solver_success: bool
    solver_message: str
    policy: FactorPolicy
    turnover: float = 0.0
    estimated_sales: float = 0.0
    estimated_gain: float | None = None
    gain_estimate_coverage: float = 0.0
    target_weights: list[FactorWeightTarget] = Field(default_factory=list)
    exposures: list[FactorScenarioExposure] = Field(default_factory=list)
    constraint_checks: list[FactorConstraintCheck] = Field(default_factory=list)
    fixed_symbols: list[str] = Field(default_factory=list)
    remaining_violations: list[str] = Field(default_factory=list)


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
    source_label: str = "Tiingo ETF proxies with public factor returns"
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
        if self.compilation_id is None or self.generated_at is None or self.as_of_date is None:
            raise ValueError("Ready passive replicas require compilation and generation lineage")
        if self.training_observations < 1 or self.holdout_observations < 1:
            raise ValueError("Ready passive replicas require training and holdout observations")
        if not self.weights or len(self.weights) > 5:
            raise ValueError("Ready passive replicas require one to five proxy weights")
        if abs(sum(item.weight for item in self.weights) - 1.0) > 1e-8:
            raise ValueError("Passive replica weights must sum to one")
        if not self.factor_loadings or self.diagnostics is None or not self.points:
            raise ValueError("Ready passive replicas require loadings, diagnostics, and points")
        if self.full_points:
            if self.full_start_date is None or self.full_end_date is None:
                raise ValueError("Full replica paths require explicit start and end dates")
            if len(self.full_points) != self.full_observations + 1:
                raise ValueError("Full replica path length must match its return observations")
            if (
                not self.full_period_metrics
                or not self.full_period_portfolio_metrics
                or not self.full_period_benchmark_metrics
            ):
                raise ValueError("Full replica paths require same-interval metric catalogs")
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
    efficient_frontier: EfficientFrontierAnalysis
    factor_analysis: FactorAnalysis
    factor_compilation: FactorCompilation | None = None
    performance: PerformanceSummary
    daily_returns: DailyReturnSeries
    benchmark: BenchmarkSeries
    passive_replica: PassiveReplicaAnalysis
    passive_replica_compilation: PassiveReplicaCompilation | None = None
    passive_replica_catalog: list[PassiveReplicaCatalogItem] = Field(default_factory=list)
    tear_sheet: StrategyTearSheet
    capabilities: list[Capability]
    validation_issues: list[ValidationIssue]
    generated_at: datetime
