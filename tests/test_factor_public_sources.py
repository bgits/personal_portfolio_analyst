from __future__ import annotations

import io
import json
import math
import time
import zipfile
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from app.factor_data.provider import FactorProviderError, FactorProviderRequest
from app.factor_data.public_sources import (
    FRENCH_SOURCE_LABEL,
    POLICY_SOURCE_LABEL,
    TIINGO_SOURCE_LABEL,
    FrenchFactorReturnSource,
    PublicFactorDataset,
    PublicSourceFactorEvidenceProvider,
    TiingoAsset,
    TiingoFactorPriceSource,
    TiingoInstrumentUniverseSource,
)
from portfolio_analyst.analysis.factor_public_sources import (
    MarketObservation,
    PublicFactorObservation,
    RawFactorSignal,
    UnavailableFactorSignal,
    calculate_direct_price_signals,
    calculate_returns_based_signals,
    normalize_portfolio_signals,
)
from portfolio_analyst.ingest.factors import validate_factor_evidence
from portfolio_analyst.types import FactorKey


def _zip_text(filename: str, text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(filename, text)
    return buffer.getvalue()


def _market_path(
    start: date,
    returns: list[float],
    *,
    starting_price: float = 100.0,
    volume: float = 1_000_000.0,
    dividends: dict[int, float] | None = None,
    splits: dict[int, float] | None = None,
) -> list[MarketObservation]:
    prices = [starting_price]
    for daily_return in returns:
        prices.append(prices[-1] * (1.0 + daily_return))
    dividends = dividends or {}
    splits = splits or {}
    return [
        MarketObservation(
            observation_date=start + timedelta(days=index),
            close=price,
            adjusted_close=price,
            volume=volume,
            dividend_cash=dividends.get(index, 0.0),
            split_factor=splits.get(index, 1.0),
        )
        for index, price in enumerate(prices)
    ]


def _factor_path(start: date, count: int) -> list[PublicFactorObservation]:
    return [
        PublicFactorObservation(
            observation_date=start + timedelta(days=index),
            market_excess=0.0004 + 0.0040 * math.sin(index * 0.17),
            size=0.0030 * math.cos(index * 0.11),
            value=0.0025 * math.sin(index * 0.07 + 0.2),
            profitability=0.0020 * math.cos(index * 0.13 + 0.1),
            investment=0.0018 * math.sin(index * 0.19 + 0.7),
            risk_free=0.00002,
            momentum=0.0035 * math.cos(index * 0.05 + 0.5),
        )
        for index in range(1, count + 1)
    ]


def _returns_from_factors(
    factors: list[PublicFactorObservation],
    coefficients: tuple[float, float, float, float, float, float],
) -> list[float]:
    market, size, value, profitability, investment, momentum = coefficients
    return [
        factor.risk_free
        + market * factor.market_excess
        + size * factor.size
        + value * factor.value
        + profitability * factor.profitability
        + investment * factor.investment
        + momentum * factor.momentum
        for factor in factors
    ]


def _raw_signal(
    symbol_index: int,
    value: float,
    *,
    key: FactorKey = "value",
) -> RawFactorSignal:
    return RawFactorSignal(
        key=key,
        value=value,
        tier="direct_characteristic",
        source_label="Test direct source",
        source_version="test-v1",
        as_of_date=date(2026, 1, 31),
        observation_start_date=date(2025, 1, 1),
        observation_end_date=date(2026, 1, 31),
        observation_count=252 + symbol_index,
        formula_version="test-formula-v1",
    )


def test_tiingo_price_source_uses_backend_auth_and_parses_normalized_rows() -> None:
    seen: dict[str, str] = {}
    payload = [
        {
            "date": "2026-01-03T00:00:00.000Z",
            "close": 102,
            "adjClose": 51,
            "volume": 1200,
            "divCash": 0.4,
            "splitFactor": 2,
        },
        {
            "date": "2026-01-02T00:00:00.000Z",
            "close": 100,
            "adjClose": 50,
            "volume": 1000,
        },
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        seen["authorization"] = request.headers["authorization"]
        seen["url"] = str(request.url)
        seen["start"] = request.url.params["startDate"]
        seen["end"] = request.url.params["endDate"]
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        source = TiingoFactorPriceSource(
            "server-only-secret",
            client=client,
            base_url="https://prices.example.test",
        )
        points = source.fetch_daily_prices(
            "BRK/B",
            date(2026, 1, 1),
            date(2026, 1, 3),
        )

    assert seen["authorization"] == "Token server-only-secret"
    assert "server-only-secret" not in seen["url"]
    assert "/BRK%2FB/prices" in seen["url"]
    assert seen["start"] == "2026-01-01"
    assert seen["end"] == "2026-01-03"
    assert [point.observation_date for point in points] == [
        date(2026, 1, 2),
        date(2026, 1, 3),
    ]
    assert points[-1].adjusted_close == 51
    assert points[-1].dividend_cash == 0.4
    assert points[-1].split_factor == 2


@pytest.mark.parametrize(
    ("content", "expected_code"),
    [
        (b"not-json", "source_payload_invalid"),
        (
            json.dumps(
                [
                    {
                        "date": "2026-01-02T00:00:00Z",
                        "close": 100,
                        "adjClose": 100,
                        "volume": 10,
                    },
                    {
                        "date": "2026-01-02T12:00:00Z",
                        "close": 101,
                        "adjClose": 101,
                        "volume": 11,
                    },
                ]
            ).encode(),
            "source_payload_invalid",
        ),
        (
            json.dumps(
                [{"date": "2026-01-02", "close": True, "adjClose": 1, "volume": 1}]
            ).encode(),
            "source_payload_invalid",
        ),
    ],
)
def test_tiingo_price_source_rejects_malformed_or_duplicate_payloads(
    content: bytes,
    expected_code: str,
) -> None:
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=content))
    ) as client:
        source = TiingoFactorPriceSource("secret", client=client)
        with pytest.raises(FactorProviderError) as error:
            source.fetch_daily_prices("AAA", date(2026, 1, 1), date(2026, 1, 3))

    assert error.value.code == expected_code
    assert "secret" not in error.value.message


