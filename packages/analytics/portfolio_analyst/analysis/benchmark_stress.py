from datetime import date

import numpy as np

from portfolio_analyst.types import (
    BenchmarkStressAnalysis,
    BenchmarkStressExclusion,
    BenchmarkStressHolding,
    Holding,
    SecurityPriceSeries,
)

BENCHMARK_STRESS_DEFAULT_SHOCK = -0.30
BENCHMARK_STRESS_MIN_SHOCK = -0.60
BENCHMARK_STRESS_MAX_SHOCK = -0.01
BENCHMARK_STRESS_MIN_OBSERVATIONS = 126
BENCHMARK_STRESS_MAX_OBSERVATIONS = 252
BENCHMARK_STRESS_MAX_ASOF_GAP_DAYS = 7
BENCHMARK_STRESS_MIN_NON_CASH_COVERAGE = 0.90
BENCHMARK_STRESS_MAX_ABS_BETA = 5.0
BENCHMARK_STRESS_METHODOLOGY = "current_holdings_benchmark_beta_v1"

_LIMITATIONS = [
    (
        "A linear beta sensitivity is a one-step estimate; it does not model the duration, "
        "sequence, recovery, or changing relationships of a market drawdown."
    ),
    (
        "The configured adjusted-close ETF is a total-return proxy, not the exact return of "
        "an index or proof that the benchmark is uniquely appropriate."
    ),
    (
        "Company-specific events, liquidity, taxes, fees, options, leverage changes, and "
        "trading effects are outside this scenario."
    ),
    (
        "Cash and holdings without qualifying beta evidence remain unchanged; missing "
        "capital is never assigned an invented sensitivity."
    ),
]


def _is_cash(holding: Holding) -> bool:
    return holding.security_type.strip().casefold() == "cash"


def _interval_returns(series: SecurityPriceSeries, as_of: date) -> dict[tuple[date, date], float]:
    points = sorted(
        (point for point in series.points if point.price_date <= as_of),
        key=lambda point: point.price_date,
    )
    return {
        (left.price_date, right.price_date): right.adjusted_close / left.adjusted_close - 1.0
        for left, right in zip(points, points[1:], strict=False)
    }


def _unavailable(
    *,
    gate: str,
    detail: str,
    benchmark_symbol: str,
    benchmark_name: str,
    benchmark_provider: str,
    shock: float,
    beta_coverage: float = 0.0,
    modeled_weight: float = 0.0,
    unchanged_weight: float = 1.0,
    cash_weight: float = 0.0,
    minimum_observations: int = 0,
    drivers: list[BenchmarkStressHolding] | None = None,
    exclusions: list[BenchmarkStressExclusion] | None = None,
) -> BenchmarkStressAnalysis:
    return BenchmarkStressAnalysis(
        available=False,
        gate=gate,
        benchmark_symbol=benchmark_symbol,
        benchmark_name=benchmark_name,
        benchmark_provider=benchmark_provider,
        shock=shock,
        methodology=BENCHMARK_STRESS_METHODOLOGY,
        detail=detail,
        beta_coverage=beta_coverage,
        modeled_weight=modeled_weight,
        unchanged_weight=unchanged_weight,
        cash_weight=cash_weight,
        minimum_observations=minimum_observations,
        drivers=drivers or [],
        exclusions=exclusions or [],
        limitations=list(_LIMITATIONS),
    )


