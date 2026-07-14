from bisect import bisect_right
from datetime import date
from math import isfinite

from portfolio_analyst.types import (
    BenchmarkPricePoint,
    BenchmarkReturnPoint,
    BenchmarkSeries,
    DailyReturnSeries,
)


def unavailable_benchmark(
    symbol: str,
    name: str,
    provider: str,
    detail: str,
) -> BenchmarkSeries:
    return BenchmarkSeries(
        available=False,
        symbol=symbol,
        name=name,
        provider=provider,
        methodology="Unavailable",
        detail=detail,
    )


def align_benchmark_prices(
    portfolio: DailyReturnSeries,
    prices: list[BenchmarkPricePoint],
    *,
    symbol: str,
    name: str,
    provider: str,
    max_asof_gap_days: int = 4,
) -> BenchmarkSeries:
    if not portfolio.available or not portfolio.points:
        return unavailable_benchmark(
            symbol,
            name,
            provider,
            "A complete reviewed daily portfolio series is required for benchmark alignment.",
        )

    ordered_prices = sorted(prices, key=lambda point: point.price_date)
    if (
        not ordered_prices
        or len({point.price_date for point in ordered_prices}) != len(ordered_prices)
        or any(
            not isfinite(point.adjusted_close) or point.adjusted_close <= 0
            for point in ordered_prices
        )
    ):
        return unavailable_benchmark(
            symbol,
            name,
            provider,
            "Cached benchmark prices are missing, duplicated, or invalid.",
        )

    ordered_portfolio = sorted(portfolio.points, key=lambda point: point.valuation_date)
    if len({point.valuation_date for point in ordered_portfolio}) != len(ordered_portfolio):
        return unavailable_benchmark(
            symbol,
            name,
            provider,
            "Portfolio valuation dates are duplicated and cannot be aligned safely.",
        )

    price_dates = [point.price_date for point in ordered_prices]
    aligned: list[tuple[date, BenchmarkPricePoint]] = []
    for portfolio_point in ordered_portfolio:
        price_index = bisect_right(price_dates, portfolio_point.valuation_date) - 1
        if price_index < 0:
            return unavailable_benchmark(
                symbol,
                name,
                provider,
                "Benchmark coverage does not begin before the portfolio return series.",
            )
        price = ordered_prices[price_index]
        asof_gap = (portfolio_point.valuation_date - price.price_date).days
        if asof_gap > max_asof_gap_days:
            return unavailable_benchmark(
                symbol,
                name,
                provider,
                (
                    "Benchmark coverage contains an as-of gap greater than "
                    f"{max_asof_gap_days} calendar days."
                ),
            )
        aligned.append((portfolio_point.valuation_date, price))

    points: list[BenchmarkReturnPoint] = []
    cumulative = 1.0
    previous_close: float | None = None
    for valuation_date, price in aligned:
        daily_return = None
        if previous_close is not None:
            daily_return = price.adjusted_close / previous_close - 1.0
            if not isfinite(daily_return) or daily_return <= -1.0:
                return unavailable_benchmark(
                    symbol,
                    name,
                    provider,
                    "Aligned benchmark returns contain an invalid observation.",
                )
            cumulative *= 1.0 + daily_return
        points.append(
            BenchmarkReturnPoint(
                valuation_date=valuation_date,
                price_as_of=price.price_date,
                daily_return=daily_return,
                cumulative_return=cumulative - 1.0,
            )
        )
        previous_close = price.adjusted_close

    return BenchmarkSeries(
        available=True,
        symbol=symbol,
        name=name,
        provider=provider,
        methodology="Tiingo adjusted-close total-return proxy",
        detail=(
            f"{name} ({symbol}) uses dividend- and split-adjusted closes from {provider}. "
            "Prices are aligned backward to each portfolio valuation date with no "
            f"look-ahead and a {max_asof_gap_days}-calendar-day staleness ceiling."
        ),
        observations=len(points),
        return_observations=max(len(points) - 1, 0),
        start_date=points[0].valuation_date,
        end_date=points[-1].valuation_date,
        points=points,
    )
