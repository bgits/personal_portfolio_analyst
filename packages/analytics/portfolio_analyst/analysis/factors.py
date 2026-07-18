from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

import numpy as np
from scipy.optimize import OptimizeResult, linprog

from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorAnalysis,
    FactorBand,
    FactorBandStatus,
    FactorCompletionCandidate,
    FactorConstraintCheck,
    FactorDriver,
    FactorEvidenceCoverage,
    FactorEvidenceTier,
    FactorExclusion,
    FactorExposure,
    FactorGate,
    FactorGroupExposure,
    FactorKey,
    FactorModelEvidence,
    FactorPolicy,
    FactorScenarioExposure,
    FactorTransitionResult,
    FactorWeightTarget,
    Holding,
    SecurityFactorProfile,
)

_FACTOR_CONFIG: tuple[tuple[FactorKey, str, str, float, float], ...] = (
    ("beta", "Beta", "Positive = above-market sensitivity", -0.15, 0.15),
    ("size", "Size", "Positive = larger-cap exposure", -0.40, 0.40),
    ("momentum", "Momentum", "Positive = recent-winner or trend exposure", -0.20, 0.20),
    (
        "residual_volatility",
        "Residual volatility",
        "Positive = higher idiosyncratic volatility",
        -0.25,
        0.25,
    ),
    ("liquidity", "Liquidity", "Positive = more liquid", 0.00, 0.90),
    ("value", "Value", "Positive = cheaper; negative = growth or expensive", -0.30, 0.30),
    ("growth", "Growth", "Positive = faster-growth exposure", -0.30, 0.30),
    (
        "quality",
        "Quality",
        "Positive = stronger profitability and balance-sheet quality",
        0.00,
        0.60,
    ),
    ("leverage", "Leverage", "Positive = more financial leverage", -0.20, 0.20),
    ("dividend_yield", "Dividend yield", "Positive = higher-yield exposure", -0.30, 0.30),
)


def _classification_label(value: str) -> str:
    return " ".join(value.split())


def _classification_key(value: str) -> str:
    return _classification_label(value).casefold()


def _effective_instrument_kind(
    profile: SecurityFactorProfile,
    holding: Holding | None,
) -> str:
    if profile.profile_kind == "completion_sleeve":
        return profile.instrument_kind if profile.instrument_kind != "unknown" else "fund"
    if profile.instrument_kind != "unknown":
        return profile.instrument_kind
    if holding is None:
        return "unknown"
    raw = " ".join(holding.security_type.casefold().split())
    if raw in {"stock", "equity", "common stock"}:
        return "equity"
    if raw in {"etf", "mutual fund", "fund"}:
        return "fund"
    if raw in {"cash", "money market"}:
        return "cash"
    if raw in {"bond", "fixed income", "fixed_income"}:
        return "fixed_income"
    if raw in {"option", "derivative"}:
        return "derivative"
    return "unknown"


def factor_rebalance_unknown_instrument_symbols(
    holdings: list[Holding],
    evidence: FactorModelEvidence,
) -> list[str]:
    """Return editable holdings that cannot be routed through governed constraints."""

    profiles = {
        profile.symbol.upper(): profile
        for profile in evidence.profiles
        if profile.profile_kind == "holding"
    }
    return [
        holding.symbol
        for holding in holdings
        if holding.market_value > 0
        and holding.supported
        and (profile := profiles.get(holding.symbol.upper())) is not None
        and _effective_instrument_kind(profile, holding) == "unknown"
    ]


def default_factor_bands() -> list[FactorBand]:
    return [
        FactorBand(
            key=key,
            label=label,
            direction=direction,
            lower_bound=lower,
            upper_bound=upper,
        )
        for key, label, direction, lower, upper in _FACTOR_CONFIG
    ]


def default_factor_policy() -> FactorPolicy:
    return FactorPolicy(factor_bands=default_factor_bands())


def _status(score: float, lower: float, upper: float, tolerance: float = 1e-8) -> FactorBandStatus:
    if score < lower - tolerance:
        return "below_band"
    if score > upper + tolerance:
        return "above_band"
    return "inside_band"


def _profile_factor_value(
    profile: SecurityFactorProfile,
    key: FactorKey,
) -> tuple[float | None, FactorEvidenceTier]:
    if profile.factor_estimates:
        estimate = next(item for item in profile.factor_estimates if item.key == key)
        return estimate.value, estimate.tier
    if profile.exposures is None:
        return None, "unavailable"
    return getattr(profile.exposures, key), "provided_model"


def _bounded_weight(value: float) -> float:
    return min(1.0, max(0.0, value))


def _unavailable(
    detail: str,
    *,
    evidence: FactorModelEvidence | None = None,
    coverage: float = 0.0,
    exclusions: list[FactorExclusion] | None = None,
    gate: FactorGate = "missing_evidence",
) -> FactorAnalysis:
    return FactorAnalysis(
        available=False,
        gate=gate,
        model_id=evidence.model_id if evidence else "style_factor_proxy_v1",
        methodology="Unavailable",
        detail=detail,
        source_label=evidence.source_label if evidence else "No factor evidence attached",
        as_of_date=evidence.as_of_date if evidence else None,
        benchmark=evidence.benchmark if evidence else "Not selected",
        centering=evidence.centering if evidence else "No centering convention attached",
        coverage=coverage,
        profile_count=len(evidence.profiles) if evidence else 0,
        completion_sleeves=(
            sum(profile.profile_kind == "completion_sleeve" for profile in evidence.profiles)
            if evidence
            else 0
        ),
        source_manifest=evidence.source_manifest if evidence else [],
        exclusions=exclusions or [],
        risk_attribution_available=False,
        risk_attribution_detail=(
            "Factor-risk attribution is unavailable because this contract does not include "
            "a factor covariance matrix or security-specific risk forecasts."
        ),
        default_policy=default_factor_policy(),
    )