def test_tiingo_instrument_universe_filters_dates_and_prefers_current_listing() -> None:
    csv_content = """ticker,exchange,assetType,priceCurrency,startDate,endDate
AAA,NYSE,Stock,USD,2010-01-01,2026-01-30
aaa,NASDAQ,Stock,USD,2015-01-01,
BBB,NYSE,ETF,USD,2012-01-01,
CCC,NYSE,Mutual Fund,USD,2012-01-01,
UNK,NYSE,Warrant,USD,2012-01-01,
RECENT,NYSE,Fund,USD,2012-01-01,2026-01-28
FUTURE,NYSE,Stock,USD,2026-02-01,
OLD,NYSE,Stock,USD,2012-01-01,2026-01-20
,NYSE,Stock,USD,2012-01-01,
"""
    archive = _zip_text("supported_tickers.csv", csv_content)
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=archive))
    ) as client:
        instruments = TiingoInstrumentUniverseSource(client=client).fetch_instruments(
            date(2026, 1, 31)
        )

    assert set(instruments) == {"AAA", "BBB", "CCC", "UNK", "RECENT"}
    assert instruments["AAA"].end_date is None
    assert instruments["AAA"].instrument_kind == "equity"
    assert instruments["BBB"].instrument_kind == "fund"
    assert instruments["CCC"].instrument_kind == "fund"
    assert instruments["UNK"].instrument_kind == "unknown"


@pytest.mark.parametrize(
    "csv_content",
    [
        "ticker,exchange\nAAA,NYSE\n",
        "",
    ],
)
def test_tiingo_instrument_universe_rejects_an_unexpected_schema(csv_content: str) -> None:
    archive = _zip_text("supported_tickers.csv", csv_content)
    with (
        httpx.Client(
            transport=httpx.MockTransport(lambda _: httpx.Response(200, content=archive))
        ) as client,
        pytest.raises(FactorProviderError) as error,
    ):
        TiingoInstrumentUniverseSource(client=client).fetch_instruments(date(2026, 1, 31))

    assert error.value.code == "source_payload_invalid"


