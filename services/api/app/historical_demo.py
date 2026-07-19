from dataclasses import dataclass
from datetime import date
from typing import Literal

from portfolio_analyst.analysis.benchmark import align_benchmark_prices
from portfolio_analyst.analysis.hypothetical_portfolio import (
    build_quarterly_rebalanced_hypothetical_portfolio,
)
from portfolio_analyst.analysis.risk import HISTORICAL_MIN_PRICE_OBSERVATIONS
from portfolio_analyst.types import (
    BenchmarkSeries,
    DailyReturnSeries,
    Holding,
    PortfolioRecord,
    SecurityPriceSeries,
)
from pydantic import BaseModel

from app.demo import (
    DEMO_PORTFOLIO_NAME,
    HIGH_RETURN_LOW_SHARPE_DEMO_NAME,
    LEGACY_DEMO_PORTFOLIO_NAME,
)
from app.market_data.cache import AdjustedCloseCachePolicy, sync_adjusted_close_cache
from app.market_data.tiingo import BenchmarkPriceProvider, MarketDataProviderError
from app.repo import PortfolioRepository

HISTORICAL_DEMO_SCENARIO_VERSION = "quarterly_observed_prices_v2"
HISTORICAL_DEMO_PROVIDER = "tiingo"
HISTORICAL_DEMO_START = date(2023, 7, 3)
HISTORICAL_DEMO_END = date(2026, 7, 10)
HISTORICAL_DEMO_INITIAL_VALUE = 250_000.0
HISTORICAL_DEMO_BENCHMARK_SYMBOL = "SPY"
HISTORICAL_DEMO_BENCHMARK_NAME = "S&P 500 ETF proxy"


@dataclass(frozen=True)
class HistoricalDemoAsset:
    symbol: str
    provider_symbol: str
    name: str
    security_type: str
    initial_weight: float


@dataclass(frozen=True)
class HistoricalDemoScenario:
    key: str
    portfolio_name: str
    assets: tuple[HistoricalDemoAsset, ...]
    aliases: tuple[str, ...] = ()


HISTORICAL_DEMO_ASSETS: tuple[HistoricalDemoAsset, ...] = (
    HistoricalDemoAsset("CLS", "CLS", "Celestica Inc", "Stock", 0.18),
    HistoricalDemoAsset("VTI", "VTI", "Vanguard Total Stock Market ETF", "ETF", 0.18),
    HistoricalDemoAsset("VXUS", "VXUS", "Vanguard Total International Stock ETF", "ETF", 0.14),
    HistoricalDemoAsset("MSFT", "MSFT", "Microsoft Corp", "Stock", 0.14),
    HistoricalDemoAsset("BRK.B", "BRK-B", "Berkshire Hathaway Class B", "Stock", 0.12),
    HistoricalDemoAsset("AVGO", "AVGO", "Broadcom Inc", "Stock", 0.10),
    HistoricalDemoAsset("QQQ", "QQQ", "Invesco QQQ Trust", "ETF", 0.14),
)

HIGH_RETURN_LOW_SHARPE_DEMO_ASSETS: tuple[HistoricalDemoAsset, ...] = (
    HistoricalDemoAsset("AVGO", "AVGO", "Broadcom Inc", "Stock", 0.30),
    HistoricalDemoAsset("MSFT", "MSFT", "Microsoft Corp", "Stock", 0.50),
    HistoricalDemoAsset("QQQ", "QQQ", "Invesco QQQ Trust", "ETF", 0.20),
)

PRIMARY_HISTORICAL_DEMO_SCENARIO = HistoricalDemoScenario(
    key="high_sharpe_return_v1",
    portfolio_name=DEMO_PORTFOLIO_NAME,
    assets=HISTORICAL_DEMO_ASSETS,
    aliases=(LEGACY_DEMO_PORTFOLIO_NAME,),
)
HIGH_RETURN_LOW_SHARPE_DEMO_SCENARIO = HistoricalDemoScenario(
    key="high_return_low_sharpe_v1",
    portfolio_name=HIGH_RETURN_LOW_SHARPE_DEMO_NAME,
    assets=HIGH_RETURN_LOW_SHARPE_DEMO_ASSETS,
)
HISTORICAL_DEMO_SCENARIOS: tuple[HistoricalDemoScenario, ...] = (
    PRIMARY_HISTORICAL_DEMO_SCENARIO,
    HIGH_RETURN_LOW_SHARPE_DEMO_SCENARIO,
)


