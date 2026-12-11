import os
from dataclasses import dataclass
from datetime import date
from math import isclose, isfinite
from typing import Literal

from portfolio_analyst.analysis.benchmark import align_benchmark_prices
from portfolio_analyst.analysis.hypothetical_portfolio import (
    build_quarterly_rebalanced_hypothetical_portfolio,
)
from portfolio_analyst.analysis.risk import HISTORICAL_MIN_PRICE_OBSERVATIONS
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    BenchmarkSeries,
    DailyReturnSeries,
    Holding,
    PortfolioRecord,
    SecurityPriceSeries,
)
from pydantic import BaseModel

from app.bundled_demo_history import (
    BUNDLED_DEMO_END,
    BUNDLED_DEMO_HISTORY_VERSION,
    BUNDLED_DEMO_PRICE_SYMBOLS,
    BUNDLED_DEMO_PROVIDER,
    BUNDLED_DEMO_SOURCE_LABEL,
    BUNDLED_DEMO_START,
    BundledDemoPriceProvider,
)
from app.demo import (
    DEMO_PORTFOLIO_NAME,
    HIGH_RETURN_LOW_SHARPE_DEMO_NAME,
    LEGACY_DEMO_PORTFOLIO_NAME,
)
from app.market_data.benchmarks import tiingo_provider_from_env
from app.market_data.cache import AdjustedCloseCachePolicy, sync_adjusted_close_cache
from app.market_data.corrections import (
    CorrectedAdjustedCloseProvider,
    DistributionRecordCorrection,
    corrections_for_symbol,
)
from app.market_data.quota import ProviderQuotaDeferred
from app.market_data.tiingo import AdjustedCloseProvider, MarketDataProviderError
from app.repo import PortfolioRepository, StoredDemoHistoryWindow

HISTORICAL_DEMO_SCENARIO_VERSION = BUNDLED_DEMO_HISTORY_VERSION
HISTORICAL_DEMO_PROVIDER = BUNDLED_DEMO_PROVIDER
HISTORICAL_DEMO_START = BUNDLED_DEMO_START
HISTORICAL_DEMO_END = BUNDLED_DEMO_END
HISTORICAL_DEMO_WINDOW_PROVIDER = "tiingo_demo_window"
HISTORICAL_DEMO_WINDOW_MIN_OBSERVATIONS = 30
HISTORICAL_DEMO_WINDOW_SOURCE_LABEL = (
    "Fund history cached locally for this analysis window (data sourced by Tiingo)"
)


@dataclass(frozen=True)
class HistoricalDemoWindow:
    """The date span and cache namespace a hypothetical demo is simulated over."""

    start_date: date
    end_date: date
    provider: str
    is_default: bool
    requested_start_date: date | None = None
    requested_end_date: date | None = None


DEFAULT_HISTORICAL_DEMO_WINDOW = HistoricalDemoWindow(
    start_date=HISTORICAL_DEMO_START,
    end_date=HISTORICAL_DEMO_END,
    provider=HISTORICAL_DEMO_PROVIDER,
    is_default=True,
)
HISTORICAL_DEMO_INITIAL_VALUE = 250_000.0
HISTORICAL_DEMO_BENCHMARK_SYMBOL = "SPY"
HISTORICAL_DEMO_BENCHMARK_NAME = "S&P 500 ETF proxy"
CUSTOM_DEMO_ALLOCATION_ENV = "PORTFOLIO_CUSTOM_DEMO_ALLOCATION"
CUSTOM_DEMO_INITIAL_VALUE_ENV = "PORTFOLIO_CUSTOM_DEMO_INITIAL_VALUE"
CUSTOM_DEMO_NAME_ENV = "PORTFOLIO_CUSTOM_DEMO_NAME"
CUSTOM_DEMO_DEFAULT_NAME = "Demo custom allocation"
CUSTOM_DEMO_SCENARIO_KEY = "custom_allocation_v1"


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
    initial_value: float = HISTORICAL_DEMO_INITIAL_VALUE
    source_label: str = BUNDLED_DEMO_SOURCE_LABEL
    source_description: str = "bundled observed adjusted returns"

    @property
    def uses_bundled_prices_only(self) -> bool:
        return all(asset.symbol in BUNDLED_DEMO_PRICE_SYMBOLS for asset in self.assets)

    @property
    def record_corrections(self) -> tuple[DistributionRecordCorrection, ...]:
        """Documented provider-record overrides that apply to this scenario's fetched symbols."""

        return tuple(
            correction
            for asset in self.assets
            if asset.symbol not in BUNDLED_DEMO_PRICE_SYMBOLS
            for correction in corrections_for_symbol(asset.symbol)
        )