def unavailable_factor_analysis() -> FactorAnalysis:
    return _unavailable(
        "Attach a versioned security-level factor profile to calculate weighted style exposures."
    )


def _group_exposures(
    holdings: list[Holding],
    weights: dict[str, float],
    profiles: dict[str, SecurityFactorProfile],
    attribute: str,
) -> list[FactorGroupExposure]:
    grouped: dict[str, tuple[str, float]] = {}
    for holding in holdings:
        if holding.market_value <= 0:
            continue
        profile = profiles.get(holding.symbol.upper())
        label = getattr(profile, attribute) if profile else "Unclassified"
        display_label = _classification_label(label)
        key = _classification_key(label)
        display, current = grouped.get(key, (display_label, 0.0))
        grouped[key] = (display, current + weights[holding.symbol.upper()])
    return [
        FactorGroupExposure(label=label, weight=weight)
        for label, weight in sorted(grouped.values(), key=lambda pair: pair[1], reverse=True)
    ]


_UNGOVERNED_CLASSIFICATIONS = {
    "",
    "n/a",
    "na",
    "not available",
    "not classified",
    "unclassified",
    "unknown",
}


def _available_factor_keys(profile: SecurityFactorProfile) -> list[FactorKey]:
    return [key for key in FACTOR_KEYS if _profile_factor_value(profile, key)[0] is not None]


def _classification_constraint_available(
    holdings: list[Holding],
    profiles: dict[str, SecurityFactorProfile],
    attribute: str,
) -> bool:
    direct_profiles = [
        profile
        for holding in holdings
        if holding.market_value > 0
        and holding.supported
        and (profile := profiles.get(holding.symbol.upper())) is not None
        and _effective_instrument_kind(profile, holding) == "equity"
    ]
    return bool(direct_profiles) and all(
        _classification_key(getattr(profile, attribute)) not in _UNGOVERNED_CLASSIFICATIONS
        for profile in direct_profiles
    )


def _completion_candidates(
    holdings: list[Holding],
    evidence: FactorModelEvidence,
    profiles: dict[str, SecurityFactorProfile],
    weights: dict[str, float],
) -> list[FactorCompletionCandidate]:
    candidates: list[FactorCompletionCandidate] = []
    for holding in holdings:
        profile = profiles.get(holding.symbol.upper())
        if (
            holding.market_value <= 0
            or not holding.supported
            or profile is None
            or _effective_instrument_kind(profile, holding) not in {"fund", "cash"}
        ):
            continue
        candidates.append(
            FactorCompletionCandidate(
                symbol=profile.symbol,
                name=profile.name,
                profile_kind="holding",
                instrument_kind=_effective_instrument_kind(profile, holding),
                current_weight=weights[holding.symbol.upper()],
                approval_kind="current_holding",
                available_factor_keys=_available_factor_keys(profile),
            )
        )
    for profile in evidence.profiles:
        if profile.profile_kind != "completion_sleeve":
            continue
        candidates.append(
            FactorCompletionCandidate(
                symbol=profile.symbol,
                name=profile.name,
                profile_kind="completion_sleeve",
                instrument_kind=_effective_instrument_kind(profile, None),
                current_weight=0.0,
                approval_kind="reviewed_completion_profile",
                available_factor_keys=_available_factor_keys(profile),
            )
        )
    return sorted(
        candidates,
        key=lambda candidate: (
            candidate.approval_kind != "current_holding",
            -candidate.current_weight,
            candidate.symbol,
        ),
    )


def _factor_exposure(
    band: FactorBand,
    positive: list[Holding],
    weights: dict[str, float],
    profiles: dict[str, SecurityFactorProfile],
) -> FactorExposure:
    covered: list[tuple[Holding, float, float, FactorEvidenceTier]] = []
    tier_weights: dict[FactorEvidenceTier, float] = {
        "direct_characteristic": 0.0,
        "returns_based": 0.0,
        "unavailable": 0.0,
        "provided_model": 0.0,
    }
    tier_holdings: dict[FactorEvidenceTier, int] = dict.fromkeys(tier_weights, 0)
    for holding in positive:
        weight = weights[holding.symbol.upper()]
        profile = profiles.get(holding.symbol.upper())
        value, tier = (
            _profile_factor_value(profile, band.key)
            if profile is not None
            else (None, "unavailable")
        )
        if value is None or tier == "unavailable":
            tier_weights["unavailable"] += weight
            tier_holdings["unavailable"] += 1
            continue
        tier_weights[tier] += weight
        tier_holdings[tier] += 1
        covered.append((holding, weight, value, tier))

    covered_weight = _bounded_weight(
        tier_weights["direct_characteristic"]
        + tier_weights["returns_based"]
        + tier_weights["provided_model"]
    )
    factor_available = covered_weight > 1e-12
    complete = factor_available and tier_holdings["unavailable"] == 0
    score = (
        sum(weight * value for _, weight, value, _ in covered) / covered_weight
        if factor_available
        else None
    )
    drivers = [
        FactorDriver(
            symbol=holding.symbol,
            name=holding.name,
            portfolio_weight=weight,
            security_exposure=value,
            contribution=(weight / covered_weight) * value,
            evidence_kind=tier,
        )
        for holding, weight, value, tier in covered
    ]
    return FactorExposure(
        key=band.key,
        label=band.label,
        direction=band.direction,
        available=factor_available,
        gate=(
            "ready" if complete else "partial_coverage" if factor_available else "missing_evidence"
        ),
        score=score,
        score_scope=(
            "full_portfolio"
            if complete
            else "covered_holdings_only"
            if factor_available
            else "unavailable"
        ),
        lower_bound=band.lower_bound,
        upper_bound=band.upper_bound,
        status=(
            _status(score, band.lower_bound, band.upper_bound)
            if complete and score is not None
            else None
        ),
        coverage=FactorEvidenceCoverage(
            covered_weight=covered_weight,
            direct_weight=_bounded_weight(tier_weights["direct_characteristic"]),
            returns_based_weight=_bounded_weight(tier_weights["returns_based"]),
            provided_weight=_bounded_weight(tier_weights["provided_model"]),
            unavailable_weight=_bounded_weight(1.0 - covered_weight),
            direct_holdings=tier_holdings["direct_characteristic"],
            returns_based_holdings=tier_holdings["returns_based"],
            provided_holdings=tier_holdings["provided_model"],
            unavailable_holdings=tier_holdings["unavailable"],
        ),
        positive_drivers=sorted(
            (driver for driver in drivers if driver.contribution > 0),
            key=lambda driver: driver.contribution,
            reverse=True,
        )[:4],
        negative_drivers=sorted(
            (driver for driver in drivers if driver.contribution < 0),
            key=lambda driver: driver.contribution,
        )[:4],
    )