def test_french_source_parses_zips_aligns_dates_and_converts_percent_units() -> None:
    five = _zip_text(
        "five.csv",
        "Research Factors\n"
        ",Mkt-RF,SMB,HML,RMW,CMA,RF\n"
        "20260102,1.00,2.00,3.00,4.00,5.00,0.10\n"
        "20260103,1.50,2.50,3.50,4.50,5.50,0.20\n"
        "20260104,1.75,2.75,3.75,4.75,5.75,0.25\n"
        "Copyright\n",
    )
    momentum = _zip_text(
        "momentum.csv",
        "Momentum Factor\n,Mom\n20260101,8.00\n20260103,6.00\n20260104,7.00\n",
    )
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(200, content=five if "five" in request.url.path else momentum)

    retrieved_at = datetime(2026, 1, 5, 12, 30, tzinfo=UTC)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        dataset = FrenchFactorReturnSource(
            client=client,
            five_factor_url="https://factors.example.test/five.zip",
            momentum_url="https://factors.example.test/momentum.zip",
            clock=lambda: retrieved_at,
        ).fetch_daily_factors()

    assert requests == [
        "https://factors.example.test/five.zip",
        "https://factors.example.test/momentum.zip",
    ]
    assert [point.observation_date for point in dataset.points] == [
        date(2026, 1, 3),
        date(2026, 1, 4),
    ]
    assert dataset.points[0].market_excess == pytest.approx(0.015)
    assert dataset.points[0].risk_free == pytest.approx(0.002)
    assert dataset.points[0].momentum == pytest.approx(0.06)
    assert dataset.as_of_date == date(2026, 1, 4)
    assert dataset.source_version == "ff5_momentum_through_20260104"
    assert dataset.retrieved_at == retrieved_at


@pytest.mark.parametrize(
    ("parser", "content"),
    [
        (
            FrenchFactorReturnSource._parse_five_factor,
            "20260102,1,2,3,4,5,0.1\n20260102,1,2,3,4,5,0.1\n",
        ),
        (
            FrenchFactorReturnSource._parse_momentum,
            "20260102,1\n20260102,2\n",
        ),
        (
            FrenchFactorReturnSource._parse_five_factor,
            "20260230,1,2,3,4,5,0.1\n",
        ),
        (
            FrenchFactorReturnSource._parse_momentum,
            "20260230,1\n",
        ),
    ],
)
def test_french_source_rejects_duplicate_or_invalid_dates(
    parser: Callable[[bytes], object],
    content: str,
) -> None:
    with pytest.raises(FactorProviderError) as error:
        parser(_zip_text("factor.csv", content))

    assert error.value.code == "source_payload_invalid"


def test_direct_price_characteristics_include_regression_momentum_and_liquidity() -> None:
    start = date(2025, 1, 1)
    count = 400
    benchmark_returns = [0.0003 + 0.004 * math.sin(index * 0.23) for index in range(count)]
    security_returns = [
        0.0001 + 1.4 * benchmark_return + 0.001 * math.cos(index * 0.31)
        for index, benchmark_return in enumerate(benchmark_returns)
    ]
    benchmark = _market_path(start, benchmark_returns)
    security = _market_path(start, security_returns, volume=2_000_000)
    as_of_date = security[-1].observation_date

    signals, unavailable = calculate_direct_price_signals(
        security,
        benchmark,
        as_of_date,
        source_label="Daily prices",
        source_version="2026-02-05",
    )

    assert unavailable == {}
    assert signals["beta"].value == pytest.approx(1.4, abs=0.05)
    assert signals["residual_volatility"].value > 0
    assert signals["momentum"].value == pytest.approx(
        math.log(security[-22].adjusted_close / security[-253].adjusted_close)
    )
    expected_liquidity = math.log(security[-1].close * security[-1].volume)
    assert signals["liquidity"].value == pytest.approx(expected_liquidity, rel=0.03)
    assert signals["dividend_yield"].value == 0
    assert all(signal.tier == "direct_characteristic" for signal in signals.values())