HISTORICAL_DEMO_ASSETS: tuple[HistoricalDemoAsset, ...] = (
    HistoricalDemoAsset("CLS", "CLS", "Celestica Inc", "Stock", 0.18),
    HistoricalDemoAsset("VTI", "VTI", "Vanguard Total Stock Market ETF", "ETF", 0.18),
    HistoricalDemoAsset("VXUS", "VXUS", "Vanguard Total International Stock ETF", "ETF", 0.14),
    HistoricalDemoAsset("MSFT", "MSFT", "Microsoft Corp", "Stock", 0.14),
    HistoricalDemoAsset("BRK.B", "BRK.B", "Berkshire Hathaway Class B", "Stock", 0.12),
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


_CUSTOM_DEMO_ETF_SYMBOLS = frozenset(
    {"SPY", "IWM", "IVE", "IVW", "QUAL", "MTUM", "USMV", "VYM", "VTI", "VXUS", "QQQ"}
)


def _parse_custom_demo_allocation(raw: str) -> tuple[HistoricalDemoAsset, ...]:
    assets: list[HistoricalDemoAsset] = []
    seen: set[str] = set()
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        symbol, separator, weight_text = item.partition(":")
        symbol = symbol.strip().upper()
        if not separator or not symbol or not symbol.replace(".", "").replace("-", "").isalnum():
            raise ValueError(f"{CUSTOM_DEMO_ALLOCATION_ENV} entries must look like SYMBOL:WEIGHT")
        try:
            weight = float(weight_text.strip())
        except ValueError as exc:
            raise ValueError(
                f"{CUSTOM_DEMO_ALLOCATION_ENV} weight for {symbol} is invalid"
            ) from exc
        if not isfinite(weight) or weight <= 0:
            raise ValueError(f"{CUSTOM_DEMO_ALLOCATION_ENV} weight for {symbol} must be positive")
        if symbol in seen:
            raise ValueError(f"{CUSTOM_DEMO_ALLOCATION_ENV} lists {symbol} more than once")
        seen.add(symbol)
        security_type = "ETF" if symbol in _CUSTOM_DEMO_ETF_SYMBOLS else "Mutual Fund"
        assets.append(HistoricalDemoAsset(symbol, symbol, symbol, security_type, weight))
    if not assets:
        raise ValueError(f"{CUSTOM_DEMO_ALLOCATION_ENV} must list at least one allocation")
    total = sum(asset.initial_weight for asset in assets)
    if not isclose(total, 1.0, rel_tol=0.0, abs_tol=1e-6):
        raise ValueError(f"{CUSTOM_DEMO_ALLOCATION_ENV} weights must sum to one")
    return tuple(
        HistoricalDemoAsset(
            asset.symbol,
            asset.provider_symbol,
            asset.name,
            asset.security_type,
            asset.initial_weight / total,
        )
        for asset in assets
    )


def custom_demo_scenario_from_env() -> HistoricalDemoScenario | None:
    """Return the opt-in operator-configured hypothetical scenario, if one is set."""

    raw = os.environ.get(CUSTOM_DEMO_ALLOCATION_ENV, "").strip()
    if not raw:
        return None
    assets = _parse_custom_demo_allocation(raw)
    raw_value = os.environ.get(CUSTOM_DEMO_INITIAL_VALUE_ENV, "").strip()
    initial_value = HISTORICAL_DEMO_INITIAL_VALUE
    if raw_value:
        try:
            initial_value = float(raw_value.replace(",", "").replace("$", ""))
        except ValueError as exc:
            raise ValueError(f"{CUSTOM_DEMO_INITIAL_VALUE_ENV} must be a number") from exc
        if not isfinite(initial_value) or initial_value <= 0:
            raise ValueError(f"{CUSTOM_DEMO_INITIAL_VALUE_ENV} must be positive")
    name = os.environ.get(CUSTOM_DEMO_NAME_ENV, "").strip() or CUSTOM_DEMO_DEFAULT_NAME
    if name in {DEMO_PORTFOLIO_NAME, HIGH_RETURN_LOW_SHARPE_DEMO_NAME, LEGACY_DEMO_PORTFOLIO_NAME}:
        raise ValueError(f"{CUSTOM_DEMO_NAME_ENV} must not reuse a built-in demo name")
    uses_bundled = all(asset.symbol in BUNDLED_DEMO_PRICE_SYMBOLS for asset in assets)
    return HistoricalDemoScenario(
        key=CUSTOM_DEMO_SCENARIO_KEY,
        portfolio_name=name,
        assets=assets,
        initial_value=initial_value,
        source_label=(
            BUNDLED_DEMO_SOURCE_LABEL
            if uses_bundled
            else "Fund history cached locally for this demo (data sourced by Tiingo)"
        ),
        source_description=(
            "bundled observed adjusted returns"
            if uses_bundled
            else "locally cached observed adjusted returns"
        ),
    )


CUSTOM_DEMO_SCENARIO = custom_demo_scenario_from_env()
HISTORICAL_DEMO_SCENARIOS: tuple[HistoricalDemoScenario, ...] = tuple(
    scenario
    for scenario in (
        PRIMARY_HISTORICAL_DEMO_SCENARIO,
        HIGH_RETURN_LOW_SHARPE_DEMO_SCENARIO,
        CUSTOM_DEMO_SCENARIO,
    )
    if scenario is not None
)


@dataclass(frozen=True)
class HistoricalDemoEvidence:
    scenario: HistoricalDemoScenario
    holdings: list[Holding]
    daily_returns: DailyReturnSeries
    security_prices: list[SecurityPriceSeries]
    benchmark: BenchmarkSeries
    benchmark_stress_prices: SecurityPriceSeries
    window: HistoricalDemoWindow = DEFAULT_HISTORICAL_DEMO_WINDOW
    dropped_observations: int = 0


class HistoricalDemoSyncResult(BaseModel):
    status: Literal["refreshed", "cached", "failed"]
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
            "The bundled observed-return demo snapshot did not load correctly. Restart the "
            "local application to restore the illustrative comparison."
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
            price=scenario.initial_value / 1_000.0,
            market_value=scenario.initial_value * asset.initial_weight,
            security_type=asset.security_type,
            price_as_of=HISTORICAL_DEMO_START,
        )
        for asset in scenario.assets
    ]


