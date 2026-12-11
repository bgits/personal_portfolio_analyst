from math import isclose, sqrt

import numpy as np

from portfolio_analyst.analysis.constant_exposure import (
    MAXIMUM_EXPOSURE,
    MINIMUM_EXPOSURE,
    financed_period_returns,
)
from portfolio_analyst.analysis.constant_exposure import (
    borrowed_share as _borrowed_share,
)
from portfolio_analyst.analysis.return_conventions import (
    MINIMUM_VOLATILITY_OBSERVATIONS,
    TRADING_PERIODS_PER_YEAR,
)
from portfolio_analyst.types import (
    PassiveLeverageAnalysis,
    PassiveLeveragePoint,
    PassiveLeverageRequest,
    PassiveReplicaAnalysis,
)


class PassiveLeverageError(ValueError):
    """A sanitized scenario error safe to return through the local API."""


def _period_returns(cumulative: np.ndarray, label: str) -> np.ndarray:
    wealth = 1.0 + cumulative
    if len(wealth) < MINIMUM_VOLATILITY_OBSERVATIONS + 1:
        raise PassiveLeverageError(
            f"At least {MINIMUM_VOLATILITY_OBSERVATIONS} comparable return observations "
            f"are required for the {label} scenario."
        )
    if np.any(~np.isfinite(wealth)) or np.any(wealth <= 0):
        raise PassiveLeverageError(f"The {label} comparison path is not finite and positive.")
    returns = wealth[1:] / wealth[:-1] - 1.0
    if np.any(~np.isfinite(returns)) or np.any(returns <= -1.0):
        raise PassiveLeverageError(f"The {label} comparison returns are invalid.")
    return returns


def _annualized_volatility(returns: np.ndarray, label: str) -> float:
    volatility = float(np.std(returns, ddof=1) * sqrt(TRADING_PERIODS_PER_YEAR))
    if not np.isfinite(volatility) or volatility <= 1e-12:
        raise PassiveLeverageError(f"The {label} path has no usable realized volatility.")
    return volatility


def _cumulative_path(returns: np.ndarray, label: str) -> np.ndarray:
    if np.any(returns <= -1.0):
        raise PassiveLeverageError(
            f"The selected exposure would reduce the {label} scenario wealth to zero or below."
        )
    wealth = np.cumprod(1.0 + returns)
    if np.any(~np.isfinite(wealth)) or np.any(wealth <= 0):
        raise PassiveLeverageError(f"The {label} scenario does not have a finite positive path.")
    return np.concatenate((np.asarray([0.0]), wealth - 1.0))


def _maximum_drawdown(cumulative: np.ndarray) -> float:
    wealth = 1.0 + cumulative
    peak = np.maximum.accumulate(wealth)
    return float(np.min(wealth / peak - 1.0))