def _scenario_readiness(
    ready_factor_keys: list[FactorKey],
    completion_candidates: list[FactorCompletionCandidate],
    unknown_instruments: list[str],
) -> tuple[bool, str]:
    compatible_candidates = [
        candidate
        for candidate in completion_candidates
        if set(candidate.available_factor_keys).intersection(ready_factor_keys)
    ]
    configurable = bool(ready_factor_keys and compatible_candidates and not unknown_instruments)
    if unknown_instruments:
        return configurable, (
            "A scoped factor scenario requires governed instrument routing for every editable "
            "positive holding."
        )
    if not ready_factor_keys:
        return configurable, (
            "A scoped factor scenario requires at least one factor with complete current-"
            "holding evidence."
        )
    if not compatible_candidates:
        return configurable, (
            "A scoped factor scenario requires an existing fund or cash holding, or a reviewed "
            "completion profile, with evidence for at least one fully covered factor."
        )
    factor_verb = "s are" if len(ready_factor_keys) != 1 else " is"
    return configurable, (
        f"{len(ready_factor_keys)} fully covered factor{factor_verb} available for a scoped "
        "scenario. Select at least one compatible destination before running it."
    )


def _rebalance_readiness(
    complete_model: bool,
    completion_sleeves: int,
    unknown_instruments: list[str],
) -> tuple[bool, str]:
    ready = complete_model and completion_sleeves > 0 and not unknown_instruments
    if ready:
        return True, (
            "Every constrained factor has complete current-holding evidence, instrument routing "
            "is governed, and at least one completion sleeve is available."
        )
    if unknown_instruments:
        return False, (
            "Factor scenarios remain locked because one or more supported holdings lack a "
            "governed instrument kind."
        )
    if complete_model and completion_sleeves == 0:
        return False, (
            "Factor scenarios remain locked until at least one governed completion sleeve "
            "is available."
        )
    return False, (
        "Factor scenarios remain locked until every constrained factor has complete "
        "current-holding evidence."
    )


class _UnavailableFactorAnalysis(Exception):
    def __init__(self, analysis: FactorAnalysis) -> None:
        self.analysis = analysis


@dataclass(frozen=True)
class _FactorAnalysisInputs:
    evidence: FactorModelEvidence
    positive: list[Holding]
    profiles: dict[str, SecurityFactorProfile]
    weights: dict[str, float]
    exclusions: list[FactorExclusion]
    coverage: float
    estimate_backed: bool


def _factor_analysis_inputs(
    snapshot_date: date,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
) -> _FactorAnalysisInputs:
    negative = [holding.symbol for holding in holdings if holding.market_value < 0]
    if negative:
        raise _UnavailableFactorAnalysis(
            _unavailable(
                "Style-factor analysis is long-only in V1 and cannot silently omit negative-"
                "value positions: " + ", ".join(negative),
                evidence=evidence,
                gate="long_only_scope",
            )
        )
    positive = [holding for holding in holdings if holding.market_value > 0]
    total_value = sum(holding.market_value for holding in positive)
    if total_value <= 0:
        raise _UnavailableFactorAnalysis(
            _unavailable(
                "Factor analysis requires a positive reconciled portfolio value.",
                gate="invalid_portfolio",
            )
        )
    if evidence is None:
        raise _UnavailableFactorAnalysis(unavailable_factor_analysis())
    profiles = {
        profile.symbol.upper(): profile
        for profile in evidence.profiles
        if profile.profile_kind == "holding"
    }
    weights = {holding.symbol.upper(): holding.market_value / total_value for holding in positive}
    exclusions = [
        FactorExclusion(
            symbol=holding.symbol,
            name=holding.name,
            weight=weights[holding.symbol.upper()],
            reason="No matching security-level factor profile",
        )
        for holding in positive
        if holding.symbol.upper() not in profiles
    ]
    coverage = (
        sum(holding.market_value for holding in positive if holding.symbol.upper() in profiles)
        / total_value
    )
    age_days = (snapshot_date - evidence.as_of_date).days
    if age_days < 0:
        raise _UnavailableFactorAnalysis(
            _unavailable(
                "Factor evidence is dated after the holdings snapshot.",
                evidence=evidence,
                coverage=coverage,
                exclusions=exclusions,
                gate="stale_evidence",
            )
        )
    if age_days > 31:
        raise _UnavailableFactorAnalysis(
            _unavailable(
                "Factor evidence is more than 31 calendar days from the holdings snapshot.",
                evidence=evidence,
                coverage=coverage,
                exclusions=exclusions,
                gate="stale_evidence",
            )
        )
    estimate_backed = any(profile.factor_estimates for profile in profiles.values())
    if exclusions and not estimate_backed:
        raise _UnavailableFactorAnalysis(
            _unavailable(
                "Weighted factor scores require profiles for 100% of positive portfolio value; "
                "missing holdings remain visible below.",
                evidence=evidence,
                coverage=coverage,
                exclusions=exclusions,
                gate="incomplete_coverage",
            )
        )
    return _FactorAnalysisInputs(
        evidence=evidence,
        positive=positive,
        profiles=profiles,
        weights=weights,
        exclusions=exclusions,
        coverage=coverage,
        estimate_backed=estimate_backed,
    )