def test_direct_dividend_yield_requires_full_window_and_adjusts_later_splits() -> None:
    start = date(2025, 1, 1)
    returns = [0.0] * 400
    benchmark = _market_path(start, [0.001 * math.sin(index) for index in range(400)])
    complete = _market_path(
        start,
        returns,
        dividends={100: 2.0, 350: 1.0},
        splits={200: 2.0},
    )
    as_of_date = complete[-1].observation_date

    signals, _ = calculate_direct_price_signals(
        complete,
        benchmark,
        as_of_date,
        source_label="Daily prices",
        source_version="v1",
    )
    short_signals, short_unavailable = calculate_direct_price_signals(
        complete[-300:],
        benchmark[-300:],
        as_of_date,
        source_label="Daily prices",
        source_version="v1",
    )

    assert signals["dividend_yield"].value == pytest.approx((2.0 / 2.0 + 1.0) / 100.0)
    assert "dividend_yield" not in short_signals
    assert short_unavailable["dividend_yield"].reason_code == "insufficient_price_history"


def test_unavailable_liquidity_preserves_observed_and_required_counts() -> None:
    start = date(2025, 1, 1)
    security = _market_path(start, [0.0] * 70, volume=1_000)
    security = [
        point if index >= 32 else replace(point, volume=0) for index, point in enumerate(security)
    ]
    benchmark = _market_path(start, [0.001 * math.sin(index) for index in range(70)])

    signals, unavailable = calculate_direct_price_signals(
        security,
        benchmark,
        security[-1].observation_date,
        source_label="Daily prices",
        source_version="v1",
    )

    assert "liquidity" not in signals
    liquidity = unavailable["liquidity"]
    assert liquidity.observation_count == 39
    assert liquidity.minimum_observation_count == 40
    assert liquidity.observation_start_date == security[-63].observation_date
    assert liquidity.observation_end_date == security[-1].observation_date
    assert "Observed 39 of the 40 required" in liquidity.reason


def test_returns_regression_uses_identical_intervals_and_maps_supported_loadings() -> None:
    start = date(2025, 1, 1)
    factors = _factor_path(start, 300)
    coefficients = (1.2, -0.7, 0.4, 0.8, 0.3, -0.5)
    security = _market_path(start, _returns_from_factors(factors, coefficients))
    as_of_date = security[-1].observation_date

    signals, unavailable = calculate_returns_based_signals(
        security,
        factors,
        as_of_date,
        source_label="FF5 plus momentum",
        source_version="through-2026",
    )

    assert unavailable == {}
    assert signals["beta"].value == pytest.approx(1.2, abs=1e-8)
    assert signals["size"].value == pytest.approx(0.7, abs=1e-8)
    assert signals["value"].value == pytest.approx(0.4, abs=1e-8)
    assert signals["quality"].value == pytest.approx(0.8, abs=1e-8)
    assert signals["momentum"].value == pytest.approx(-0.5, abs=1e-8)
    assert signals["residual_volatility"].value == pytest.approx(0.0, abs=1e-10)
    # The first factor row has no prior factor date with which to validate its interval.
    assert {signal.observation_count for signal in signals.values()} == {299}
    assert "growth" not in signals

    missing_date = factors[100].observation_date
    with_gap = [factor for factor in factors if factor.observation_date != missing_date]
    gap_signals, _ = calculate_returns_based_signals(
        security,
        with_gap,
        as_of_date,
        source_label="FF5 plus momentum",
        source_version="through-2026",
        minimum_observations=252,
    )
    # Removing one factor date invalidates that interval and the interval after the gap.
    assert {signal.observation_count for signal in gap_signals.values()} == {297}


