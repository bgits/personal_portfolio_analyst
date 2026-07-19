from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from math import isclose, isfinite, sqrt
from statistics import stdev

from portfolio_analyst.analysis.return_conventions import TRADING_PERIODS_PER_YEAR
from portfolio_analyst.types import (
    DailyReturnPoint,
    DailyReturnSeries,
    SecurityPriceSeries,
)


@dataclass(frozen=True)
class HypotheticalPortfolioPath:
    daily_returns: DailyReturnSeries
    ending_values: dict[str, float]
    ending_quantities: dict[str, float]


def _quarter(value: date) -> tuple[int, int]:
    return value.year, (value.month - 1) // 3 + 1


def build_quarterly_rebalanced_hypothetical_portfolio(
    prices: list[SecurityPriceSeries],
    initial_weights: dict[str, float],
    *,
    initial_value: float,
) -> HypotheticalPortfolioPath:
    """Build a deterministic ex-post model portfolio from one exact price matrix."""

    if not isfinite(initial_value) or initial_value <= 0:
        raise ValueError("Hypothetical portfolio initial value must be positive and finite")
    if not initial_weights or any(
        not symbol or not isfinite(weight) or weight <= 0
        for symbol, weight in initial_weights.items()
    ):
        raise ValueError("Hypothetical portfolio weights must be positive and finite")
    if not isclose(sum(initial_weights.values()), 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError("Hypothetical portfolio weights must sum to one")

    by_symbol = {series.symbol: series for series in prices}
    if len(by_symbol) != len(prices) or set(by_symbol) != set(initial_weights):
        raise ValueError("Hypothetical portfolio prices must match the fixed symbol manifest")
    ordered_symbols = list(initial_weights)
    date_axis = [point.price_date for point in by_symbol[ordered_symbols[0]].points]
    if len(date_axis) < 2 or len(date_axis) != len(set(date_axis)):
        raise ValueError("Hypothetical portfolio requires unique ordered price dates")
    if date_axis != sorted(date_axis):
        raise ValueError("Hypothetical portfolio price dates must be chronological")
    for series in by_symbol.values():
        if [point.price_date for point in series.points] != date_axis:
            raise ValueError("Hypothetical portfolio requires one exact shared price matrix")

    closes = {
        symbol: [point.adjusted_close for point in by_symbol[symbol].points]
        for symbol in ordered_symbols
    }
    shares = {
        symbol: initial_value * initial_weights[symbol] / closes[symbol][0]
        for symbol in ordered_symbols
    }
    values: list[float] = []
    previous_quarter = _quarter(date_axis[0])
    for index, price_date in enumerate(date_axis):
        asset_values = {
            symbol: shares[symbol] * closes[symbol][index] for symbol in ordered_symbols
        }
        portfolio_value = sum(asset_values.values())
        if not isfinite(portfolio_value) or portfolio_value <= 0:
            raise ValueError("Hypothetical portfolio produced an invalid account value")
        values.append(portfolio_value)

        current_quarter = _quarter(price_date)
        if index > 0 and current_quarter != previous_quarter:
            shares = {
                symbol: portfolio_value * initial_weights[symbol] / closes[symbol][index]
                for symbol in ordered_symbols
            }
        previous_quarter = current_quarter

    cumulative_wealth = 1.0
    peak_wealth = 1.0
    max_drawdown = 0.0
    daily_values: list[float] = []
    points: list[DailyReturnPoint] = []
    cents = Decimal("0.01")
    for index, (valuation_date, account_value) in enumerate(zip(date_axis, values, strict=True)):
        daily_return = None if index == 0 else account_value / values[index - 1] - 1.0
        if daily_return is not None:
            if not isfinite(daily_return) or daily_return <= -1.0:
                raise ValueError("Hypothetical portfolio produced an invalid daily return")
            daily_values.append(daily_return)
            cumulative_wealth *= 1.0 + daily_return
            peak_wealth = max(peak_wealth, cumulative_wealth)
            max_drawdown = min(max_drawdown, cumulative_wealth / peak_wealth - 1.0)
        points.append(
            DailyReturnPoint(
                valuation_date=valuation_date,
                account_value=Decimal(str(account_value)).quantize(cents, rounding=ROUND_HALF_UP),
                external_flow=Decimal("0"),
                daily_return=daily_return,
                cumulative_return=cumulative_wealth - 1.0,
                evidence_status="hypothetical_historical",
            )
        )

    final_asset_values = {symbol: shares[symbol] * closes[symbol][-1] for symbol in ordered_symbols}
    daily_returns = DailyReturnSeries(
        available=True,
        evidence_status="hypothetical_historical",
        methodology=(
            "Quarterly-rebalanced hypothetical portfolio from adjusted-close total-return proxies"
        ),
        detail=(
            "Illustrative historical simulation from one exact observed-price matrix. Fixed "
            "starting weights are rebalanced after the first close of each calendar quarter. "
            "The result is not an account record and excludes fees, taxes, slippage, and "
            "intraday execution."
        ),
        observations=len(points),
        return_observations=len(daily_values),
        external_flow_dates=0,
        start_date=date_axis[0],
        end_date=date_axis[-1],
        annualized_volatility=(
            stdev(daily_values) * sqrt(TRADING_PERIODS_PER_YEAR) if len(daily_values) >= 2 else None
        ),
        max_drawdown=max_drawdown,
        points=points,
    )
    return HypotheticalPortfolioPath(
        daily_returns=daily_returns,
        ending_values=final_asset_values,
        ending_quantities={symbol: shares[symbol] for symbol in ordered_symbols},
    )
