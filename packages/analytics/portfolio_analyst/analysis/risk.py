from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from math import ceil

import numpy as np
from sklearn.covariance import LedoitWolf

from portfolio_analyst.types import (
    Holding,
    RiskAssetExclusion,
    RiskHistoryException,
    RiskMatrix,
    RiskStressScenario,
    SecurityPriceSeries,
)

RISK_MATRIX_DEFAULT_DISPLAY_LIMIT = 20
HISTORICAL_ANNUALIZATION_PERIODS = 252
HISTORICAL_MIN_YEARS = 3
HISTORICAL_MIN_PRICE_OBSERVATIONS = HISTORICAL_ANNUALIZATION_PERIODS * HISTORICAL_MIN_YEARS + 1
HISTORICAL_MAX_ASOF_GAP_DAYS = 7
HISTORICAL_MATERIAL_MIN_PORTFOLIO_WEIGHT = 0.10
HISTORICAL_MATERIAL_MIN_STANDARD_COVERAGE = 0.90
HISTORICAL_MATERIAL_MIN_PRICE_OBSERVATIONS = HISTORICAL_ANNUALIZATION_PERIODS * 5 // 2 + 1
HISTORICAL_MATERIAL_MIN_CORE_RETENTION = 0.85


@dataclass(frozen=True)
class RiskModel:
    symbols: list[str]
    weights: np.ndarray
    volatility: np.ndarray
    correlation: np.ndarray
    covariance: np.ndarray
    risk_contribution: np.ndarray
    weighted_average_correlation: np.ndarray
    portfolio_volatility: float


PriceHistory = tuple[Holding, dict[date, float]]


@dataclass(frozen=True)
class HistoricalRiskResult:
    model: RiskModel | None
    return_observations: np.ndarray | None
    observations: int
    start_date: date | None
    end_date: date | None
    shrinkage: float | None
    exclusions: list[RiskAssetExclusion]
    history_exceptions: list[RiskHistoryException] = field(default_factory=list)
    failure_reason: str | None = None
    shared_dates: tuple[date, ...] = ()
    price_histories: tuple[PriceHistory, ...] = ()


@dataclass(frozen=True)
class CandidateFrontierModel:
    """A frontier-only universe: the modeled holdings plus zero-weight candidate assets."""

    model: RiskModel
    return_observations: np.ndarray
    shrinkage: float
    candidate_symbols: list[str]
    exclusions: list[RiskAssetExclusion]


CANDIDATE_SECURITY_TYPE = "Candidate"


@dataclass(frozen=True)
class HistoricalCoreSelection:
    selected: list[PriceHistory]
    exception_candidates: list[PriceHistory]
    common_dates: set[date]


def _select_historical_core(
    core_eligible: list[PriceHistory],
    exception_candidates: list[PriceHistory],
    min_price_observations: int,
) -> HistoricalCoreSelection:
    """Choose the most valuable qualifying pair, then expand it deterministically."""
    pair_options: list[tuple[float, int, tuple[str, str], int, int, set[date]]] = []
    for left_index, right_index in combinations(range(len(core_eligible)), 2):
        left_holding, left_prices = core_eligible[left_index]
        right_holding, right_prices = core_eligible[right_index]
        shared_dates = set(left_prices).intersection(right_prices)
        if len(shared_dates) < min_price_observations:
            continue
        pair_options.append(
            (
                left_holding.market_value + right_holding.market_value,
                len(shared_dates),
                tuple(sorted((left_holding.symbol, right_holding.symbol))),
                left_index,
                right_index,
                shared_dates,
            )
        )

    if not pair_options:
        return HistoricalCoreSelection(
            selected=[],
            exception_candidates=[*exception_candidates, *core_eligible],
            common_dates=set(),
        )

    pair_options.sort(key=lambda item: (-item[0], -item[1], item[2]))
    _, _, _, left_index, right_index, common_dates = pair_options[0]
    selected_indices = {left_index, right_index}
    selected = [
        candidate for index, candidate in enumerate(core_eligible) if index in selected_indices
    ]
    deferred = list(exception_candidates)
    for index, candidate in enumerate(core_eligible):
        if index in selected_indices:
            continue
        holding, prices = candidate
        proposed_dates = common_dates.intersection(prices)
        if len(proposed_dates) < min_price_observations:
            deferred.append((holding, prices))
            continue
        selected.append(candidate)
        common_dates = proposed_dates
    return HistoricalCoreSelection(
        selected=selected,
        exception_candidates=deferred,
        common_dates=common_dates,
    )