def test_returns_regression_enforces_62_calendar_day_freshness() -> None:
    start = date(2025, 1, 1)
    factors = _factor_path(start, 300)
    security = _market_path(
        start,
        _returns_from_factors(factors, (1.1, -0.4, 0.3, 0.6, 0.2, -0.1)),
    )
    latest_date = security[-1].observation_date

    allowed, _ = calculate_returns_based_signals(
        security,
        factors,
        latest_date + timedelta(days=62),
        source_label="FF5 plus momentum",
        source_version="through-test",
    )
    stale, unavailable = calculate_returns_based_signals(
        security,
        factors,
        latest_date + timedelta(days=63),
        source_label="FF5 plus momentum",
        source_version="through-test",
    )

    assert set(allowed) == {
        "beta",
        "size",
        "momentum",
        "residual_volatility",
        "value",
        "quality",
    }
    assert stale == {}
    assert {signal.reason_code for signal in unavailable.values()} == {
        "stale_factor_return_history"
    }


def test_returns_regression_rejects_a_rank_deficient_factor_design() -> None:
    start = date(2025, 1, 1)
    factors = [
        PublicFactorObservation(
            observation_date=start + timedelta(days=index),
            market_excess=0.001,
            size=0.002,
            value=0.003,
            profitability=0.004,
            investment=0.005,
            risk_free=0.00001,
            momentum=0.006,
        )
        for index in range(1, 270)
    ]
    security = _market_path(start, [0.001] * len(factors))

    signals, unavailable = calculate_returns_based_signals(
        security,
        factors,
        security[-1].observation_date,
        source_label="FF5 plus momentum",
        source_version="rank-deficient",
    )

    assert signals == {}
    assert set(unavailable) == {
        "beta",
        "size",
        "momentum",
        "residual_volatility",
        "value",
        "quality",
    }
    assert {signal.reason_code for signal in unavailable.values()} == {"singular_factor_regression"}


def test_robust_normalization_enforces_minimum_degeneracy_and_winsorized_bounds() -> None:
    too_small = {f"S{index}": {"value": _raw_signal(index, float(index))} for index in range(4)}
    too_small_result = normalize_portfolio_signals(too_small)
    assert {
        signal.reason_code
        for signals in too_small_result.values()
        for signal in signals.values()
        if isinstance(signal, UnavailableFactorSignal)
    } == {"insufficient_normalization_cross_section"}

    degenerate = {f"S{index}": {"value": _raw_signal(index, 1.0)} for index in range(5)}
    degenerate_result = normalize_portfolio_signals(degenerate)
    assert {
        signal.reason_code
        for signals in degenerate_result.values()
        for signal in signals.values()
        if isinstance(signal, UnavailableFactorSignal)
    } == {"degenerate_normalization_cross_section"}

    raw_values = [float(index) for index in range(39)] + [1_000_000.0]
    cross_section = {
        f"S{index}": {"value": _raw_signal(index, value)} for index, value in enumerate(raw_values)
    }
    normalized = normalize_portfolio_signals(cross_section)
    scores = [float(normalized[symbol]["value"].value) for symbol in normalized]
    assert min(scores) >= -3
    assert max(scores) <= 3
    assert normalized["S39"]["value"].raw_value == 1_000_000.0  # type: ignore[union-attr]
    assert normalized["S39"]["value"].value < 3  # type: ignore[union-attr]
    assert normalized["S39"]["value"].value == normalized["S38"]["value"].value


class _SyntheticPriceSource:
    def __init__(self, points: dict[str, list[MarketObservation]]) -> None:
        self._points = points

    def fetch_daily_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[MarketObservation]:
        del start_date, end_date
        return self._points[symbol]


class _SyntheticReturnSource:
    def __init__(self, dataset: PublicFactorDataset) -> None:
        self._dataset = dataset

    def fetch_daily_factors(self) -> PublicFactorDataset:
        return self._dataset


class _SyntheticInstrumentSource:
    def fetch_instruments(self, as_of_date: date) -> dict[str, TiingoAsset]:
        del as_of_date
        return {
            "AAA": TiingoAsset("AAA", "equity", date(2000, 1, 1), None),
            "BBB": TiingoAsset("BBB", "fund", date(2000, 1, 1), None),
            "EEE": TiingoAsset("EEE", "unknown", date(2000, 1, 1), None),
        }