def _factor_analysis_gate(
    complete_model: bool,
    available_exposures: list[FactorExposure],
) -> FactorGate:
    if complete_model:
        return "ready"
    if available_exposures:
        return "partial_coverage"
    return "missing_evidence"


def _factor_analysis_methodology_detail(
    complete_model: bool,
    estimate_backed: bool,
) -> tuple[str, str]:
    methodology = (
        "Weighted tiered security-level style-factor proxy"
        if estimate_backed
        else "Weighted security-level style-factor proxy"
    )
    if not complete_model:
        return methodology, (
            "Available scores are normalized over each factor's covered holdings only. Missing "
            "portfolio weight remains explicit, and partial scores have no policy-band status. "
            "These are not licensed MSCI Barra data, official z-scores, expected returns, or "
            "factor-risk shares."
        )
    if estimate_backed:
        return methodology, (
            "Scores are value-weighted normalized proxy units under the attached centering "
            "convention. They are not licensed MSCI Barra data, official z-scores, expected "
            "returns, or factor-risk shares."
        )
    return methodology, (
        "Scores are weighted, approximately benchmark-centered exposure units. They are not "
        "licensed MSCI Barra data, official z-scores, expected returns, or factor-risk shares."
    )


def analyze_factor_model(
    snapshot_date: date,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
) -> FactorAnalysis:
    try:
        inputs = _factor_analysis_inputs(snapshot_date, holdings, evidence)
    except _UnavailableFactorAnalysis as exc:
        return exc.analysis
    evidence = inputs.evidence
    positive = inputs.positive
    profiles = inputs.profiles
    weights = inputs.weights
    exclusions = inputs.exclusions
    coverage = inputs.coverage
    estimate_backed = inputs.estimate_backed

    exposures = [
        _factor_exposure(band, positive, weights, profiles) for band in default_factor_bands()
    ]

    available_exposures = [exposure for exposure in exposures if exposure.available]
    complete_model = bool(available_exposures) and all(
        exposure.gate == "ready" for exposure in exposures
    )
    completion_sleeves = sum(
        profile.profile_kind == "completion_sleeve" for profile in evidence.profiles
    )
    unknown_instruments = factor_rebalance_unknown_instrument_symbols(holdings, evidence)
    ready_factor_keys = [
        exposure.key
        for exposure in exposures
        if exposure.gate == "ready" and exposure.score_scope == "full_portfolio"
    ]
    completion_candidates = _completion_candidates(positive, evidence, profiles, weights)
    sector_constraint_available = _classification_constraint_available(positive, profiles, "sector")
    theme_constraint_available = _classification_constraint_available(positive, profiles, "theme")
    scenario_configurable, scenario_detail = _scenario_readiness(
        ready_factor_keys,
        completion_candidates,
        unknown_instruments,
    )
    rebalance_ready, rebalance_detail = _rebalance_readiness(
        complete_model,
        completion_sleeves,
        unknown_instruments,
    )
    factor_coverage = sum(exposure.coverage.covered_weight for exposure in exposures) / len(
        exposures
    )
    methodology, detail = _factor_analysis_methodology_detail(
        complete_model,
        estimate_backed,
    )
    return FactorAnalysis(
        available=bool(available_exposures),
        gate=_factor_analysis_gate(complete_model, available_exposures),
        model_id=evidence.model_id,
        methodology=methodology,
        detail=detail,
        source_label=evidence.source_label,
        as_of_date=evidence.as_of_date,
        benchmark=evidence.benchmark,
        centering=evidence.centering,
        coverage=factor_coverage if estimate_backed else coverage,
        profile_count=len(evidence.profiles),
        completion_sleeves=completion_sleeves,
        rebalance_ready=rebalance_ready,
        rebalance_detail=rebalance_detail,
        scenario_configurable=scenario_configurable,
        scenario_detail=scenario_detail,
        sector_constraint_available=sector_constraint_available,
        theme_constraint_available=theme_constraint_available,
        completion_candidates=completion_candidates,
        source_manifest=evidence.source_manifest,
        exposures=exposures,
        sectors=_group_exposures(positive, weights, profiles, "sector"),
        themes=_group_exposures(positive, weights, profiles, "theme"),
        countries=_group_exposures(positive, weights, profiles, "country"),
        exclusions=exclusions,
        risk_attribution_available=False,
        risk_attribution_detail=(
            "No factor covariance matrix or security-specific risk forecast is attached, so this "
            "view does not attribute portfolio variance to factors or specific risk."
        ),
        default_policy=default_factor_policy().model_copy(
            update={
                "enabled_factor_keys": ready_factor_keys,
                "completion_destination_symbols": [
                    candidate.symbol
                    for candidate in completion_candidates
                    if candidate.approval_kind == "reviewed_completion_profile"
                ],
                "sector_constraint_enabled": sector_constraint_available,
                "theme_constraint_enabled": theme_constraint_available,
            }
        ),
    )


def _normalized_policy(policy: FactorPolicy) -> FactorPolicy:
    supplied = {band.key: band for band in policy.factor_bands}
    if len(supplied) != len(policy.factor_bands):
        raise ValueError("Factor policy contains duplicate factor bands")
    defaults = {band.key: band for band in default_factor_bands()}
    unknown = supplied.keys() - defaults.keys()
    if unknown:
        raise ValueError(
            f"Factor policy contains unsupported factors: {', '.join(sorted(unknown))}"
        )
    bands = []
    for key in FACTOR_KEYS:
        default = defaults[key]
        provided = supplied.get(key)
        bands.append(
            default.model_copy(
                update={
                    "lower_bound": provided.lower_bound,
                    "upper_bound": provided.upper_bound,
                }
            )
            if provided
            else default
        )
    invalid = [
        band.label
        for band in bands
        if band.key in policy.enabled_factor_keys and band.lower_bound > band.upper_bound
    ]
    if invalid:
        raise ValueError(f"Factor policy has inverted bands: {', '.join(invalid)}")
    if not policy.enabled_factor_keys:
        raise ValueError("Factor policy must enable at least one fully covered factor")
    enabled_keys = [key for key in FACTOR_KEYS if key in policy.enabled_factor_keys]
    allowed_labels = {
        "Illustrative policy bands",
        "Least-change correction",
        "Long-run core and satellite",
    }
    return policy.model_copy(
        update={
            "label": policy.label if policy.label in allowed_labels else "Custom factor guardrails",
            "enabled_factor_keys": enabled_keys,
            "factor_bands": bands,
        }
    )