def build_benchmark_stress_analysis(
    holdings: list[Holding],
    security_prices: list[SecurityPriceSeries],
    benchmark_prices: SecurityPriceSeries | None,
    snapshot_date: date,
    *,
    benchmark_symbol: str,
    benchmark_name: str,
    benchmark_provider: str,
    shock: float = BENCHMARK_STRESS_DEFAULT_SHOCK,
) -> BenchmarkStressAnalysis:
    if not BENCHMARK_STRESS_MIN_SHOCK <= shock <= BENCHMARK_STRESS_MAX_SHOCK:
        raise ValueError("Benchmark stress shock must be between -60% and -1%")
    positive = [holding for holding in holdings if holding.market_value > 0]
    total_value = sum(holding.market_value for holding in positive)
    if total_value <= 0:
        return _unavailable(
            gate="invalid_portfolio",
            detail="Benchmark stress requires positive current portfolio value.",
            benchmark_symbol=benchmark_symbol,
            benchmark_name=benchmark_name,
            benchmark_provider=benchmark_provider,
            shock=shock,
        )

    cash_value = sum(holding.market_value for holding in positive if _is_cash(holding))
    cash_weight = cash_value / total_value
    non_cash = [holding for holding in positive if not _is_cash(holding)]
    non_cash_value = sum(holding.market_value for holding in non_cash)
    if non_cash_value <= 0:
        return _unavailable(
            gate="no_non_cash",
            detail="Benchmark stress requires positive non-cash capital.",
            benchmark_symbol=benchmark_symbol,
            benchmark_name=benchmark_name,
            benchmark_provider=benchmark_provider,
            shock=shock,
            cash_weight=cash_weight,
        )

    if benchmark_prices is None or not benchmark_prices.points:
        return _unavailable(
            gate="missing_benchmark",
            detail=(
                f"No cached {benchmark_symbol or 'benchmark'} adjusted-close history is "
                "available for this current-holdings stress."
            ),
            benchmark_symbol=benchmark_symbol,
            benchmark_name=benchmark_name,
            benchmark_provider=benchmark_provider,
            shock=shock,
            cash_weight=cash_weight,
        )
    latest_benchmark_date = max(point.price_date for point in benchmark_prices.points)
    benchmark_gap = (snapshot_date - latest_benchmark_date).days
    if benchmark_gap < 0 or benchmark_gap > BENCHMARK_STRESS_MAX_ASOF_GAP_DAYS:
        return _unavailable(
            gate="missing_benchmark",
            detail=(
                f"Cached {benchmark_symbol or 'benchmark'} history is not fresh enough for "
                f"the snapshot; the latest observation is {abs(benchmark_gap)} calendar days "
                f"{'after' if benchmark_gap < 0 else 'before'} it."
            ),
            benchmark_symbol=benchmark_symbol,
            benchmark_name=benchmark_name,
            benchmark_provider=benchmark_provider,
            shock=shock,
            cash_weight=cash_weight,
        )

    benchmark_returns = _interval_returns(benchmark_prices, snapshot_date)
    series_by_symbol: dict[str, SecurityPriceSeries] = {}
    for series in security_prices:
        if series.symbol in series_by_symbol:
            raise ValueError("Benchmark stress security-price symbols must be unique")
        series_by_symbol[series.symbol] = series

    drivers: list[BenchmarkStressHolding] = []
    exclusions: list[BenchmarkStressExclusion] = []
    covered_value = 0.0
    for holding in non_cash:
        portfolio_weight = holding.market_value / total_value
        if not holding.supported:
            exclusions.append(
                BenchmarkStressExclusion(
                    symbol=holding.symbol,
                    name=holding.name,
                    portfolio_weight=portfolio_weight,
                    reason=(
                        holding.exclusion_reason or "The holding is outside supported analytics."
                    ),
                )
            )
            continue
        series = series_by_symbol.get(holding.symbol)
        if series is None or not series.points:
            exclusions.append(
                BenchmarkStressExclusion(
                    symbol=holding.symbol,
                    name=holding.name,
                    portfolio_weight=portfolio_weight,
                    reason="No governed adjusted-close history is available.",
                )
            )
            continue
        latest_security_date = max(point.price_date for point in series.points)
        security_gap = (snapshot_date - latest_security_date).days
        if security_gap < 0 or security_gap > BENCHMARK_STRESS_MAX_ASOF_GAP_DAYS:
            exclusions.append(
                BenchmarkStressExclusion(
                    symbol=holding.symbol,
                    name=holding.name,
                    portfolio_weight=portfolio_weight,
                    reason="Adjusted-close history is not fresh enough for the snapshot.",
                )
            )
            continue
        security_returns = _interval_returns(series, snapshot_date)
        intervals = sorted(set(security_returns).intersection(benchmark_returns))[
            -BENCHMARK_STRESS_MAX_OBSERVATIONS:
        ]
        if len(intervals) < BENCHMARK_STRESS_MIN_OBSERVATIONS:
            exclusions.append(
                BenchmarkStressExclusion(
                    symbol=holding.symbol,
                    name=holding.name,
                    portfolio_weight=portfolio_weight,
                    reason=(
                        f"Only {len(intervals)} exact benchmark return intervals are available; "
                        f"{BENCHMARK_STRESS_MIN_OBSERVATIONS} are required."
                    ),
                )
            )
            continue

        security_values = np.asarray([security_returns[item] for item in intervals], dtype=float)
        benchmark_values = np.asarray([benchmark_returns[item] for item in intervals], dtype=float)
        design = np.column_stack((np.ones(len(intervals)), benchmark_values))
        if (
            not np.isfinite(security_values).all()
            or not np.isfinite(benchmark_values).all()
            or np.linalg.matrix_rank(design) != 2
            or float(np.var(benchmark_values)) <= 1e-16
        ):
            exclusions.append(
                BenchmarkStressExclusion(
                    symbol=holding.symbol,
                    name=holding.name,
                    portfolio_weight=portfolio_weight,
                    reason="Aligned returns do not support a stable benchmark regression.",
                )
            )
            continue
        coefficients, _, _, _ = np.linalg.lstsq(design, security_values, rcond=None)
        beta = float(coefficients[1])
        if not np.isfinite(beta) or abs(beta) > BENCHMARK_STRESS_MAX_ABS_BETA:
            exclusions.append(
                BenchmarkStressExclusion(
                    symbol=holding.symbol,
                    name=holding.name,
                    portfolio_weight=portfolio_weight,
                    reason="Estimated beta is non-finite or outside the governed -5 to 5 range.",
                )
            )
            continue

        raw_return = beta * shock
        estimated_return = max(-1.0, raw_return)
        value_impact = holding.market_value * estimated_return
        drivers.append(
            BenchmarkStressHolding(
                symbol=holding.symbol,
                name=holding.name,
                market_value=holding.market_value,
                portfolio_weight=portfolio_weight,
                beta=beta,
                estimated_return=estimated_return,
                value_impact=value_impact,
                portfolio_impact=value_impact / total_value,
                observations=len(intervals),
                observation_start_date=intervals[0][0],
                observation_end_date=intervals[-1][1],
                loss_floor_applied=raw_return < -1.0,
            )
        )
        covered_value += holding.market_value

    drivers.sort(key=lambda item: (item.value_impact, item.symbol))
    exclusions.sort(key=lambda item: (-item.portfolio_weight, item.symbol))
    beta_coverage = min(1.0, max(0.0, covered_value / non_cash_value))
    modeled_weight = min(1.0, max(0.0, covered_value / total_value))
    unchanged_weight = min(1.0, max(0.0, 1.0 - modeled_weight))
    minimum_observations = min((item.observations for item in drivers), default=0)
    if beta_coverage + 1e-12 < BENCHMARK_STRESS_MIN_NON_CASH_COVERAGE:
        return _unavailable(
            gate="insufficient_coverage",
            detail=(
                f"Qualifying beta evidence covers {beta_coverage:.0%} of positive non-cash "
                f"capital; at least {BENCHMARK_STRESS_MIN_NON_CASH_COVERAGE:.0%} is required."
            ),
            benchmark_symbol=benchmark_symbol,
            benchmark_name=benchmark_name,
            benchmark_provider=benchmark_provider,
            shock=shock,
            beta_coverage=beta_coverage,
            modeled_weight=modeled_weight,
            unchanged_weight=unchanged_weight,
            cash_weight=cash_weight,
            minimum_observations=minimum_observations,
            drivers=drivers,
            exclusions=exclusions,
        )

    value_impact = sum(item.value_impact for item in drivers)
    portfolio_impact = value_impact / total_value
    portfolio_beta = sum(item.market_value * item.beta for item in drivers) / total_value
    gate = "ready" if beta_coverage >= 1.0 - 1e-12 else "partial_coverage"
    detail = (
        f"Current positive non-cash value has {beta_coverage:.0%} qualifying historical "
        f"sensitivity coverage across {len(drivers)} holding"
        f"{'s' if len(drivers) != 1 else ''}."
    )
    return BenchmarkStressAnalysis(
        available=True,
        gate=gate,
        benchmark_symbol=benchmark_symbol,
        benchmark_name=benchmark_name,
        benchmark_provider=benchmark_provider,
        shock=shock,
        methodology=BENCHMARK_STRESS_METHODOLOGY,
        detail=detail,
        beta_coverage=beta_coverage,
        modeled_weight=modeled_weight,
        unchanged_weight=unchanged_weight,
        cash_weight=cash_weight,
        portfolio_beta=portfolio_beta,
        portfolio_impact=portfolio_impact,
        relative_impact=portfolio_impact - shock,
        value_impact=value_impact,
        ending_value=max(0.0, total_value + value_impact),
        minimum_observations=minimum_observations,
        drivers=drivers,
        exclusions=exclusions,
        limitations=list(_LIMITATIONS),
    )