@dataclass(frozen=True)
class HistoricalDemoEvidence:
    scenario: HistoricalDemoScenario
    holdings: list[Holding]
    daily_returns: DailyReturnSeries
    security_prices: list[SecurityPriceSeries]
    benchmark: BenchmarkSeries
    benchmark_stress_prices: SecurityPriceSeries


class HistoricalDemoSyncResult(BaseModel):
    status: Literal["refreshed", "cached", "partial", "disabled", "failed"]
    provider: str = HISTORICAL_DEMO_PROVIDER
    requested_assets: int
    refreshed_assets: int = 0
    cached_assets: int = 0
    failed_assets: int = 0
    start_date: date = HISTORICAL_DEMO_START
    end_date: date = HISTORICAL_DEMO_END
    detail: str
    issue_code: str | None = None


def unavailable_historical_demo_benchmark() -> BenchmarkSeries:
    return BenchmarkSeries(
        available=False,
        symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        name=HISTORICAL_DEMO_BENCHMARK_NAME,
        provider=HISTORICAL_DEMO_PROVIDER,
        methodology="Unavailable",
        detail=(
            "Observed market history for the illustrative portfolio and SPY is not ready. "
            "Refresh market history to load the comparison; no estimated return path is shown."
        ),
    )


def _scenario_symbols() -> list[tuple[str, str]]:
    symbols: list[tuple[str, str]] = []
    seen: set[str] = set()
    for scenario in HISTORICAL_DEMO_SCENARIOS:
        for asset in scenario.assets:
            if asset.symbol not in seen:
                symbols.append((asset.symbol, asset.provider_symbol))
                seen.add(asset.symbol)
    symbols.append((HISTORICAL_DEMO_BENCHMARK_SYMBOL, HISTORICAL_DEMO_BENCHMARK_SYMBOL))
    return symbols


def historical_demo_scenario_for_name(name: str) -> HistoricalDemoScenario | None:
    return next(
        (
            scenario
            for scenario in HISTORICAL_DEMO_SCENARIOS
            if name == scenario.portfolio_name or name in scenario.aliases
        ),
        None,
    )


def historical_demo_scenario_for_portfolio(
    portfolio: PortfolioRecord,
) -> HistoricalDemoScenario | None:
    if not portfolio.is_demo:
        return None
    return historical_demo_scenario_for_name(portfolio.name)


def historical_demo_seed_holdings(scenario: HistoricalDemoScenario) -> list[Holding]:
    return [
        Holding(
            symbol=asset.symbol,
            name=asset.name,
            quantity=asset.initial_weight * 1_000.0,
            price=250.0,
            market_value=HISTORICAL_DEMO_INITIAL_VALUE * asset.initial_weight,
            security_type=asset.security_type,
            price_as_of=HISTORICAL_DEMO_START,
        )
        for asset in scenario.assets
    ]


def sync_historical_demo_cache(
    repository: PortfolioRepository,
    provider: BenchmarkPriceProvider | None,
    *,
    force: bool = False,
) -> HistoricalDemoSyncResult:
    symbols = _scenario_symbols()
    if provider is None:
        return HistoricalDemoSyncResult(
            status="disabled",
            requested_assets=len(symbols),
            detail="The market-data source is not configured.",
            issue_code="provider_not_configured",
        )

    refreshed = 0
    cached = 0
    failed = 0
    rate_limited = False
    policy = AdjustedCloseCachePolicy(
        provider=HISTORICAL_DEMO_PROVIDER,
        ttl_hours=12,
        correction_window_days=10,
        end_tolerance_days=0,
    )
    for symbol, provider_symbol in symbols:
        if rate_limited:
            break
        try:
            result = sync_adjusted_close_cache(
                repository,
                provider,
                symbol,
                HISTORICAL_DEMO_START,
                HISTORICAL_DEMO_END,
                provider_symbol=provider_symbol,
                policy=policy,
                force=force,
            )
            if result.status == "refreshed":
                refreshed += 1
            else:
                cached += 1
        except MarketDataProviderError as exc:
            failed += 1
            rate_limited = exc.code == "provider_rate_limited"

    processed = refreshed + cached + failed
    deferred = len(symbols) - processed
    if processed == failed:
        status = "failed"
    elif failed or deferred:
        status = "partial"
    elif refreshed:
        status = "refreshed"
    else:
        status = "cached"
    scenarios_complete = all(
        load_historical_demo(repository, scenario) is not None
        for scenario in HISTORICAL_DEMO_SCENARIOS
    )
    if status in {"refreshed", "cached"} and not scenarios_complete:
        if not force:
            return sync_historical_demo_cache(repository, provider, force=True)
        status = "failed"
        failed = len(symbols)
    return HistoricalDemoSyncResult(
        status=status,
        requested_assets=len(symbols),
        refreshed_assets=refreshed,
        cached_assets=cached,
        failed_assets=failed + deferred,
        detail=(
            "The fixed historical demo cache is complete."
            if status in {"refreshed", "cached"}
            else "The fixed historical demo cache remains incomplete."
        ),
        issue_code="provider_rate_limited" if rate_limited else None,
    )