def _failure(
    policy: FactorPolicy,
    message: str,
    violations: Iterable[str] = (),
    fixed_symbols: Iterable[str] = (),
) -> FactorTransitionResult:
    return FactorTransitionResult(
        available=False,
        solver_success=False,
        solver_message=message,
        policy=policy,
        fixed_symbols=list(fixed_symbols),
        remaining_violations=list(violations),
    )


def _safe_failure_policy(policy: FactorPolicy) -> FactorPolicy:
    allowed_labels = {
        "Illustrative policy bands",
        "Least-change correction",
        "Long-run core and satellite",
    }
    return policy.model_copy(
        update={
            "label": policy.label if policy.label in allowed_labels else "Custom factor guardrails",
            "factor_bands": default_factor_bands(),
        }
    )


class _TransitionInputError(ValueError):
    def __init__(
        self,
        message: str,
        policy: FactorPolicy,
        fixed_symbols: Iterable[str] = (),
    ) -> None:
        super().__init__(message)
        self.policy = policy
        self.fixed_symbols = list(fixed_symbols)


@dataclass(frozen=True)
class _TransitionContext:
    policy: FactorPolicy
    analysis: FactorAnalysis
    positive: list[Holding]
    unsupported: list[str]
    total_value: float
    holding_by_symbol: dict[str, Holding]
    profiles: list[SecurityFactorProfile]
    enabled_bands: list[FactorBand]
    selected_destinations: set[str]


@dataclass(frozen=True)
class _TransitionProblem:
    current: np.ndarray
    sleeve_indices: list[int]
    destination_indices: list[int]
    position_indices: list[int]
    direct_indices: list[int]
    variable_bounds: list[tuple[float, float | None]]
    bounds: list[tuple[float, float | None]]
    constraint_rows: list[np.ndarray]
    constraint_limits: list[float]
    classification_constraints: list[tuple[str, float]]


def _completion_destination_selection(
    policy: FactorPolicy,
    analysis: FactorAnalysis,
    unsupported: list[str],
) -> tuple[FactorPolicy, set[str]]:
    eligible = {candidate.symbol.upper() for candidate in analysis.completion_candidates}
    selected = set(policy.completion_destination_symbols)
    if not selected:
        selected = {
            candidate.symbol.upper()
            for candidate in analysis.completion_candidates
            if candidate.approval_kind == "reviewed_completion_profile"
        }
        if selected:
            policy = policy.model_copy(update={"completion_destination_symbols": sorted(selected)})
    invalid = sorted(selected - eligible)
    if invalid:
        raise _TransitionInputError(
            "Factor transition contains an unrecognized or ineligible completion destination: "
            + ", ".join(invalid),
            policy,
            unsupported,
        )
    if not selected:
        raise _TransitionInputError(
            "Select at least one eligible fund, cash holding, or reviewed completion profile",
            policy,
            unsupported,
        )
    return policy, selected


def _selected_completion_profiles(
    evidence: FactorModelEvidence,
    holding_by_symbol: dict[str, Holding],
    selected_destinations: set[str],
    policy: FactorPolicy,
    unsupported: list[str],
) -> list[SecurityFactorProfile]:
    profiles = [
        profile
        for profile in evidence.profiles
        if profile.profile_kind == "completion_sleeve"
        and profile.symbol.upper() in selected_destinations
        and profile.symbol.upper() not in holding_by_symbol
    ]
    if len(holding_by_symbol) > 250 or len(profiles) > 25:
        raise _TransitionInputError(
            "Factor transition universe exceeds the governed V1 limits",
            policy,
            unsupported,
        )
    invalid = [
        profile.symbol
        for profile in profiles
        if _classification_key(profile.sector) != "diversified core"
        or _classification_key(profile.theme) != "diversified core"
    ]
    if invalid:
        raise _TransitionInputError(
            "Completion sleeves must be governed diversified-core destinations: "
            + ", ".join(invalid),
            policy,
            unsupported,
        )
    return profiles


def _validate_transition_factor_inputs(
    profiles: list[SecurityFactorProfile],
    enabled_bands: list[FactorBand],
    analysis: FactorAnalysis,
    policy: FactorPolicy,
    unsupported: list[str],
) -> None:
    unavailable_values = [
        f"{profile.symbol}:{band.key}"
        for profile in profiles
        for band in enabled_bands
        if _profile_factor_value(profile, band.key)[0] is None
    ]
    if unavailable_values:
        preview = ", ".join(unavailable_values[:8])
        suffix = " …" if len(unavailable_values) > 8 else ""
        raise _TransitionInputError(
            "Factor transition requires complete evidence for every constrained factor and "
            f"destination; unavailable {preview}{suffix}",
            policy,
            unsupported,
        )
    if policy.sector_constraint_enabled and not analysis.sector_constraint_available:
        raise _TransitionInputError(
            "Direct-sector constraints require governed classifications for every editable "
            "equity holding",
            policy,
            unsupported,
        )
    if policy.theme_constraint_enabled and not analysis.theme_constraint_available:
        raise _TransitionInputError(
            "Direct-theme constraints require governed classifications for every editable "
            "equity holding",
            policy,
            unsupported,
        )


