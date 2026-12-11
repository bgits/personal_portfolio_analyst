"""Constant daily exposure with an explicit borrowing cost, shared by leverage what-ifs."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from math import isfinite, sqrt
from statistics import stdev

import numpy as np

from portfolio_analyst.analysis.return_conventions import TRADING_PERIODS_PER_YEAR
from portfolio_analyst.types import DailyReturnPoint, DailyReturnSeries

MINIMUM_EXPOSURE = 0.25
MAXIMUM_EXPOSURE = 3.0
MINIMUM_ANNUAL_MARGIN_RATE = 0.0
MAXIMUM_ANNUAL_MARGIN_RATE = 0.30


class ConstantExposureError(ValueError):
    """Raised when a constant-exposure scenario cannot be evaluated honestly."""


def periodic_margin_rate(annual_margin_rate: float) -> float:
    """Convert an annual effective borrowing rate to one trading period."""

    return (1.0 + annual_margin_rate) ** (1.0 / TRADING_PERIODS_PER_YEAR) - 1.0


def borrowed_share(exposure: float) -> float:
    return max(exposure - 1.0, 0.0)


def validate_exposure_assumptions(exposure: float, annual_margin_rate: float) -> None:
    if not (MINIMUM_EXPOSURE <= exposure <= MAXIMUM_EXPOSURE):
        raise ConstantExposureError(
            f"Exposure must be between {MINIMUM_EXPOSURE:.0%} and {MAXIMUM_EXPOSURE:.0%}"
        )
    if not (MINIMUM_ANNUAL_MARGIN_RATE <= annual_margin_rate <= MAXIMUM_ANNUAL_MARGIN_RATE):
        raise ConstantExposureError(
            "Annual margin rate must be between "
            f"{MINIMUM_ANNUAL_MARGIN_RATE:.0%} and {MAXIMUM_ANNUAL_MARGIN_RATE:.0%}"
        )


def financed_period_returns(
    source_returns: np.ndarray, *, exposure: float, annual_margin_rate: float
) -> tuple[np.ndarray, np.ndarray]:
    """Return (financed, unfinanced) period returns for a constant exposure reset each period.

    Borrowing above 100% exposure is charged the periodic margin rate on the borrowed share;
    cash below 100% earns nothing.
    """

    validate_exposure_assumptions(exposure, annual_margin_rate)
    unfinanced = exposure * np.asarray(source_returns, dtype=float)
    financed = unfinanced - borrowed_share(exposure) * periodic_margin_rate(annual_margin_rate)
    return financed, unfinanced


@dataclass(frozen=True)
class ConstantExposurePath:
    daily_returns: DailyReturnSeries
    exposure: float
    annual_margin_rate: float
    borrowed_share: float
    unfinanced_cumulative_return: float
    financing_drag: float


def apply_constant_exposure(
    series: DailyReturnSeries,
    *,
    exposure: float,
    annual_margin_rate: float,
    initial_value: float,
) -> ConstantExposurePath:
    """Rebuild a hypothetical daily series at a constant exposure with financing drag."""

    if not series.available or len(series.points) < 2:
        raise ConstantExposureError("The hypothetical path has too few observations to lever")
    if any(point.daily_return is None for point in series.points[1:]):
        raise ConstantExposureError("The hypothetical path has gaps, so it cannot be levered")
    source = np.array([point.daily_return for point in series.points[1:]], dtype=float)
    financed, unfinanced = financed_period_returns(
        source, exposure=exposure, annual_margin_rate=annual_margin_rate
    )
    if np.any(~np.isfinite(financed)) or np.any(financed <= -1.0):
        raise ConstantExposureError(
            f"At {exposure:.0%} exposure a single day would have wiped out the position, "
            "so this scenario cannot be simulated"
        )
    unfinanced_wealth = float(np.prod(1.0 + unfinanced))
    if not isfinite(unfinanced_wealth) or unfinanced_wealth <= 0:
        raise ConstantExposureError("The zero-financing path is not finite")

    cents = Decimal("0.01")
    wealth = 1.0
    peak = 1.0
    max_drawdown = 0.0
    points = [
        DailyReturnPoint(
            valuation_date=series.points[0].valuation_date,
            account_value=Decimal(str(initial_value)).quantize(cents, rounding=ROUND_HALF_UP),
            external_flow=Decimal("0"),
            daily_return=None,
            cumulative_return=0.0,
            evidence_status="hypothetical_historical",
        )
    ]
    for point, daily_return in zip(series.points[1:], financed.tolist(), strict=True):
        wealth *= 1.0 + daily_return
        peak = max(peak, wealth)
        max_drawdown = min(max_drawdown, wealth / peak - 1.0)
        points.append(
            DailyReturnPoint(
                valuation_date=point.valuation_date,
                account_value=Decimal(str(initial_value * wealth)).quantize(
                    cents, rounding=ROUND_HALF_UP
                ),
                external_flow=Decimal("0"),
                daily_return=daily_return,
                cumulative_return=wealth - 1.0,
                evidence_status="hypothetical_historical",
            )
        )
    share = borrowed_share(exposure)
    levered = DailyReturnSeries(
        available=True,
        evidence_status="hypothetical_historical",
        methodology=f"{series.methodology}; constant {exposure:.0%} daily exposure",
        detail=(
            f"{series.detail} Exposure is reset to {exposure:.0%} at every close; borrowing "
            f"above 100% is charged {annual_margin_rate:.2%} a year and cash below 100% earns "
            "nothing. Margin calls, changing rates, and liquidation are not modeled."
        ),
        observations=len(points),
        return_observations=len(points) - 1,
        external_flow_dates=0,
        start_date=points[0].valuation_date,
        end_date=points[-1].valuation_date,
        annualized_volatility=(
            stdev(financed.tolist()) * sqrt(TRADING_PERIODS_PER_YEAR)
            if len(financed) >= 2
            else None
        ),
        max_drawdown=max_drawdown,
        points=points,
        issues=list(series.issues),
    )
    return ConstantExposurePath(
        daily_returns=levered,
        exposure=exposure,
        annual_margin_rate=annual_margin_rate,
        borrowed_share=share,
        unfinanced_cumulative_return=unfinanced_wealth - 1.0,
        financing_drag=max((unfinanced_wealth - 1.0) - (wealth - 1.0), 0.0),
    )