def sync_historical_demo_cache(
    repository: PortfolioRepository,
    *,
    force: bool = False,
) -> HistoricalDemoSyncResult:
    symbols = _scenario_symbols()
    bundled_provider = BundledDemoPriceProvider()
    external_provider = None
    refreshed = 0
    cached = 0
    failed = 0
    failure_detail: str | None = None
    policy = AdjustedCloseCachePolicy(
        provider=HISTORICAL_DEMO_PROVIDER,
        ttl_hours=168,
        correction_window_days=0,
        end_tolerance_days=0,
    )
    for symbol, provider_symbol in symbols:
        provider = bundled_provider
        if symbol not in BUNDLED_DEMO_PRICE_SYMBOLS and symbol != HISTORICAL_DEMO_BENCHMARK_SYMBOL:
            if external_provider is None:
                configured = tiingo_provider_from_env()
                external_provider = (
                    CorrectedAdjustedCloseProvider(configured) if configured else None
                )
            if external_provider is None:
                failed += 1
                failure_detail = (
                    f"{symbol} is not in the bundled snapshot and no market-data key is configured."
                )
                continue
            provider = external_provider
        try:
            result = sync_adjusted_close_cache(
                repository,
                provider,
                symbol,
                HISTORICAL_DEMO_START,
                HISTORICAL_DEMO_END,
                provider_symbol=provider_symbol,
                policy=policy,
                force=force and provider is bundled_provider,
            )
        except (MarketDataProviderError, ProviderQuotaDeferred) as exc:
            failed += 1
            failure_detail = f"{symbol}: {exc}"
            continue
        if result.status == "refreshed":
            refreshed += 1
        else:
            cached += 1

    if failed:
        return HistoricalDemoSyncResult(
            status="failed",
            requested_assets=len(symbols),
            refreshed_assets=refreshed,
            cached_assets=cached,
            failed_assets=failed,
            detail=f"A custom demo allocation could not be prepared. {failure_detail}",
            issue_code="custom_demo_history_unavailable",
        )

    status: Literal["refreshed", "cached", "failed"] = "refreshed" if refreshed else "cached"
    scenarios_complete = all(
        load_historical_demo(repository, scenario) is not None
        for scenario in HISTORICAL_DEMO_SCENARIOS
    )
    if status in {"refreshed", "cached"} and not scenarios_complete:
        if not force:
            return sync_historical_demo_cache(repository, force=True)
        status = "failed"
    return HistoricalDemoSyncResult(
        status=status,
        requested_assets=len(symbols),
        refreshed_assets=refreshed,
        cached_assets=cached,
        failed_assets=len(symbols) if status == "failed" else 0,
        detail=(
            "The bundled observed-return demo snapshot is ready."
            if status in {"refreshed", "cached"}
            else "The bundled observed-return demo snapshot failed its completeness check."
        ),
        issue_code="bundled_demo_history_incomplete" if status == "failed" else None,
    )