def build_passive_leverage_analysis(
    replica: PassiveReplicaAnalysis,
    request: PassiveLeverageRequest,
    *,
    benchmark_symbol: str,
    benchmark_name: str,
) -> PassiveLeverageAnalysis:
    """Apply a bounded constant-exposure and financing scenario to a stored comparison path."""
    if not replica.available or not replica.full_points:
        raise PassiveLeverageError(
            "A validated passive replica with a complete comparable path is required."
        )

    portfolio_cumulative = np.asarray(
        [point.portfolio_cumulative_return for point in replica.full_points],
        dtype=float,
    )
    if request.source == "benchmark":
        benchmark_values = [point.benchmark_cumulative_return for point in replica.full_points]
        if any(value is None for value in benchmark_values):
            raise PassiveLeverageError(
                "The configured ETF proxy does not cover the complete replica comparison path."
            )
        source_cumulative = np.asarray(benchmark_values, dtype=float)
        source_symbol = benchmark_symbol
        source_name = benchmark_name
        source_scope = "observed_proxy"
        phase_boundary_date = None
    else:
        source_cumulative = np.asarray(
            [point.replica_cumulative_return for point in replica.full_points],
            dtype=float,
        )
        source_symbol = "REPLICA"
        source_name = "Replica index"
        source_scope = "mixed_backcast_holdout"
        phase_boundary_date = replica.holdout_start_date
        if phase_boundary_date is None:
            raise PassiveLeverageError(
                "The replica path does not identify when its weights were frozen."
            )

    portfolio_returns = _period_returns(portfolio_cumulative, "portfolio")
    source_returns = _period_returns(source_cumulative, "selected passive source")
    if len(portfolio_returns) != len(source_returns):
        raise PassiveLeverageError("The passive and portfolio comparison paths are not aligned.")

    portfolio_volatility = _annualized_volatility(portfolio_returns, "portfolio")
    source_volatility = _annualized_volatility(source_returns, "selected passive source")
    raw_match_exposure = portfolio_volatility / source_volatility
    match_exposure = min(MAXIMUM_EXPOSURE, max(MINIMUM_EXPOSURE, raw_match_exposure))
    match_limited = not isclose(match_exposure, raw_match_exposure, rel_tol=0, abs_tol=1e-12)

    borrowed_share = _borrowed_share(request.exposure)
    scenario_returns, unfinanced_returns = financed_period_returns(
        source_returns,
        exposure=request.exposure,
        annual_margin_rate=request.annual_margin_rate,
    )
    unfinanced_cumulative = _cumulative_path(unfinanced_returns, "zero-financing")
    scenario_cumulative = _cumulative_path(scenario_returns, "financed passive")
    scenario_volatility = _annualized_volatility(scenario_returns, "financed passive")
    annualized_tracking_error = float(
        np.std(portfolio_returns - scenario_returns, ddof=1) * sqrt(TRADING_PERIODS_PER_YEAR)
    )

    scenario_points = [
        PassiveLeveragePoint(
            observation_date=point.observation_date,
            portfolio_cumulative_return=float(portfolio_value),
            source_cumulative_return=float(source_value),
            scenario_cumulative_return=float(scenario_value),
        )
        for point, portfolio_value, source_value, scenario_value in zip(
            replica.full_points,
            portfolio_cumulative,
            source_cumulative,
            scenario_cumulative,
            strict=True,
        )
    ]
    financing_drag = max(
        0.0,
        float(unfinanced_cumulative[-1] - scenario_cumulative[-1]),
    )
    portfolio_return = float(portfolio_cumulative[-1])
    scenario_return = float(scenario_cumulative[-1])

    return PassiveLeverageAnalysis(
        source=request.source,
        source_symbol=source_symbol,
        source_name=source_name,
        source_scope=source_scope,
        exposure=request.exposure,
        annual_margin_rate=request.annual_margin_rate,
        borrowed_share=borrowed_share,
        portfolio_volatility=portfolio_volatility,
        source_volatility=source_volatility,
        scenario_volatility=scenario_volatility,
        volatility_match_exposure=match_exposure,
        volatility_match_limited=match_limited,
        portfolio_cumulative_return=portfolio_return,
        source_cumulative_return=float(source_cumulative[-1]),
        scenario_cumulative_return=scenario_return,
        financing_drag=financing_drag,
        portfolio_minus_scenario_return=portfolio_return - scenario_return,
        maximum_drawdown=_maximum_drawdown(scenario_cumulative),
        annualized_tracking_error=annualized_tracking_error,
        start_date=replica.full_points[0].observation_date,
        end_date=replica.full_points[-1].observation_date,
        observations=len(scenario_returns),
        phase_boundary_date=phase_boundary_date,
        methodology="Constant exposure with user-supplied margin cost",
        detail=(
            "The selected passive return is reset to a constant exposure on each aligned "
            "observation. Borrowing above 100% is charged at the supplied annual-effective "
            "margin rate converted to 252 return periods."
        ),
        limitations=[
            "Historical what-if only; it is not a forecast, recommendation, or trade instruction.",
            (
                "Margin requirements, calls, liquidation, changing rates, taxes, spreads, "
                "fund fees, and turnover are not modeled."
            ),
            "Cash below 100% exposure earns no interest in this scenario.",
            (
                "Replica history before the frozen-weight boundary is an in-sample backcast."
                if request.source == "replica"
                else "The ETF adjusted-return series is a proxy, not the exact return of its index."
            ),
            "The return gap is descriptive and is not labeled alpha.",
        ],
        points=scenario_points,
    )