def test_public_source_provider_compiles_tiered_schema_with_conservative_mapping() -> None:
    start = date(2025, 1, 1)
    factors = _factor_path(start, 400)
    retrieved_at = datetime(2026, 2, 5, 12, tzinfo=UTC)
    dataset = PublicFactorDataset(
        points=factors,
        source_version="ff5_momentum_through_test",
        as_of_date=factors[-1].observation_date,
        retrieved_at=retrieved_at,
    )
    benchmark = _market_path(
        start,
        [factor.risk_free + factor.market_excess for factor in factors],
        starting_price=200,
        volume=5_000_000,
    )
    symbols = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    points: dict[str, list[MarketObservation]] = {"SPY": benchmark}
    for index, symbol in enumerate(symbols):
        coefficients = (
            0.7 + index * 0.2,
            -0.8 + index * 0.3,
            -0.4 + index * 0.25,
            0.1 + index * 0.2,
            0.05 + index * 0.07,
            -0.6 + index * 0.25,
        )
        points[symbol] = _market_path(
            start,
            _returns_from_factors(factors, coefficients),
            starting_price=50 + index * 10,
            volume=1_000_000 * (index + 1),
            dividends={350: index * 0.1},
        )

    request = FactorProviderRequest(
        as_of_date=factors[-1].observation_date,
        holdings=[
            {"symbol": "AAA", "name": "Alpha", "security_type": "Margin"},
            {"symbol": "BBB", "name": "Bravo", "security_type": "Margin"},
            {"symbol": "CCC", "name": "Charlie", "security_type": "Margin"},
            {"symbol": "DDD", "name": "Delta", "security_type": "ETF"},
            {"symbol": "EEE", "name": "Echo", "security_type": "Margin"},
        ],
    )
    provider = PublicSourceFactorEvidenceProvider(
        "server-secret",
        price_source=_SyntheticPriceSource(points),
        return_source=_SyntheticReturnSource(dataset),
        instrument_source=_SyntheticInstrumentSource(),
        max_workers=2,
        clock=lambda: retrieved_at,
    )

    evidence = provider.fetch_factor_model(request)

    assert evidence.schema_version == 2
    assert evidence.model_id == "style_factor_proxy_v3"
    assert evidence.benchmark == "Current portfolio cross-section with SPY market reference"
    assert "Portfolio-relative" in evidence.centering
    assert [profile.symbol for profile in evidence.profiles] == symbols
    assert {profile.instrument_kind for profile in evidence.profiles} == {
        "equity",
        "fund",
        "unknown",
    }
    kinds = {profile.symbol: profile.instrument_kind for profile in evidence.profiles}
    assert kinds == {
        "AAA": "equity",
        "BBB": "fund",
        "CCC": "unknown",
        "DDD": "fund",
        "EEE": "unknown",
    }
    for profile in evidence.profiles:
        estimates = {estimate.key: estimate for estimate in profile.factor_estimates}
        assert len(estimates) == 10
        assert estimates["beta"].tier == "direct_characteristic"
        assert estimates["size"].tier == "returns_based"
        assert estimates["value"].tier == "returns_based"
        assert estimates["quality"].tier == "returns_based"
        assert estimates["growth"].tier == "unavailable"
        assert estimates["growth"].reason_code == "no_reliable_public_mapping"
        assert estimates["leverage"].tier == "unavailable"
        assert profile.exposures is None

    manifest_labels = {source.source_label for source in evidence.source_manifest}
    assert manifest_labels == {
        TIINGO_SOURCE_LABEL,
        FRENCH_SOURCE_LABEL,
        POLICY_SOURCE_LABEL,
    }
    french_manifest = next(
        source for source in evidence.source_manifest if source.source_label == FRENCH_SOURCE_LABEL
    )
    assert french_manifest.source_version == "ff5_momentum_through_test"
    assert french_manifest.as_of_date == factors[-1].observation_date
    assert french_manifest.retrieved_at == retrieved_at