def _transition_context(
    holdings: list[Holding],
    evidence: FactorModelEvidence,
    policy: FactorPolicy,
    analysis: FactorAnalysis,
) -> _TransitionContext:
    positive = [holding for holding in holdings if holding.market_value > 0]
    unsupported = [holding.symbol for holding in positive if not holding.supported]
    total_value = sum(holding.market_value for holding in positive)
    holding_by_symbol = {holding.symbol.upper(): holding for holding in positive}
    profile_by_symbol = {profile.symbol.upper(): profile for profile in evidence.profiles}
    missing_profiles = [
        holding.symbol for holding in positive if holding.symbol.upper() not in profile_by_symbol
    ]
    if missing_profiles:
        raise _TransitionInputError(
            "Factor transition requires a profile for every positive holding: "
            + ", ".join(missing_profiles),
            policy,
            unsupported,
        )
    unknown_instruments = factor_rebalance_unknown_instrument_symbols(holdings, evidence)
    if unknown_instruments:
        raise _TransitionInputError(
            "Factor transition requires a governed instrument kind for every editable "
            "positive holding; unresolved " + ", ".join(unknown_instruments),
            policy,
            unsupported,
        )
    policy, selected = _completion_destination_selection(policy, analysis, unsupported)
    completion_profiles = _selected_completion_profiles(
        evidence,
        holding_by_symbol,
        selected,
        policy,
        unsupported,
    )
    current_profiles = [profile_by_symbol[holding.symbol.upper()] for holding in positive]
    profiles = current_profiles + completion_profiles
    enabled_bands = [band for band in policy.factor_bands if band.key in policy.enabled_factor_keys]
    _validate_transition_factor_inputs(
        profiles,
        enabled_bands,
        analysis,
        policy,
        unsupported,
    )
    return _TransitionContext(
        policy=policy,
        analysis=analysis,
        positive=positive,
        unsupported=unsupported,
        total_value=total_value,
        holding_by_symbol=holding_by_symbol,
        profiles=profiles,
        enabled_bands=enabled_bands,
        selected_destinations=selected,
    )


def _transition_indices(
    context: _TransitionContext,
) -> tuple[list[int], list[int], list[int], list[int]]:
    sleeve_indices = [
        index
        for index, profile in enumerate(context.profiles)
        if profile.profile_kind == "completion_sleeve"
        or (
            (holding := context.holding_by_symbol.get(profile.symbol.upper())) is not None
            and holding.supported
            and _effective_instrument_kind(profile, holding) in {"fund", "cash"}
        )
    ]
    destination_indices = [
        index
        for index, profile in enumerate(context.profiles)
        if profile.symbol.upper() in context.selected_destinations
    ]
    position_indices = [
        index
        for index, profile in enumerate(context.profiles)
        if (holding := context.holding_by_symbol.get(profile.symbol.upper())) is not None
        and holding.supported
        and index not in sleeve_indices
    ]
    direct_indices = [
        index
        for index, profile in enumerate(context.profiles)
        if (
            (holding := context.holding_by_symbol.get(profile.symbol.upper())) is not None
            and holding.supported
            and _effective_instrument_kind(profile, holding) == "equity"
        )
    ]
    return sleeve_indices, destination_indices, position_indices, direct_indices


def _transition_bounds(
    context: _TransitionContext,
    current: np.ndarray,
    sleeve_indices: list[int],
    destination_indices: list[int],
) -> list[tuple[float, float | None]]:
    bounds: list[tuple[float, float | None]] = []
    for index, profile in enumerate(context.profiles):
        holding = context.holding_by_symbol.get(profile.symbol.upper())
        if holding and not holding.supported:
            fixed = holding.market_value / context.total_value
            bounds.append((fixed, fixed))
        elif index in sleeve_indices:
            upper = (
                context.policy.max_completion_sleeve_weight
                if index in destination_indices
                else min(float(current[index]), context.policy.max_completion_sleeve_weight)
            )
            bounds.append((0.0, upper))
        else:
            bounds.append((0.0, context.policy.max_position_weight))
    return bounds


def _append_weight_constraint(
    rows: list[np.ndarray],
    limits: list[float],
    coefficients: np.ndarray,
    limit: float,
    count: int,
) -> None:
    rows.append(np.concatenate([coefficients, np.zeros(count)]))
    limits.append(limit)


def _base_transition_constraints(
    current: np.ndarray,
) -> tuple[list[np.ndarray], list[float]]:
    count = len(current)
    rows: list[np.ndarray] = []
    limits: list[float] = []
    for index in range(count):
        positive_delta = np.zeros(count * 2)
        positive_delta[index] = 1.0
        positive_delta[count + index] = -1.0
        rows.append(positive_delta)
        limits.append(current[index])

        negative_delta = np.zeros(count * 2)
        negative_delta[index] = -1.0
        negative_delta[count + index] = -1.0
        rows.append(negative_delta)
        limits.append(-current[index])
    return rows, limits


def _classification_constraint_configuration(
    policy: FactorPolicy,
) -> list[tuple[str, float]]:
    constraints: list[tuple[str, float]] = []
    if policy.sector_constraint_enabled:
        constraints.append(("sector", policy.max_sector_weight))
    if policy.theme_constraint_enabled:
        constraints.append(("theme", policy.max_theme_weight))
    return constraints