def _aligned_window_prices(
    repository: PortfolioRepository,
    scenario: HistoricalDemoScenario,
    window: HistoricalDemoWindow,
) -> tuple[dict[str, list[BenchmarkPricePoint]], HistoricalDemoWindow, int] | None:
    """Read cached prices for a custom window and keep only dates every series shares."""

    raw: dict[str, list[BenchmarkPricePoint]] = {}
    for symbol in [*(asset.symbol for asset in scenario.assets), HISTORICAL_DEMO_BENCHMARK_SYMBOL]:
        raw[symbol] = repository.get_market_prices(
            symbol,
            window.provider,
            window.start_date,
            window.end_date,
        )
        if not raw[symbol]:
            return None
    common = set.intersection(*({point.price_date for point in points} for points in raw.values()))
    if len(common) < HISTORICAL_DEMO_WINDOW_MIN_OBSERVATIONS:
        return None
    aligned = {
        symbol: [point for point in points if point.price_date in common]
        for symbol, points in raw.items()
    }
    dropped = sum(len(points) for points in raw.values()) - len(common) * len(raw)
    ordered = sorted(common)
    effective = HistoricalDemoWindow(
        start_date=ordered[0],
        end_date=ordered[-1],
        provider=window.provider,
        is_default=False,
        requested_start_date=window.requested_start_date or window.start_date,
        requested_end_date=window.requested_end_date or window.end_date,
    )
    return aligned, effective, dropped


def load_historical_demo(
    repository: PortfolioRepository,
    scenario: HistoricalDemoScenario = PRIMARY_HISTORICAL_DEMO_SCENARIO,
    window: HistoricalDemoWindow = DEFAULT_HISTORICAL_DEMO_WINDOW,
) -> HistoricalDemoEvidence | None:
    security_prices: list[SecurityPriceSeries] = []
    dropped_observations = 0
    if window.is_default:
        exact_dates: list[date] | None = None
        price_points: dict[str, list[BenchmarkPricePoint]] = {}
        for asset in scenario.assets:
            points = repository.get_market_prices(
                asset.symbol,
                window.provider,
                window.start_date,
                window.end_date,
            )
            dates = [point.price_date for point in points]
            if (
                len(points) < HISTORICAL_MIN_PRICE_OBSERVATIONS
                or not dates
                or dates[0] != window.start_date
                or dates[-1] != window.end_date
                or (exact_dates is not None and dates != exact_dates)
            ):
                return None
            exact_dates = dates
            price_points[asset.symbol] = points
        benchmark_points = repository.get_market_prices(
            HISTORICAL_DEMO_BENCHMARK_SYMBOL,
            window.provider,
            window.start_date,
            window.end_date,
        )
        if [point.price_date for point in benchmark_points] != exact_dates:
            return None
    else:
        aligned = _aligned_window_prices(repository, scenario, window)
        if aligned is None:
            return None
        price_points, window, dropped_observations = aligned
        benchmark_points = price_points[HISTORICAL_DEMO_BENCHMARK_SYMBOL]
    for asset in scenario.assets:
        security_prices.append(
            SecurityPriceSeries(
                symbol=asset.symbol,
                provider_symbol=asset.provider_symbol,
                provider=window.provider,
                points=price_points[asset.symbol],
            )
        )

    path = build_quarterly_rebalanced_hypothetical_portfolio(
        security_prices,
        {asset.symbol: asset.initial_weight for asset in scenario.assets},
        initial_value=scenario.initial_value,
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
            price_as_of=window.end_date,
        )
        for asset in scenario.assets
    ]
    if window.is_default:
        benchmark_methodology = "Bundled observed adjusted-return benchmark"
        benchmark_detail = (
            "SPY uses a fixed bundled snapshot of dividend- and split-adjusted daily returns "
            f"from {BUNDLED_DEMO_START.isoformat()} through {BUNDLED_DEMO_END.isoformat()}. "
            f"{scenario.source_label}. The hypothetical portfolio shares SPY's exact "
            "dates; it is not an observed investor account, a forecast, or a recommendation."
        )
    else:
        benchmark_methodology = "Locally cached observed adjusted-return benchmark"
        benchmark_detail = (
            "SPY uses dividend- and split-adjusted daily returns cached locally for the "
            f"selected analysis window, {window.start_date.isoformat()} through "
            f"{window.end_date.isoformat()}. {HISTORICAL_DEMO_WINDOW_SOURCE_LABEL}. The "
            "hypothetical portfolio shares SPY's exact dates; it is not an observed investor "
            "account, a forecast, or a recommendation."
        )
    benchmark = align_benchmark_prices(
        path.daily_returns,
        benchmark_points,
        symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        name=HISTORICAL_DEMO_BENCHMARK_NAME,
        provider=window.provider,
        max_asof_gap_days=0,
    ).model_copy(update={"methodology": benchmark_methodology, "detail": benchmark_detail})
    benchmark_stress_prices = SecurityPriceSeries(
        symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        provider_symbol=HISTORICAL_DEMO_BENCHMARK_SYMBOL,
        provider=window.provider,
        points=benchmark_points,
    )
    return HistoricalDemoEvidence(
        scenario=scenario,
        holdings=holdings,
        daily_returns=path.daily_returns,
        security_prices=security_prices,
        benchmark=benchmark,
        benchmark_stress_prices=benchmark_stress_prices,
        window=window,
        dropped_observations=dropped_observations,
    )