def _fit_historical_covariance(
    selected: list[PriceHistory], common_dates: set[date]
) -> tuple[RiskModel, np.ndarray, list[date], float]:
    selected.sort(key=lambda item: item[0].market_value, reverse=True)
    ordered_dates = sorted(common_dates)
    prices = np.asarray(
        [[price_map[price_date] for _, price_map in selected] for price_date in ordered_dates],
        dtype=float,
    )
    returns = prices[1:] / prices[:-1] - 1.0
    if not np.isfinite(returns).all():
        raise ValueError("Historical adjusted-close returns must be finite")
    estimator = LedoitWolf(store_precision=False).fit(returns)
    covariance = np.asarray(estimator.covariance_, dtype=float)
    covariance *= HISTORICAL_ANNUALIZATION_PERIODS
    model = _build_risk_model([holding for holding, _ in selected], covariance)
    return model, returns, ordered_dates, float(estimator.shrinkage_)


def normalized_security_type(holding: Holding) -> str:
    return holding.security_type.strip().casefold()


def volatility_prior(holding: Holding) -> float:
    security_type = normalized_security_type(holding)
    if security_type == "cash":
        return 0.01
    if security_type == "bond":
        return 0.08
    if security_type == "mutual fund":
        return 0.18
    if security_type == "etf":
        return 0.22
    return 0.40


def build_proxy_risk_model(holdings: list[Holding]) -> RiskModel:
    modeled = [item for item in holdings if item.supported and item.market_value > 0]
    if len(modeled) < 2:
        raise ValueError("At least two supported positive-value holdings are required")
    volatility = np.array([volatility_prior(item) for item in modeled], dtype=float)
    security_types = [normalized_security_type(item) for item in modeled]

    correlation = np.full((len(modeled), len(modeled)), 0.25, dtype=float)
    for left, left_security_type in enumerate(security_types):
        for right, right_security_type in enumerate(security_types):
            if left == right:
                correlation[left, right] = 1.0
            elif "cash" in {left_security_type, right_security_type}:
                correlation[left, right] = 0.0
            elif left_security_type == right_security_type:
                correlation[left, right] = 0.35
    covariance = np.outer(volatility, volatility) * correlation
    return _build_risk_model(modeled, covariance)


def _build_risk_model(modeled: list[Holding], covariance: np.ndarray) -> RiskModel:
    values = np.array([item.market_value for item in modeled], dtype=float)
    weights = values / values.sum()
    covariance = np.asarray(covariance, dtype=float)
    if covariance.shape != (len(modeled), len(modeled)):
        raise ValueError("Covariance dimensions must match the modeled holdings")
    if not np.isfinite(covariance).all():
        raise ValueError("Covariance must contain only finite values")
    covariance = (covariance + covariance.T) / 2.0
    volatility = np.sqrt(np.clip(np.diag(covariance), 0.0, None))
    denominator = np.outer(volatility, volatility)
    correlation = np.divide(
        covariance,
        denominator,
        out=np.zeros_like(covariance),
        where=denominator > 0,
    )
    correlation = np.clip(correlation, -1.0, 1.0)
    np.fill_diagonal(correlation, 1.0)
    variance = float(weights @ covariance @ weights)
    marginal = covariance @ weights
    risk_contribution = weights * marginal / variance if variance > 0 else np.zeros_like(weights)
    weighted_average_correlation = np.zeros_like(weights)
    for index, weight in enumerate(weights):
        other_weight = 1.0 - float(weight)
        if other_weight <= 0:
            continue
        weighted_average_correlation[index] = float(
            (correlation[index] @ weights - weight) / other_weight
        )
    return RiskModel(
        symbols=[item.symbol for item in modeled],
        weights=weights,
        volatility=volatility,
        correlation=correlation,
        covariance=covariance,
        risk_contribution=risk_contribution,
        weighted_average_correlation=weighted_average_correlation,
        portfolio_volatility=float(np.sqrt(max(variance, 0.0))),
    )


