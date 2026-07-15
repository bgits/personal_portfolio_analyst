from collections.abc import Iterable
from datetime import date

import numpy as np
from scipy.optimize import linprog

from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorAnalysis,
    FactorBand,
    FactorBandStatus,
    FactorConstraintCheck,
    FactorDriver,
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


def analyze_factor_model(
    snapshot_date: date,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
) -> FactorAnalysis:
    negative = [holding.symbol for holding in holdings if holding.market_value < 0]
    if negative:
        return _unavailable(
            "Style-factor analysis is long-only in V1 and cannot silently omit negative-value "
            "positions: " + ", ".join(negative),
            evidence=evidence,
            gate="long_only_scope",
        )
    positive = [holding for holding in holdings if holding.market_value > 0]
    total_value = sum(holding.market_value for holding in positive)
    if total_value <= 0:
        return _unavailable(
            "Factor analysis requires a positive reconciled portfolio value.",
            gate="invalid_portfolio",
        )
    if evidence is None:
        return unavailable_factor_analysis()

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
        return _unavailable(
            "Factor evidence is dated after the holdings snapshot.",
            evidence=evidence,
            coverage=coverage,
            exclusions=exclusions,
            gate="stale_evidence",
        )
    if age_days > 31:
        return _unavailable(
            "Factor evidence is more than 31 calendar days from the holdings snapshot.",
            evidence=evidence,
            coverage=coverage,
            exclusions=exclusions,
            gate="stale_evidence",
        )
    if exclusions:
        return _unavailable(
            "Weighted factor scores require profiles for 100% of positive portfolio value; "
            "missing holdings remain visible below.",
            evidence=evidence,
            coverage=coverage,
            exclusions=exclusions,
            gate="incomplete_coverage",
        )

    exposures: list[FactorExposure] = []
    for band in default_factor_bands():
        drivers = [
            FactorDriver(
                symbol=holding.symbol,
                name=holding.name,
                portfolio_weight=weights[holding.symbol.upper()],
                security_exposure=getattr(profiles[holding.symbol.upper()].exposures, band.key),
                contribution=(
                    weights[holding.symbol.upper()]
                    * getattr(profiles[holding.symbol.upper()].exposures, band.key)
                ),
            )
            for holding in positive
        ]
        score = sum(driver.contribution for driver in drivers)
        exposures.append(
            FactorExposure(
                key=band.key,
                label=band.label,
                direction=band.direction,
                score=score,
                lower_bound=band.lower_bound,
                upper_bound=band.upper_bound,
                status=_status(score, band.lower_bound, band.upper_bound),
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
        )

    return FactorAnalysis(
        available=True,
        gate="ready",
        model_id=evidence.model_id,
        methodology="Weighted security-level style-factor proxy",
        detail=(
            "Scores are weighted, approximately benchmark-centered exposure units. They are "
            "not licensed MSCI Barra data, official z-scores, expected returns, or "
            "factor-risk shares."
        ),
        source_label=evidence.source_label,
        as_of_date=evidence.as_of_date,
        benchmark=evidence.benchmark,
        centering=evidence.centering,
        coverage=coverage,
        profile_count=len(evidence.profiles),
        completion_sleeves=sum(
            profile.profile_kind == "completion_sleeve" for profile in evidence.profiles
        ),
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
        default_policy=default_factor_policy(),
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
    invalid = [band.label for band in bands if band.lower_bound > band.upper_bound]
    if invalid:
        raise ValueError(f"Factor policy has inverted bands: {', '.join(invalid)}")
    allowed_labels = {
        "Illustrative policy bands",
        "Least-change correction",
        "Long-run core and satellite",
    }
    return policy.model_copy(
        update={
            "label": policy.label if policy.label in allowed_labels else "Custom factor guardrails",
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


def optimize_factor_transition(
    snapshot_date: date,
    holdings: list[Holding],
    evidence: FactorModelEvidence | None,
    policy: FactorPolicy,
) -> FactorTransitionResult:
    try:
        policy = _normalized_policy(policy)
    except ValueError as exc:
        return _failure(_safe_failure_policy(policy), str(exc))
    analysis = analyze_factor_model(snapshot_date, holdings, evidence)
    if not analysis.available or evidence is None:
        return _failure(policy, analysis.detail)

    positive = [holding for holding in holdings if holding.market_value > 0]
    unsupported = [holding.symbol for holding in positive if not holding.supported]
    total_value = sum(holding.market_value for holding in positive)
    holding_by_symbol = {holding.symbol.upper(): holding for holding in positive}
    profile_by_symbol = {profile.symbol.upper(): profile for profile in evidence.profiles}
    current_profiles = [profile_by_symbol[holding.symbol.upper()] for holding in positive]
    completion_profiles = [
        profile
        for profile in evidence.profiles
        if profile.profile_kind == "completion_sleeve"
        and profile.symbol.upper() not in holding_by_symbol
    ]
    if not completion_profiles:
        return _failure(
            policy,
            "At least one covered completion sleeve is required",
            fixed_symbols=unsupported,
        )
    if len(positive) > 250 or len(completion_profiles) > 25:
        return _failure(
            policy,
            "Factor transition universe exceeds the governed V1 limits",
            fixed_symbols=unsupported,
        )
    invalid_sleeves = [
        profile.symbol
        for profile in completion_profiles
        if _classification_key(profile.sector) != "diversified core"
        or _classification_key(profile.theme) != "diversified core"
    ]
    if invalid_sleeves:
        return _failure(
            policy,
            "Completion sleeves must be governed diversified-core destinations: "
            + ", ".join(invalid_sleeves),
            fixed_symbols=unsupported,
        )
    profiles = current_profiles + completion_profiles
    count = len(profiles)
    current = np.array(
        [
            holding_by_symbol[profile.symbol.upper()].market_value / total_value
            if profile.symbol.upper() in holding_by_symbol
            else 0.0
            for profile in profiles
        ],
        dtype=float,
    )
    sleeve_indices = [
        index
        for index, profile in enumerate(profiles)
        if profile.profile_kind == "completion_sleeve"
        or (
            (holding := holding_by_symbol.get(profile.symbol.upper())) is not None
            and holding.supported
            and _effective_instrument_kind(profile, holding) in {"fund", "cash"}
        )
    ]
    position_indices = [
        index
        for index, profile in enumerate(profiles)
        if (holding := holding_by_symbol.get(profile.symbol.upper())) is not None
        and holding.supported
        and index not in sleeve_indices
    ]

    variable_bounds: list[tuple[float, float | None]] = []
    for index, profile in enumerate(profiles):
        holding = holding_by_symbol.get(profile.symbol.upper())
        if holding and not holding.supported:
            fixed = holding.market_value / total_value
            variable_bounds.append((fixed, fixed))
        elif index in sleeve_indices:
            variable_bounds.append((0.0, policy.max_completion_sleeve_weight))
        else:
            variable_bounds.append((0.0, policy.max_position_weight))
    bounds = variable_bounds + [(0.0, None) for _ in range(count)]

    constraint_rows: list[np.ndarray] = []
    constraint_limits: list[float] = []

    def add_constraint(weight_coefficients: np.ndarray, limit: float) -> None:
        constraint_rows.append(np.concatenate([weight_coefficients, np.zeros(count)]))
        constraint_limits.append(limit)

    for index in range(count):
        positive_delta = np.zeros(count * 2)
        positive_delta[index] = 1.0
        positive_delta[count + index] = -1.0
        constraint_rows.append(positive_delta)
        constraint_limits.append(current[index])

        negative_delta = np.zeros(count * 2)
        negative_delta[index] = -1.0
        negative_delta[count + index] = -1.0
        constraint_rows.append(negative_delta)
        constraint_limits.append(-current[index])

    turnover_coefficients = np.zeros(count * 2)
    turnover_coefficients[count:] = 1.0
    constraint_rows.append(turnover_coefficients)
    constraint_limits.append(2.0 * policy.turnover_limit)

    for band in policy.factor_bands:
        vector = np.array(
            [getattr(profile.exposures, band.key) for profile in profiles], dtype=float
        )
        add_constraint(vector, band.upper_bound)
        add_constraint(-vector, -band.lower_bound)

    direct_indices = [
        index
        for index, profile in enumerate(profiles)
        if (
            (holding := holding_by_symbol.get(profile.symbol.upper())) is not None
            and holding.supported
            and _effective_instrument_kind(profile, holding) == "equity"
        )
    ]
    for attribute, limit in (
        ("sector", policy.max_sector_weight),
        ("theme", policy.max_theme_weight),
    ):
        groups: dict[str, list[int]] = {}
        for index in direct_indices:
            key = _classification_key(getattr(profiles[index], attribute))
            groups.setdefault(key, []).append(index)
        for indices in groups.values():
            vector = np.zeros(count)
            vector[indices] = 1.0
            add_constraint(vector, limit)

    core_indices = [
        index
        for index, profile in enumerate(profiles)
        if profile.profile_kind == "completion_sleeve"
        or (
            (holding := holding_by_symbol.get(profile.symbol.upper())) is not None
            and holding.supported
            and (
                _classification_key(profile.sector) == "diversified core"
                or _classification_key(profile.theme) == "diversified core"
            )
        )
    ]
    if policy.min_completion_weight > 0 and not core_indices:
        return _failure(
            policy,
            "No profiles are classified as diversified core sleeves",
            fixed_symbols=unsupported,
        )
    core_vector = np.zeros(count)
    core_vector[core_indices] = -1.0
    add_constraint(core_vector, -policy.min_completion_weight)

    objective = np.concatenate([np.zeros(count), np.full(count, 0.5)])
    equality = np.concatenate([np.ones(count), np.zeros(count)]).reshape(1, -1)
    try:
        result = linprog(
            objective,
            A_ub=np.vstack(constraint_rows),
            b_ub=np.array(constraint_limits),
            A_eq=equality,
            b_eq=np.array([1.0]),
            bounds=bounds,
            method="highs",
        )
    except (TypeError, ValueError) as exc:
        return _failure(
            policy,
            f"Factor solver rejected the policy: {exc}",
            fixed_symbols=unsupported,
        )
    if not result.success or result.x is None:
        return _failure(policy, str(result.message), fixed_symbols=unsupported)

    target = np.where(np.abs(result.x[:count]) < 1e-10, 0.0, result.x[:count])
    turnover = 0.5 * float(np.abs(target - current).sum())
    violations: list[str] = []
    if not np.isclose(target.sum(), 1.0, atol=1e-7):
        violations.append("Target weights do not sum to 100%")
    if np.any(target < -1e-8):
        violations.append("Target contains a negative weight")
    if turnover > policy.turnover_limit + 1e-7:
        violations.append("One-way turnover exceeds the policy limit")
    for index, (lower, upper) in enumerate(variable_bounds):
        if target[index] < lower - 1e-7 or (upper is not None and target[index] > upper + 1e-7):
            violations.append(f"{profiles[index].symbol} violates its destination bound")
    target_scores: dict[FactorKey, float] = {}
    for band in policy.factor_bands:
        score = float(
            target
            @ np.array([getattr(profile.exposures, band.key) for profile in profiles], dtype=float)
        )
        target_scores[band.key] = score
        if _status(score, band.lower_bound, band.upper_bound) != "inside_band":
            violations.append(f"{band.label} remains outside its policy band")
    for attribute, limit in (
        ("sector", policy.max_sector_weight),
        ("theme", policy.max_theme_weight),
    ):
        groups: dict[str, float] = {}
        for index in direct_indices:
            key = _classification_key(getattr(profiles[index], attribute))
            groups[key] = groups.get(key, 0.0) + float(target[index])
        for key, weight in groups.items():
            if weight > limit + 1e-7:
                violations.append(f"{attribute.title()} {key} exceeds its cap")
    core_weight = float(target[core_indices].sum()) if core_indices else 0.0
    if core_weight < policy.min_completion_weight - 1e-7:
        violations.append("Diversified core remains below its minimum")
    if violations:
        return _failure(
            policy,
            "Solver returned a target that failed post-solve validation",
            violations,
            unsupported,
        )

    direct_position_weight = max((float(target[index]) for index in position_indices), default=0.0)
    sleeve_weight = max((float(target[index]) for index in sleeve_indices), default=0.0)
    grouped_targets: dict[str, dict[str, float]] = {"sector": {}, "theme": {}}
    for attribute in grouped_targets:
        for index in direct_indices:
            key = _classification_key(getattr(profiles[index], attribute))
            grouped_targets[attribute][key] = grouped_targets[attribute].get(key, 0.0) + float(
                target[index]
            )
    max_sector = max(grouped_targets["sector"].values(), default=0.0)
    max_theme = max(grouped_targets["theme"].values(), default=0.0)
    constraint_checks = [
        FactorConstraintCheck(
            key="direct_security",
            label="Largest direct-security position",
            target_value=direct_position_weight,
            limit=policy.max_position_weight,
            relation="at_most",
            passed=direct_position_weight <= policy.max_position_weight + 1e-7,
        ),
        FactorConstraintCheck(
            key="sleeve",
            label="Largest fund, cash, or completion sleeve",
            target_value=sleeve_weight,
            limit=policy.max_completion_sleeve_weight,
            relation="at_most",
            passed=sleeve_weight <= policy.max_completion_sleeve_weight + 1e-7,
        ),
        FactorConstraintCheck(
            key="sector",
            label="Largest direct-stock sector",
            target_value=max_sector,
            limit=policy.max_sector_weight,
            relation="at_most",
            passed=max_sector <= policy.max_sector_weight + 1e-7,
        ),
        FactorConstraintCheck(
            key="theme",
            label="Largest direct-stock theme",
            target_value=max_theme,
            limit=policy.max_theme_weight,
            relation="at_most",
            passed=max_theme <= policy.max_theme_weight + 1e-7,
        ),
        FactorConstraintCheck(
            key="core",
            label="Diversified-core allocation",
            target_value=core_weight,
            limit=policy.min_completion_weight,
            relation="at_least",
            passed=core_weight >= policy.min_completion_weight - 1e-7,
        ),
        FactorConstraintCheck(
            key="turnover",
            label="One-way turnover",
            target_value=turnover,
            limit=policy.turnover_limit,
            relation="at_most",
            passed=turnover <= policy.turnover_limit + 1e-7,
        ),
    ]

    current_exposures = {item.key: item for item in analysis.exposures}
    targets: list[FactorWeightTarget] = []
    for index, profile in enumerate(profiles):
        change_weight = float(target[index] - current[index])
        change_value = change_weight * total_value
        holding = holding_by_symbol.get(profile.symbol.upper())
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
                current_weight=float(current[index]),
                target_weight=float(target[index]),
                change_weight=change_weight,
                change_value=change_value,
                estimated_gain=estimated_gain,
            )
        )
    targets.sort(key=lambda item: abs(item.change_weight), reverse=True)
    estimated_sales = sum(max(0.0, -target.change_value) for target in targets)
    sales_with_basis = sum(
        max(0.0, -target.change_value)
        for target in targets
        if target.change_value < 0 and target.estimated_gain is not None
    )
    gain_coverage = sales_with_basis / estimated_sales if estimated_sales > 0 else 1.0
    missing_basis_sale = any(
        target.change_value < 0 and target.estimated_gain is None for target in targets
    )
    aggregate_gain = (
        None if missing_basis_sale else sum(target.estimated_gain or 0.0 for target in targets)
    )
    return FactorTransitionResult(
        available=True,
        solver_success=True,
        solver_message=str(result.message),
        policy=policy,
        turnover=turnover,
        estimated_sales=estimated_sales,
        estimated_gain=aggregate_gain,
        gain_estimate_coverage=gain_coverage,
        target_weights=targets,
        exposures=[
            FactorScenarioExposure(
                key=band.key,
                label=band.label,
                current_score=current_exposures[band.key].score,
                target_score=target_scores[band.key],
                lower_bound=band.lower_bound,
                upper_bound=band.upper_bound,
                status=_status(target_scores[band.key], band.lower_bound, band.upper_bound),
            )
            for band in policy.factor_bands
        ],
        constraint_checks=constraint_checks,
        fixed_symbols=unsupported,
    )