def _build_transition_problem(context: _TransitionContext) -> _TransitionProblem:
    count = len(context.profiles)
    current = np.array(
        [
            context.holding_by_symbol[profile.symbol.upper()].market_value / context.total_value
            if profile.symbol.upper() in context.holding_by_symbol
            else 0.0
            for profile in context.profiles
        ],
        dtype=float,
    )
    sleeve, destinations, positions, direct = _transition_indices(context)
    variable_bounds = _transition_bounds(context, current, sleeve, destinations)
    rows, limits = _base_transition_constraints(current)
    turnover_coefficients = np.zeros(count * 2)
    turnover_coefficients[count:] = 1.0
    rows.append(turnover_coefficients)
    limits.append(2.0 * context.policy.turnover_limit)

    for band in context.enabled_bands:
        vector = np.array(
            [float(_profile_factor_value(profile, band.key)[0]) for profile in context.profiles],
            dtype=float,
        )
        _append_weight_constraint(rows, limits, vector, band.upper_bound, count)
        _append_weight_constraint(rows, limits, -vector, -band.lower_bound, count)

    classification_constraints = _classification_constraint_configuration(context.policy)
    for attribute, limit in classification_constraints:
        groups: dict[str, list[int]] = {}
        for index in direct:
            key = _classification_key(getattr(context.profiles[index], attribute))
            groups.setdefault(key, []).append(index)
        for indices in groups.values():
            vector = np.zeros(count)
            vector[indices] = 1.0
            _append_weight_constraint(rows, limits, vector, limit, count)

    if context.policy.min_completion_weight > 0 and not destinations:
        raise _TransitionInputError(
            "No approved completion destinations are available",
            context.policy,
            context.unsupported,
        )
    core_vector = np.zeros(count)
    core_vector[destinations] = -1.0
    _append_weight_constraint(
        rows,
        limits,
        core_vector,
        -context.policy.min_completion_weight,
        count,
    )
    return _TransitionProblem(
        current=current,
        sleeve_indices=sleeve,
        destination_indices=destinations,
        position_indices=positions,
        direct_indices=direct,
        variable_bounds=variable_bounds,
        bounds=variable_bounds + [(0.0, None) for _ in range(count)],
        constraint_rows=rows,
        constraint_limits=limits,
        classification_constraints=classification_constraints,
    )


def _solve_transition_problem(
    context: _TransitionContext,
    problem: _TransitionProblem,
) -> OptimizeResult:
    count = len(context.profiles)
    objective = np.concatenate([np.zeros(count), np.full(count, 0.5)])
    equality = np.concatenate([np.ones(count), np.zeros(count)]).reshape(1, -1)
    try:
        result = linprog(
            objective,
            A_ub=np.vstack(problem.constraint_rows),
            b_ub=np.array(problem.constraint_limits),
            A_eq=equality,
            b_eq=np.array([1.0]),
            bounds=problem.bounds,
            method="highs",
        )
    except (TypeError, ValueError) as exc:
        raise _TransitionInputError(
            f"Factor solver rejected the policy: {exc}",
            context.policy,
            context.unsupported,
        ) from exc
    if not result.success or result.x is None:
        raise _TransitionInputError(
            str(result.message),
            context.policy,
            context.unsupported,
        )
    return result


def _factor_target_scores(
    context: _TransitionContext,
    target: np.ndarray,
) -> tuple[dict[FactorKey, float], list[str]]:
    scores: dict[FactorKey, float] = {}
    violations: list[str] = []
    for band in context.enabled_bands:
        vector = np.array(
            [float(_profile_factor_value(profile, band.key)[0]) for profile in context.profiles],
            dtype=float,
        )
        score = float(target @ vector)
        scores[band.key] = score
        if _status(score, band.lower_bound, band.upper_bound) != "inside_band":
            violations.append(f"{band.label} remains outside its policy band")
    return scores, violations


def _classification_target_weights(
    context: _TransitionContext,
    problem: _TransitionProblem,
    target: np.ndarray,
) -> tuple[dict[str, dict[str, float]], list[str]]:
    grouped: dict[str, dict[str, float]] = {"sector": {}, "theme": {}}
    for attribute in grouped:
        for index in problem.direct_indices:
            key = _classification_key(getattr(context.profiles[index], attribute))
            grouped[attribute][key] = grouped[attribute].get(key, 0.0) + float(target[index])
    violations: list[str] = []
    for attribute, limit in problem.classification_constraints:
        for key, weight in grouped[attribute].items():
            if weight > limit + 1e-7:
                violations.append(f"{attribute.title()} {key} exceeds its cap")
    return grouped, violations


def _solution_violations(
    context: _TransitionContext,
    problem: _TransitionProblem,
    target: np.ndarray,
    turnover: float,
) -> tuple[list[str], dict[FactorKey, float], dict[str, dict[str, float]], float]:
    violations: list[str] = []
    if not np.isclose(target.sum(), 1.0, atol=1e-7):
        violations.append("Target weights do not sum to 100%")
    if np.any(target < -1e-8):
        violations.append("Target contains a negative weight")
    if turnover > context.policy.turnover_limit + 1e-7:
        violations.append("One-way turnover exceeds the policy limit")
    for index, (lower, upper) in enumerate(problem.variable_bounds):
        if target[index] < lower - 1e-7 or (upper is not None and target[index] > upper + 1e-7):
            violations.append(f"{context.profiles[index].symbol} violates its destination bound")
    scores, factor_violations = _factor_target_scores(context, target)
    grouped, classification_violations = _classification_target_weights(
        context,
        problem,
        target,
    )
    violations.extend(factor_violations)
    violations.extend(classification_violations)
    core_weight = (
        float(target[problem.destination_indices].sum()) if problem.destination_indices else 0.0
    )
    if core_weight < context.policy.min_completion_weight - 1e-7:
        violations.append("Diversified core remains below its minimum")
    return violations, scores, grouped, core_weight