def test_public_source_provider_uses_snapshot_eligible_french_manifest_date() -> None:
    start = date(2024, 1, 1)
    factors = _factor_path(start, 420)
    snapshot_date = factors[349].observation_date
    retrieved_at = datetime(2026, 2, 5, 12, tzinfo=UTC)
    dataset = PublicFactorDataset(
        points=factors,
        source_version="ff5_momentum_through_future_archive",
        as_of_date=factors[-1].observation_date,
        retrieved_at=retrieved_at,
    )
    points: dict[str, list[MarketObservation]] = {
        "SPY": _market_path(
            start,
            [factor.risk_free + factor.market_excess for factor in factors],
        )
    }
    symbols = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    for index, symbol in enumerate(symbols):
        points[symbol] = _market_path(
            start,
            _returns_from_factors(
                factors,
                (
                    0.8 + index * 0.1,
                    -0.5 + index * 0.2,
                    -0.2 + index * 0.1,
                    0.2 + index * 0.1,
                    0.1,
                    -0.3 + index * 0.1,
                ),
            ),
            volume=1_000_000 * (index + 1),
        )
    request = FactorProviderRequest(
        as_of_date=snapshot_date,
        holdings=[
            {"symbol": symbol, "name": symbol, "security_type": "Stock"} for symbol in symbols
        ],
    )
    provider = PublicSourceFactorEvidenceProvider(
        "server-secret",
        price_source=_SyntheticPriceSource(points),
        return_source=_SyntheticReturnSource(dataset),
        instrument_source=_SyntheticInstrumentSource(),
        max_workers=2,
        clock=lambda: retrieved_at,
    )

    evidence = provider.fetch_factor_model(request)
    validate_factor_evidence(evidence)

    assert dataset.as_of_date > snapshot_date
    french_manifest = next(
        source for source in evidence.source_manifest if source.source_label == FRENCH_SOURCE_LABEL
    )
    assert french_manifest.as_of_date == snapshot_date
    assert all(
        estimate.observation_end_date is None or estimate.observation_end_date <= snapshot_date
        for profile in evidence.profiles
        for estimate in profile.factor_estimates
    )


def test_public_source_provider_deadline_is_wall_bounded_and_stops_new_price_calls() -> None:
    calls: list[str] = []

    class SlowPriceSource:
        def fetch_daily_prices(
            self,
            symbol: str,
            start_date: date,
            end_date: date,
        ) -> list[MarketObservation]:
            del start_date, end_date
            if symbol == "SPY":
                return []
            calls.append(symbol)
            time.sleep(0.12)
            return []

    class MissingReturnSource:
        def fetch_daily_factors(self) -> PublicFactorDataset:
            raise FactorProviderError("source_unavailable", "Synthetic source unavailable")

    class EmptyInstrumentSource:
        def fetch_instruments(self, as_of_date: date) -> dict[str, TiingoAsset]:
            del as_of_date
            return {}

    request = FactorProviderRequest(
        as_of_date=date(2026, 1, 31),
        holdings=[
            {"symbol": symbol, "name": symbol, "security_type": "Stock"}
            for symbol in ("AAA", "BBB", "CCC")
        ],
    )
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(500))) as client:
        provider = PublicSourceFactorEvidenceProvider(
            "server-secret",
            price_source=SlowPriceSource(),
            return_source=MissingReturnSource(),
            instrument_source=EmptyInstrumentSource(),
            client=client,
            deadline_seconds=0.05,
            max_workers=1,
        )
        started = time.monotonic()
        with pytest.raises(FactorProviderError) as error:
            provider.fetch_factor_model(request)
        elapsed = time.monotonic() - started
        time.sleep(0.20)

    assert error.value.code == "public_source_deadline_exceeded"
    assert error.value.retryable is True
    assert elapsed < 0.20
    assert len(calls) <= 1
    assert set(calls) <= {"AAA"}