def historical_demo_window_for_portfolio(
    repository: PortfolioRepository,
    portfolio: PortfolioRecord,
) -> HistoricalDemoWindow:
    """Resolve the stored analysis window for a demo, falling back to the bundled span."""

    stored = repository.get_demo_history_window(portfolio.id) if portfolio.is_demo else None
    if stored is None:
        return DEFAULT_HISTORICAL_DEMO_WINDOW
    return HistoricalDemoWindow(
        start_date=stored.start_date,
        end_date=stored.end_date,
        provider=HISTORICAL_DEMO_WINDOW_PROVIDER,
        is_default=False,
        requested_start_date=stored.requested_start_date,
        requested_end_date=stored.requested_end_date,
    )


def load_historical_demo_for_portfolio(
    repository: PortfolioRepository,
    portfolio: PortfolioRecord,
) -> HistoricalDemoEvidence | None:
    scenario = historical_demo_scenario_for_portfolio(portfolio)
    if scenario is None:
        return None
    return load_historical_demo(
        repository,
        scenario,
        historical_demo_window_for_portfolio(repository, portfolio),
    )


def sync_historical_demo_window(
    repository: PortfolioRepository,
    scenario: HistoricalDemoScenario,
    provider: AdjustedCloseProvider,
    start_date: date,
    end_date: date,
) -> None:
    """Fetch every scenario asset and SPY into the window cache; raises provider errors."""

    policy = AdjustedCloseCachePolicy(
        provider=HISTORICAL_DEMO_WINDOW_PROVIDER,
        ttl_hours=168,
        correction_window_days=0,
        end_tolerance_days=7,
    )
    corrected = CorrectedAdjustedCloseProvider(provider)
    symbols = [
        *((asset.symbol, asset.provider_symbol) for asset in scenario.assets),
        (HISTORICAL_DEMO_BENCHMARK_SYMBOL, HISTORICAL_DEMO_BENCHMARK_SYMBOL),
    ]
    for symbol, provider_symbol in symbols:
        sync_adjusted_close_cache(
            repository,
            corrected,
            symbol,
            start_date,
            end_date,
            provider_symbol=provider_symbol,
            policy=policy,
        )


def stored_demo_history_window(window: HistoricalDemoWindow) -> StoredDemoHistoryWindow:
    return StoredDemoHistoryWindow(
        requested_start_date=window.requested_start_date or window.start_date,
        requested_end_date=window.requested_end_date or window.end_date,
        start_date=window.start_date,
        end_date=window.end_date,
    )