def build_historical_risk_model(
    holdings: list[Holding],
    price_series: list[SecurityPriceSeries],
    as_of: date,
    *,
    min_price_observations: int = HISTORICAL_MIN_PRICE_OBSERVATIONS,
    max_asof_gap_days: int = HISTORICAL_MAX_ASOF_GAP_DAYS,
) -> HistoricalRiskResult:
    if min_price_observations < 3:
        raise ValueError("Historical risk requires at least three price observations")
    if len({series.symbol for series in price_series}) != len(price_series):
        raise ValueError("Historical risk price-series symbols must be unique")
    series_by_symbol = {series.symbol: series for series in price_series}
    candidates = sorted(
        (
            item
            for item in holdings
            if item.supported and item.market_value > 0 and normalized_security_type(item) != "cash"
        ),
        key=lambda item: item.market_value,
        reverse=True,
    )
    total_positive_value = sum(item.market_value for item in holdings if item.market_value > 0)
    exclusions = [
        RiskAssetExclusion(
            symbol=item.symbol,
            reason="Cash has no governed end-of-day return-series contract.",
        )
        for item in holdings
        if item.supported and item.market_value > 0 and normalized_security_type(item) == "cash"
    ]
    core_eligible: list[PriceHistory] = []
    exception_candidates: list[PriceHistory] = []
    for holding in candidates:
        series = series_by_symbol.get(holding.symbol)
        if series is None or not series.points:
            exclusions.append(
                RiskAssetExclusion(
                    symbol=holding.symbol,
                    reason="No governed adjusted-close history is available.",
                )
            )
            continue
        prices = {
            point.price_date: point.adjusted_close
            for point in series.points
            if point.price_date <= as_of
        }
        if len(prices) < min_price_observations:
            exception_candidates.append((holding, prices))
            continue
        latest = max(prices)
        if (as_of - latest).days > max_asof_gap_days:
            exclusions.append(
                RiskAssetExclusion(
                    symbol=holding.symbol,
                    reason=(
                        f"Latest adjusted close is {(as_of - latest).days} calendar days "
                        f"before the snapshot; at most {max_asof_gap_days} are allowed."
                    ),
                )
            )
            continue
        core_eligible.append((holding, prices))

    core = _select_historical_core(core_eligible, exception_candidates, min_price_observations)
    selected = core.selected
    exception_candidates = core.exception_candidates
    common_dates = core.common_dates

    if len(selected) < 2:
        exclusions.extend(
            RiskAssetExclusion(
                symbol=holding.symbol,
                reason=(
                    f"{len(prices)} adjusted closes are available, but the asset does not "
                    f"establish the {min_price_observations}-price exact-shared standard. "
                    "A material-history exception is available only after a standard "
                    "three-year core is established."
                ),
            )
            for holding, prices in exception_candidates
        )
        return HistoricalRiskResult(
            model=None,
            return_observations=None,
            observations=0,
            start_date=None,
            end_date=None,
            shrinkage=None,
            exclusions=exclusions,
            failure_reason=(
                "At least two non-cash assets with "
                f"{min_price_observations} exact shared adjusted-close dates are required "
                f"for the {HISTORICAL_MIN_YEARS}-year historical covariance core."
            ),
        )

    core_price_observations = len(common_dates)
    material_min_price_observations = max(
        3,
        min(HISTORICAL_MATERIAL_MIN_PRICE_OBSERVATIONS, min_price_observations),
        ceil(min_price_observations * HISTORICAL_MATERIAL_MIN_STANDARD_COVERAGE),
    )
    material_min_shared_observations = max(
        material_min_price_observations,
        ceil(core_price_observations * HISTORICAL_MATERIAL_MIN_CORE_RETENTION),
    )
    history_exceptions: list[RiskHistoryException] = []
    exception_candidates.sort(key=lambda item: item[0].market_value, reverse=True)
    for holding, prices in exception_candidates:
        portfolio_weight = (
            holding.market_value / total_positive_value if total_positive_value > 0 else 0.0
        )
        failures: list[str] = []
        if portfolio_weight < HISTORICAL_MATERIAL_MIN_PORTFOLIO_WEIGHT:
            failures.append(
                f"portfolio weight {portfolio_weight:.1%} is below the "
                f"{HISTORICAL_MATERIAL_MIN_PORTFOLIO_WEIGHT:.0%} materiality threshold"
            )
        if len(prices) < material_min_price_observations:
            failures.append(
                f"{len(prices)} adjusted closes are below the "
                f"{material_min_price_observations}-price near-history floor"
            )
        proposed_dates = common_dates.intersection(prices)
        if len(proposed_dates) < material_min_shared_observations:
            failures.append(
                f"{len(proposed_dates)} exact shared dates would retain less than "
                f"{HISTORICAL_MATERIAL_MIN_CORE_RETENTION:.0%} of the "
                f"{core_price_observations}-date standard core"
            )
        if failures:
            exclusions.append(
                RiskAssetExclusion(
                    symbol=holding.symbol,
                    reason=(
                        f"{len(prices)} adjusted closes are available against the "
                        f"{min_price_observations}-price exact-shared standard. "
                        "Does not qualify for the "
                        f"material near-history exception: {'; '.join(failures)}."
                    ),
                )
            )
            continue

        selected.append((holding, prices))
        common_dates = proposed_dates
        retained_core_share = len(common_dates) / core_price_observations
        history_exceptions.append(
            RiskHistoryException(
                symbol=holding.symbol,
                reason=(
                    f"Included because it is {portfolio_weight:.1%} of total positive portfolio "
                    f"value, has {len(prices)} adjusted closes against the "
                    f"{min_price_observations}-price "
                    "standard, "
                    f"and retains {retained_core_share:.1%} of the standard core's exact "
                    "shared dates."
                ),
                portfolio_weight=portfolio_weight,
                price_observations=len(prices),
                standard_price_observations=min_price_observations,
                shared_price_observations=len(common_dates),
            )
        )

    model, returns, ordered_dates, shrinkage = _fit_historical_covariance(selected, common_dates)
    return HistoricalRiskResult(
        model=model,
        return_observations=returns,
        observations=len(returns),
        start_date=ordered_dates[1],
        end_date=ordered_dates[-1],
        shrinkage=shrinkage,
        exclusions=exclusions,
        history_exceptions=history_exceptions,
        shared_dates=tuple(ordered_dates),
        price_histories=tuple(selected),
    )