def load_historical_demo(
    repository: PortfolioRepository,
    scenario: HistoricalDemoScenario = PRIMARY_HISTORICAL_DEMO_SCENARIO,
) -> HistoricalDemoEvidence | None:
    security_prices: list[SecurityPriceSeries] = []
    exact_dates: list[date] | None = None
    for asset in scenario.assets:
        points = repository.get_market_prices(
            asset.symbol,
            HISTORICAL_DEMO_PROVIDER,
            HISTORICAL_DEMO_START,
            HISTORICAL_DEMO_END,
        )
        dates = [point.price_date for point in points]
        if (
            len(points) < HISTORICAL_MIN_PRICE_OBSERVATIONS
            or not dates
            or dates[0] != HISTORICAL_DEMO_START
            or dates[-1] != HISTORICAL_DEMO_END
            or (exact_dates is not None and dates != exact_dates)
        ):
            return None
        exact_dates = dates
        security_prices.append(
            SecurityPriceSeries(
                symbol=asset.symbol,
                provider_symbol=asset.provider_symbol,
                provider=HISTORICAL_DEMO_PROVIDER,
                points=points,
            )
        )

    benchmark_points = repository.get_market_prices(
        HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        HISTORICAL_DEMO_PROVIDER,
        HISTORICAL_DEMO_START,
        HISTORICAL_DEMO_END,
    )
    if [point.price_date for point in benchmark_points] != exact_dates:
        return None

    path = build_quarterly_rebalanced_hypothetical_portfolio(
        security_prices,
        {asset.symbol: asset.initial_weight for asset in scenario.assets},
        initial_value=HISTORICAL_DEMO_INITIAL_VALUE,
    )
    ending_prices = {series.symbol: series.points[-1].adjusted_close for series in security_prices}
    holdings = [
        Holding(
            symbol=asset.symbol,
            name=asset.name,
            quantity=path.ending_quantities[asset.symbol],
            price=ending_prices[asset.symbol],
            market_value=path.ending_values[asset.symbol],
            security_type=asset.security_type,
            price_as_of=HISTORICAL_DEMO_END,
        )
        for asset in scenario.assets
    ]
    benchmark = align_benchmark_prices(
        path.daily_returns,
        benchmark_points,
        symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        name=HISTORICAL_DEMO_BENCHMARK_NAME,
        provider=HISTORICAL_DEMO_PROVIDER,
        max_asof_gap_days=0,
    ).model_copy(
        update={
            "detail": (
                "S&P 500 ETF proxy (SPY) uses observed dividend- and split-adjusted closes "
                "over the fixed hypothetical-demo interval. Prices share the model "
                "portfolio's exact dates; no dashboard request contacts the provider."
            )
        }
    )
    benchmark_stress_prices = SecurityPriceSeries(
        symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        provider_symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        provider=HISTORICAL_DEMO_PROVIDER,
        points=benchmark_points,
    )
    return HistoricalDemoEvidence(
        scenario=scenario,
        holdings=holdings,
        daily_returns=path.daily_returns,
        security_prices=security_prices,
        benchmark=benchmark,
        benchmark_stress_prices=benchmark_stress_prices,
    )


def load_historical_demo_for_portfolio(
    repository: PortfolioRepository,
    portfolio: PortfolioRecord,
) -> HistoricalDemoEvidence | None:
    scenario = historical_demo_scenario_for_portfolio(portfolio)
    return load_historical_demo(repository, scenario) if scenario is not None else None
