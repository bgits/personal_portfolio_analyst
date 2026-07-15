from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
from math import isfinite, log, prod, sqrt

import numpy as np

from portfolio_analyst.types import FactorEvidenceTier, FactorKey

DIRECT_PRICE_FACTOR_KEYS: tuple[FactorKey, ...] = (
    "beta",
    "momentum",
    "residual_volatility",
    "liquidity",
    "dividend_yield",
)
RETURNS_BASED_FACTOR_KEYS: tuple[FactorKey, ...] = (
    "beta",
    "size",
    "momentum",
    "residual_volatility",
    "value",
    "quality",
)
RETURNS_BASED_MAX_STALENESS_DAYS = 62


@dataclass(frozen=True)
class MarketObservation:
    observation_date: date
    close: float
    adjusted_close: float
    volume: float
    dividend_cash: float = 0.0
    split_factor: float = 1.0

    def __post_init__(self) -> None:
        values = (
            self.close,
            self.adjusted_close,
            self.volume,
            self.dividend_cash,
            self.split_factor,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("Market observations require finite numeric values")
        if self.close <= 0 or self.adjusted_close <= 0:
            raise ValueError("Market observations require positive closes")
        if self.volume < 0 or self.dividend_cash < 0 or self.split_factor <= 0:
            raise ValueError("Market observations contain an invalid volume or action")


@dataclass(frozen=True)
class PublicFactorObservation:
    observation_date: date
    market_excess: float
    size: float
    value: float
    profitability: float
    investment: float
    risk_free: float
    momentum: float

    def __post_init__(self) -> None:
        values = (
            self.market_excess,
            self.size,
            self.value,
            self.profitability,
            self.investment,
            self.risk_free,
            self.momentum,
        )
        if not all(isfinite(value) for value in values):
            raise ValueError("Public factor observations require finite values")


@dataclass(frozen=True)
class RawFactorSignal:
    key: FactorKey
    value: float
    tier: FactorEvidenceTier
    source_label: str
    source_version: str
    as_of_date: date
    observation_start_date: date
    observation_end_date: date
    observation_count: int
    formula_version: str

    def __post_init__(self) -> None:
        if self.tier not in {"direct_characteristic", "returns_based"}:
            raise ValueError("Raw public-source signals require an acquired evidence tier")
        if not isfinite(self.value):
            raise ValueError("Raw public-source factor signals require a finite value")
        if self.observation_count < 1:
            raise ValueError("Raw public-source factor signals require observations")
        if self.observation_end_date < self.observation_start_date:
            raise ValueError("Raw public-source factor signal dates are inverted")
        if self.observation_end_date > self.as_of_date:
            raise ValueError("Raw public-source factor signals cannot look forward")


@dataclass(frozen=True)
class NormalizedFactorSignal(RawFactorSignal):
    raw_value: float


@dataclass(frozen=True)
class UnavailableFactorSignal:
    key: FactorKey
    source_label: str
    source_version: str
    formula_version: str
    reason_code: str
    reason: str
    as_of_date: date | None = None
    observation_start_date: date | None = None
    observation_end_date: date | None = None
    observation_count: int = 0
    minimum_observation_count: int | None = None


def unavailable_factor_signals(
    keys: tuple[FactorKey, ...] | list[FactorKey],
    *,
    source_label: str,
    source_version: str,
    formula_version: str,
    reason_code: str,
    reason: str,
) -> dict[FactorKey, UnavailableFactorSignal]:
    return {
        key: UnavailableFactorSignal(
            key=key,
            source_label=source_label,
            source_version=source_version,
            formula_version=formula_version,
            reason_code=reason_code,
            reason=reason,
        )
        for key in keys
    }


def _market_points(
    points: list[MarketObservation],
    as_of_date: date,
) -> list[MarketObservation]:
    selected = sorted(
        (point for point in points if point.observation_date <= as_of_date),
        key=lambda point: point.observation_date,
    )
    dates = [point.observation_date for point in selected]
    if len(dates) != len(set(dates)):
        raise ValueError("Market observations cannot contain duplicate dates")
    return selected


def _adjusted_returns(
    points: list[MarketObservation],
) -> dict[tuple[date, date], float]:
    return {
        (previous.observation_date, current.observation_date): (
            current.adjusted_close / previous.adjusted_close - 1.0
        )
        for previous, current in zip(points, points[1:], strict=False)
    }


def _raw_signal(
    key: FactorKey,
    value: float,
    *,
    tier: FactorEvidenceTier,
    source_label: str,
    source_version: str,
    as_of_date: date,
    observation_start_date: date,
    observation_end_date: date,
    observation_count: int,
    formula_version: str,
) -> RawFactorSignal:
    return RawFactorSignal(
        key=key,
        value=float(value),
        tier=tier,
        source_label=source_label,
        source_version=source_version,
        as_of_date=as_of_date,
        observation_start_date=observation_start_date,
        observation_end_date=observation_end_date,
        observation_count=observation_count,
        formula_version=formula_version,
    )


def calculate_direct_price_signals(
    security_points: list[MarketObservation],
    benchmark_points: list[MarketObservation],
    as_of_date: date,
    *,
    source_label: str,
    source_version: str,
    max_staleness_days: int = 4,
) -> tuple[dict[FactorKey, RawFactorSignal], dict[FactorKey, UnavailableFactorSignal]]:
    """Calculate only characteristics that the normalized EOD fields directly support."""

    if max_staleness_days < 0:
        raise ValueError("Market-data staleness cannot be negative")
    security = _market_points(security_points, as_of_date)
    benchmark = _market_points(benchmark_points, as_of_date)
    formula_base = "tiingo_price_characteristic_v1"
    unavailable = unavailable_factor_signals(
        list(DIRECT_PRICE_FACTOR_KEYS),
        source_label=source_label,
        source_version=source_version,
        formula_version=formula_base,
        reason_code="insufficient_price_history",
        reason="The security does not have enough validated daily price evidence.",
    )
    if not security:
        return {}, unavailable
    if (as_of_date - security[-1].observation_date).days > max_staleness_days:
        return (
            {},
            unavailable_factor_signals(
                list(DIRECT_PRICE_FACTOR_KEYS),
                source_label=source_label,
                source_version=source_version,
                formula_version=formula_base,
                reason_code="stale_price_history",
                reason="The latest validated security observation is too stale for the snapshot.",
            ),
        )

    signals: dict[FactorKey, RawFactorSignal] = {}

    security_returns = _adjusted_returns(security)
    benchmark_stale = (
        not benchmark or (as_of_date - benchmark[-1].observation_date).days > max_staleness_days
    )
    if benchmark_stale:
        unavailable.update(
            unavailable_factor_signals(
                ["beta", "residual_volatility"],
                source_label=source_label,
                source_version=source_version,
                formula_version="tiingo_spy_regression_v1",
                reason_code="benchmark_history_unavailable",
                reason="SPY does not have fresh validated observations for aligned regression.",
            )
        )
    else:
        benchmark_returns = _adjusted_returns(benchmark)
        intervals = sorted(set(security_returns).intersection(benchmark_returns))[-252:]
        if len(intervals) >= 126:
            security_values = np.asarray(
                [security_returns[interval] for interval in intervals], dtype=float
            )
            benchmark_values = np.asarray(
                [benchmark_returns[interval] for interval in intervals], dtype=float
            )
            design = np.column_stack((np.ones(len(intervals)), benchmark_values))
            if np.linalg.matrix_rank(design) == 2 and float(np.var(benchmark_values)) > 1e-16:
                coefficients, _, _, _ = np.linalg.lstsq(design, security_values, rcond=None)
                residuals = security_values - design @ coefficients
                beta = float(coefficients[1])
                residual_volatility = float(np.std(residuals, ddof=1) * sqrt(252))
                start_date = intervals[0][0]
                end_date = intervals[-1][1]
                signals["beta"] = _raw_signal(
                    "beta",
                    beta,
                    tier="direct_characteristic",
                    source_label=source_label,
                    source_version=source_version,
                    as_of_date=end_date,
                    observation_start_date=start_date,
                    observation_end_date=end_date,
                    observation_count=len(intervals),
                    formula_version="tiingo_spy_beta_v1",
                )
                signals["residual_volatility"] = _raw_signal(
                    "residual_volatility",
                    residual_volatility,
                    tier="direct_characteristic",
                    source_label=source_label,
                    source_version=source_version,
                    as_of_date=end_date,
                    observation_start_date=start_date,
                    observation_end_date=end_date,
                    observation_count=len(intervals),
                    formula_version="tiingo_spy_residual_volatility_v1",
                )
                unavailable.pop("beta", None)
                unavailable.pop("residual_volatility", None)
            else:
                unavailable.update(
                    unavailable_factor_signals(
                        ["beta", "residual_volatility"],
                        source_label=source_label,
                        source_version=source_version,
                        formula_version="tiingo_spy_regression_v1",
                        reason_code="degenerate_benchmark_history",
                        reason="Aligned SPY observations do not support a stable regression.",
                    )
                )

    if len(security) >= 253:
        start = security[-253]
        end = security[-22]
        momentum = log(end.adjusted_close / start.adjusted_close)
        signals["momentum"] = _raw_signal(
            "momentum",
            momentum,
            tier="direct_characteristic",
            source_label=source_label,
            source_version=source_version,
            as_of_date=security[-1].observation_date,
            observation_start_date=start.observation_date,
            observation_end_date=end.observation_date,
            observation_count=253,
            formula_version="tiingo_momentum_12_1_v1",
        )
        unavailable.pop("momentum", None)

    liquidity_window = security[-63:]
    dollar_volumes = [
        point.close * point.volume
        for point in liquidity_window
        if point.volume > 0 and point.close * point.volume > 0
    ]
    if len(dollar_volumes) >= 40:
        signals["liquidity"] = _raw_signal(
            "liquidity",
            log(float(np.median(np.asarray(dollar_volumes, dtype=float)))),
            tier="direct_characteristic",
            source_label=source_label,
            source_version=source_version,
            as_of_date=security[-1].observation_date,
            observation_start_date=liquidity_window[0].observation_date,
            observation_end_date=liquidity_window[-1].observation_date,
            observation_count=len(dollar_volumes),
            formula_version="tiingo_median_dollar_volume_63_v1",
        )
        unavailable.pop("liquidity", None)
    else:
        liquidity_start = liquidity_window[0].observation_date if liquidity_window else None
        liquidity_end = liquidity_window[-1].observation_date if liquidity_window else None
        unavailable["liquidity"] = UnavailableFactorSignal(
            key="liquidity",
            source_label=source_label,
            source_version=source_version,
            formula_version="tiingo_median_dollar_volume_63_v1",
            reason_code="insufficient_volume_history",
            reason=(
                f"Observed {len(dollar_volumes)} of the 40 required positive-volume "
                "observations in the latest available 63-observation window."
            ),
            as_of_date=security[-1].observation_date,
            observation_start_date=liquidity_start,
            observation_end_date=liquidity_end,
            observation_count=len(dollar_volumes),
            minimum_observation_count=40,
        )

    dividend_start = as_of_date - timedelta(days=365)
    if security[0].observation_date <= dividend_start:
        window = [point for point in security if point.observation_date >= dividend_start]
        adjusted_distributions = 0.0
        for index, point in enumerate(window):
            if point.dividend_cash <= 0:
                continue
            later_split_factor = prod(item.split_factor for item in window[index + 1 :])
            adjusted_distributions += point.dividend_cash / later_split_factor
        signals["dividend_yield"] = _raw_signal(
            "dividend_yield",
            adjusted_distributions / security[-1].close,
            tier="direct_characteristic",
            source_label=source_label,
            source_version=source_version,
            as_of_date=security[-1].observation_date,
            observation_start_date=dividend_start,
            observation_end_date=security[-1].observation_date,
            observation_count=len(window),
            formula_version="tiingo_split_adjusted_dividend_yield_365_v1",
        )
        unavailable.pop("dividend_yield", None)

    return signals, unavailable


def calculate_returns_based_signals(
    security_points: list[MarketObservation],
    factor_points: list[PublicFactorObservation],
    as_of_date: date,
    *,
    source_label: str,
    source_version: str,
    minimum_observations: int = 252,
    maximum_observations: int = 504,
    max_staleness_days: int = RETURNS_BASED_MAX_STALENESS_DAYS,
) -> tuple[dict[FactorKey, RawFactorSignal], dict[FactorKey, UnavailableFactorSignal]]:
    """Regress identical daily intervals against FF5 plus momentum without relabeling CMA."""

    if minimum_observations < 8 or maximum_observations < minimum_observations:
        raise ValueError("Return-loading observation gates are invalid")
    if max_staleness_days < 0:
        raise ValueError("Return-loading staleness cannot be negative")
    security = _market_points(security_points, as_of_date)
    factors = sorted(
        (point for point in factor_points if point.observation_date <= as_of_date),
        key=lambda point: point.observation_date,
    )
    factor_dates = [point.observation_date for point in factors]
    if len(factor_dates) != len(set(factor_dates)):
        raise ValueError("Public factor observations cannot contain duplicate dates")

    formula_version = "ff5_momentum_ols_v1"
    unavailable = unavailable_factor_signals(
        list(RETURNS_BASED_FACTOR_KEYS),
        source_label=source_label,
        source_version=source_version,
        formula_version=formula_version,
        reason_code="insufficient_aligned_returns",
        reason=(
            f"At least {minimum_observations} identical daily security and factor intervals "
            "are required for a returns-based loading."
        ),
    )
    if len(security) < minimum_observations + 1 or len(factors) < minimum_observations:
        return {}, unavailable

    factor_by_date = {point.observation_date: point for point in factors}
    previous_factor_date = {
        current.observation_date: previous.observation_date
        for previous, current in zip(factors, factors[1:], strict=False)
    }
    aligned: list[tuple[date, date, float, PublicFactorObservation]] = []
    for previous, current in zip(security, security[1:], strict=False):
        factor = factor_by_date.get(current.observation_date)
        if factor is None or previous_factor_date.get(current.observation_date) != (
            previous.observation_date
        ):
            continue
        security_return = current.adjusted_close / previous.adjusted_close - 1.0
        aligned.append(
            (previous.observation_date, current.observation_date, security_return, factor)
        )
    aligned = aligned[-maximum_observations:]
    if len(aligned) < minimum_observations:
        return {}, unavailable
    if (as_of_date - aligned[-1][1]).days > max_staleness_days:
        return (
            {},
            unavailable_factor_signals(
                list(RETURNS_BASED_FACTOR_KEYS),
                source_label=source_label,
                source_version=source_version,
                formula_version=formula_version,
                reason_code="stale_factor_return_history",
                reason=(
                    "The latest aligned security and public-factor return is more than "
                    f"{max_staleness_days} calendar days before the portfolio snapshot."
                ),
            ),
        )

    response = np.asarray(
        [security_return - factor.risk_free for _, _, security_return, factor in aligned],
        dtype=float,
    )
    design = np.asarray(
        [
            [
                1.0,
                factor.market_excess,
                factor.size,
                factor.value,
                factor.profitability,
                factor.investment,
                factor.momentum,
            ]
            for _, _, _, factor in aligned
        ],
        dtype=float,
    )
    if np.linalg.matrix_rank(design) != design.shape[1]:
        return (
            {},
            unavailable_factor_signals(
                list(RETURNS_BASED_FACTOR_KEYS),
                source_label=source_label,
                source_version=source_version,
                formula_version=formula_version,
                reason_code="singular_factor_regression",
                reason="The aligned public factor design is not full rank.",
            ),
        )

    coefficients, _, _, _ = np.linalg.lstsq(design, response, rcond=None)
    residuals = response - design @ coefficients
    values: dict[FactorKey, float] = {
        "beta": float(coefficients[1]),
        "size": float(-coefficients[2]),
        "value": float(coefficients[3]),
        "quality": float(coefficients[4]),
        "momentum": float(coefficients[6]),
        "residual_volatility": float(np.std(residuals, ddof=1) * sqrt(252)),
    }
    start_date = aligned[0][0]
    end_date = aligned[-1][1]
    signals = {
        key: _raw_signal(
            key,
            value,
            tier="returns_based",
            source_label=source_label,
            source_version=source_version,
            as_of_date=end_date,
            observation_start_date=start_date,
            observation_end_date=end_date,
            observation_count=len(aligned),
            formula_version=formula_version,
        )
        for key, value in values.items()
    }
    return signals, {}


def normalize_portfolio_signals(
    signals_by_symbol: dict[str, dict[FactorKey, RawFactorSignal]],
    *,
    minimum_cross_section: int = 5,
) -> dict[str, dict[FactorKey, NormalizedFactorSignal | UnavailableFactorSignal]]:
    """Robustly normalize like-with-like signals inside the current portfolio only."""

    if minimum_cross_section < 2:
        raise ValueError("Portfolio normalization requires at least two observations")
    output: dict[str, dict[FactorKey, NormalizedFactorSignal | UnavailableFactorSignal]] = {
        symbol: {} for symbol in signals_by_symbol
    }
    grouped: dict[
        tuple[FactorKey, FactorEvidenceTier, str, str, str],
        list[tuple[str, RawFactorSignal]],
    ] = {}
    for symbol, signals in signals_by_symbol.items():
        for signal in signals.values():
            group_key = (
                signal.key,
                signal.tier,
                signal.source_label,
                signal.source_version,
                signal.formula_version,
            )
            grouped.setdefault(group_key, []).append((symbol, signal))

    for entries in grouped.values():
        if len(entries) < minimum_cross_section:
            for symbol, signal in entries:
                output[symbol][signal.key] = UnavailableFactorSignal(
                    key=signal.key,
                    source_label=signal.source_label,
                    source_version=signal.source_version,
                    formula_version=f"{signal.formula_version}_portfolio_z_v1",
                    reason_code="insufficient_normalization_cross_section",
                    reason=(
                        "At least five comparable covered holdings are required for a "
                        "portfolio-relative normalized score."
                    ),
                )
            continue

        raw = np.asarray([signal.value for _, signal in entries], dtype=float)
        normalized_input = raw.copy()
        if len(entries) >= 20:
            lower, upper = np.quantile(raw, [0.05, 0.95])
            normalized_input = np.clip(raw, lower, upper)
        median = float(np.median(normalized_input))
        mad = float(np.median(np.abs(normalized_input - median)))
        scale = 1.4826 * mad
        if scale <= 1e-12:
            scale = float(np.std(normalized_input, ddof=1))
        if scale <= 1e-12 or not isfinite(scale):
            for symbol, signal in entries:
                output[symbol][signal.key] = UnavailableFactorSignal(
                    key=signal.key,
                    source_label=signal.source_label,
                    source_version=signal.source_version,
                    formula_version=f"{signal.formula_version}_portfolio_z_v1",
                    reason_code="degenerate_normalization_cross_section",
                    reason="Comparable holdings do not vary enough to calculate a stable score.",
                )
            continue

        scores = np.clip((normalized_input - median) / scale, -3.0, 3.0)
        for (symbol, signal), score in zip(entries, scores, strict=True):
            output[symbol][signal.key] = NormalizedFactorSignal(
                **replace(
                    signal,
                    value=float(score),
                    formula_version=f"{signal.formula_version}_portfolio_z_v1",
                ).__dict__,
                raw_value=signal.value,
            )
    return output
