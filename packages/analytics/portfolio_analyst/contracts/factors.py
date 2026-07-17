from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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