def extend_historical_model_with_candidates(
    historical: HistoricalRiskResult,
    candidate_prices: list[SecurityPriceSeries],
) -> CandidateFrontierModel | None:
    """Refit the frontier covariance over the holdings plus admitted candidate assets.

    Candidates never change the holdings' shared date window: a candidate is admitted only
    when it has an adjusted close on every shared date, and it enters at zero current weight.
    The holdings risk model is left untouched; only frontier scenarios use the wider universe.
    """

    if historical.model is None or not historical.shared_dates or not historical.price_histories:
        return None
    modeled_symbols = set(historical.model.symbols)
    exclusions: list[RiskAssetExclusion] = []
    admitted: list[PriceHistory] = []
    seen: set[str] = set()
    for series in sorted(candidate_prices, key=lambda item: item.symbol):
        symbol = series.symbol.strip().upper()
        if symbol in seen:
            continue
        seen.add(symbol)
        if symbol in modeled_symbols:
            exclusions.append(
                RiskAssetExclusion(
                    symbol=symbol,
                    reason="Already part of the modeled holdings.",
                )
            )
            continue
        prices = {point.price_date: point.adjusted_close for point in series.points}
        missing = [price_date for price_date in historical.shared_dates if price_date not in prices]
        if missing:
            exclusions.append(
                RiskAssetExclusion(
                    symbol=symbol,
                    reason=(
                        f"Missing {len(missing)} of {len(historical.shared_dates)} shared price "
                        f"dates; candidates must cover every date from "
                        f"{historical.shared_dates[0].isoformat()} through "
                        f"{historical.shared_dates[-1].isoformat()}."
                    ),
                )
            )
            continue
        candidate = Holding(
            symbol=symbol,
            name=symbol,
            quantity=0.0,
            price=prices[historical.shared_dates[-1]],
            market_value=0.0,
            security_type=CANDIDATE_SECURITY_TYPE,
            price_as_of=historical.shared_dates[-1],
        )
        admitted.append(
            (candidate, {price_date: prices[price_date] for price_date in historical.shared_dates})
        )
    if not admitted:
        return (
            CandidateFrontierModel(
                model=historical.model,
                return_observations=historical.return_observations,
                shrinkage=historical.shrinkage or 0.0,
                candidate_symbols=[],
                exclusions=exclusions,
            )
            if exclusions
            else None
        )
    selected = [*historical.price_histories, *admitted]
    model, returns, _, shrinkage = _fit_historical_covariance(
        selected,
        set(historical.shared_dates),
    )
    return CandidateFrontierModel(
        model=model,
        return_observations=returns,
        shrinkage=shrinkage,
        candidate_symbols=[holding.symbol for holding, _ in admitted],
        exclusions=exclusions,
    )