def _transition_constraint_checks(
    context: _TransitionContext,
    problem: _TransitionProblem,
    target: np.ndarray,
    turnover: float,
    grouped_targets: dict[str, dict[str, float]],
    core_weight: float,
) -> list[FactorConstraintCheck]:
    direct_weight = max(
        (float(target[index]) for index in problem.position_indices),
        default=0.0,
    )
    sleeve_weight = max(
        (float(target[index]) for index in problem.sleeve_indices),
        default=0.0,
    )
    checks = [
        FactorConstraintCheck(
            key="direct_security",
            label="Largest direct-security position",
            target_value=direct_weight,
            limit=context.policy.max_position_weight,
            relation="at_most",
            passed=direct_weight <= context.policy.max_position_weight + 1e-7,
        ),
        FactorConstraintCheck(
            key="sleeve",
            label="Largest fund, cash, or completion sleeve",
            target_value=sleeve_weight,
            limit=context.policy.max_completion_sleeve_weight,
            relation="at_most",
            passed=sleeve_weight <= context.policy.max_completion_sleeve_weight + 1e-7,
        ),
        FactorConstraintCheck(
            key="core",
            label="Approved-destination allocation",
            target_value=core_weight,
            limit=context.policy.min_completion_weight,
            relation="at_least",
            passed=core_weight >= context.policy.min_completion_weight - 1e-7,
        ),
        FactorConstraintCheck(
            key="turnover",
            label="One-way turnover",
            target_value=turnover,
            limit=context.policy.turnover_limit,
            relation="at_most",
            passed=turnover <= context.policy.turnover_limit + 1e-7,
        ),
    ]
    if context.policy.sector_constraint_enabled:
        maximum = max(grouped_targets["sector"].values(), default=0.0)
        checks.insert(
            2,
            FactorConstraintCheck(
                key="sector",
                label="Largest direct-stock sector",
                target_value=maximum,
                limit=context.policy.max_sector_weight,
                relation="at_most",
                passed=maximum <= context.policy.max_sector_weight + 1e-7,
            ),
        )
    if context.policy.theme_constraint_enabled:
        maximum = max(grouped_targets["theme"].values(), default=0.0)
        checks.insert(
            3 if context.policy.sector_constraint_enabled else 2,
            FactorConstraintCheck(
                key="theme",
                label="Largest direct-stock theme",
                target_value=maximum,
                limit=context.policy.max_theme_weight,
                relation="at_most",
                passed=maximum <= context.policy.max_theme_weight + 1e-7,
            ),
        )
    return checks


def _transition_weight_targets(
    context: _TransitionContext,
    problem: _TransitionProblem,
    target: np.ndarray,
) -> list[FactorWeightTarget]:
    targets: list[FactorWeightTarget] = []
    for index, profile in enumerate(context.profiles):
        change_weight = float(target[index] - problem.current[index])
        change_value = change_weight * context.total_value
        holding = context.holding_by_symbol.get(profile.symbol.upper())
        estimated_gain: float | None = 0.0
        if change_value < 0 and holding:
            if holding.cost_basis is None:
                estimated_gain = None
            else:
                embedded_gain_ratio = min(
                    1.0,
                    max(0.0, 1.0 - holding.cost_basis / holding.market_value),
                )
                estimated_gain = -change_value * embedded_gain_ratio
        targets.append(
            FactorWeightTarget(
                symbol=profile.symbol,
                name=profile.name,
                profile_kind=profile.profile_kind,
                current_weight=float(problem.current[index]),
                target_weight=float(target[index]),
                change_weight=change_weight,
                change_value=change_value,
                estimated_gain=estimated_gain,
            )
        )
    return sorted(targets, key=lambda item: abs(item.change_weight), reverse=True)


def _successful_transition(
    context: _TransitionContext,
    problem: _TransitionProblem,
    result: OptimizeResult,
    target: np.ndarray,
    turnover: float,
    target_scores: dict[FactorKey, float],
    grouped_targets: dict[str, dict[str, float]],
    core_weight: float,
) -> FactorTransitionResult:
    targets = _transition_weight_targets(context, problem, target)
    estimated_sales = sum(max(0.0, -item.change_value) for item in targets)
    sales_with_basis = sum(
        max(0.0, -item.change_value)
        for item in targets
        if item.change_value < 0 and item.estimated_gain is not None
    )
    missing_basis_sale = any(
        item.change_value < 0 and item.estimated_gain is None for item in targets
    )
    current_exposures = {item.key: item for item in context.analysis.exposures}
    return FactorTransitionResult(
        available=True,
        solver_success=True,
        solver_message=str(result.message),
        policy=context.policy,
        turnover=turnover,
        estimated_sales=estimated_sales,
        estimated_gain=(
            None if missing_basis_sale else sum(item.estimated_gain or 0.0 for item in targets)
        ),
        gain_estimate_coverage=(sales_with_basis / estimated_sales if estimated_sales > 0 else 1.0),
        target_weights=targets,
        exposures=[
            FactorScenarioExposure(
                key=band.key,
                label=band.label,
                current_score=float(current_exposures[band.key].score),
                target_score=target_scores[band.key],
                lower_bound=band.lower_bound,
                upper_bound=band.upper_bound,
                status=_status(target_scores[band.key], band.lower_bound, band.upper_bound),
            )
            for band in context.enabled_bands
        ],
        constraint_checks=_transition_constraint_checks(
            context,
            problem,
            target,
            turnover,
            grouped_targets,
            core_weight,
        ),
        fixed_symbols=context.unsupported,
    )


def optimize_factor_transition(
    snapshot_date: date,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
    policy: FactorPolicy,
) -> FactorTransitionResult:
    try:
        normalized_policy = _normalized_policy(policy)
    except ValueError as exc:
        return _failure(_safe_failure_policy(policy), str(exc))
    analysis = analyze_factor_model(snapshot_date, holdings, evidence)
    if not analysis.available or evidence is None:
        return _failure(normalized_policy, analysis.detail)

    try:
        context = _transition_context(holdings, evidence, normalized_policy, analysis)
        problem = _build_transition_problem(context)
        result = _solve_transition_problem(context, problem)
    except _TransitionInputError as exc:
        return _failure(exc.policy, str(exc), fixed_symbols=exc.fixed_symbols)

    count = len(context.profiles)
    target = np.where(np.abs(result.x[:count]) < 1e-10, 0.0, result.x[:count])
    turnover = 0.5 * float(np.abs(target - problem.current).sum())
    violations, target_scores, grouped_targets, core_weight = _solution_violations(
        context,
        problem,
        target,
        turnover,
    )
    if violations:
        return _failure(
            context.policy,
            "Solver returned a target that failed post-solve validation",
            violations,
            context.unsupported,
        )
    return _successful_transition(
        context,
        problem,
        result,
        target,
        turnover,
        target_scores,
        grouped_targets,
        core_weight,
    )