def project_risk_matrix(
    model: RiskModel,
    asset_limit: int = RISK_MATRIX_DEFAULT_DISPLAY_LIMIT,
    *,
    include_all: bool = False,
) -> RiskMatrix:
    if asset_limit < 1:
        raise ValueError("Risk matrix asset limit must be positive")
    ordered_indices = np.argsort(-model.weights, kind="stable")
    default_display_indices = ordered_indices[:asset_limit]
    projected_indices = ordered_indices if include_all else default_display_indices
    ordered_correlation = model.correlation[np.ix_(projected_indices, projected_indices)]
    ordered_covariance = model.covariance[np.ix_(projected_indices, projected_indices)]
    return RiskMatrix(
        symbols=[model.symbols[index] for index in projected_indices],
        correlation=ordered_correlation.astype(float).tolist(),
        covariance=ordered_covariance.astype(float).tolist(),
        total_modeled_assets=len(model.symbols),
        default_display_asset_count=len(default_display_indices),
        default_displayed_modeled_value_share=float(model.weights[default_display_indices].sum()),
    )


def build_stress_scenarios(holdings: list[Holding], total_value: float) -> list[RiskStressScenario]:
    if total_value <= 0:
        return []
    modeled_non_cash = sorted(
        (
            item
            for item in holdings
            if item.supported and item.market_value > 0 and normalized_security_type(item) != "cash"
        ),
        key=lambda item: item.market_value,
        reverse=True,
    )
    if not modeled_non_cash:
        return []

    top_group = modeled_non_cash[:3]
    top_group_label = (
        "Top modeled non-cash position down 20%"
        if len(top_group) == 1
        else f"Top {len(top_group)} modeled non-cash positions down 20%"
    )
    scenario_inputs = [
        (
            "largest_position_down_30",
            "Largest modeled non-cash position down 30%",
            -0.30,
            modeled_non_cash[:1],
        ),
        (
            "top_three_down_20",
            top_group_label,
            -0.20,
            top_group,
        ),
        (
            "modeled_non_cash_down_15",
            "All modeled non-cash positions down 15%",
            -0.15,
            modeled_non_cash,
        ),
    ]
    detail = (
        "Instantaneous current-snapshot assumption; not a forecast, probability, "
        "or trade instruction."
    )
    scenarios: list[RiskStressScenario] = []
    for key, label, shock, affected in scenario_inputs:
        affected_value = sum(item.market_value for item in affected)
        value_impact = affected_value * shock
        scenarios.append(
            RiskStressScenario(
                key=key,
                label=label,
                shock=shock,
                affected_symbols=[item.symbol for item in affected],
                affected_weight=affected_value / total_value,
                portfolio_impact=value_impact / total_value,
                value_impact=value_impact,
                ending_value=total_value + value_impact,
                detail=detail,
            )
        )
    return scenarios
