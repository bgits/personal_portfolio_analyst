from datetime import date, timedelta
from decimal import Decimal
from math import cos, sin

from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.types import (
    DailyAccountValue,
    DailyReturnSeries,
    FactorExposureVector,
    FactorModelEvidence,
    HistoryPeriod,
    Holding,
    SecurityFactorProfile,
    ValidationIssue,
)


def demo_holdings() -> list[Holding]:
    rows = [
        ("SEZL", "Sezzle Inc", 350.0, 293.14, 102_600.0, 45_000.0, "Stock"),
        ("CLS", "Celestica Inc", 280.0, 135.71, 38_000.0, 19_000.0, "Stock"),
        ("VTI", "Vanguard Total Stock Market ETF", 180.0, 316.67, 57_000.0, 44_000.0, "ETF"),
        ("VXUS", "Vanguard Total International Stock ETF", 540.0, 70.37, 38_000.0, 34_000.0, "ETF"),
        ("MSFT", "Microsoft Corp", 61.0, 498.36, 30_400.0, 18_000.0, "Stock"),
        ("BRK.B", "Berkshire Hathaway Class B", 54.0, 492.59, 26_600.0, 20_000.0, "Stock"),
        ("AVGO", "Broadcom Inc", 81.0, 281.48, 22_800.0, 13_000.0, "Stock"),
        ("SPAXX", "Fidelity Government Money Market", 19_000.0, 1.0, 19_000.0, 19_000.0, "Cash"),
        ("QQQ", "Invesco QQQ Trust", 80.0, 570.0, 45_600.0, 31_000.0, "ETF"),
    ]
    return [
        Holding(
            symbol=symbol,
            name=name,
            quantity=quantity,
            price=price,
            market_value=value,
            cost_basis=cost,
            security_type=security_type,
            price_as_of=date(2026, 7, 10),
        )
        for symbol, name, quantity, price, value, cost, security_type in rows
    ]


def demo_factor_model() -> FactorModelEvidence:
    rows = [
        (
            "SEZL",
            "Sezzle Inc",
            "holding",
            "Financials",
            "Fintech & payments",
            "United States",
            (1.20, -0.20, 1.00, 2.00, 0.50, -1.50, 2.00, -0.50, 1.50, -1.00),
        ),
        (
            "CLS",
            "Celestica Inc",
            "holding",
            "Information technology",
            "Electronic manufacturing",
            "Canada",
            (1.30, 0.80, 0.80, 1.30, 1.20, 0.20, 1.20, 0.80, 0.20, -0.50),
        ),
        (
            "VTI",
            "Vanguard Total Stock Market ETF",
            "holding",
            "Diversified core",
            "Diversified core",
            "United States",
            (0.00, 0.30, 0.00, -0.80, 1.50, 0.00, 0.00, 0.20, 0.00, 0.00),
        ),
        (
            "VXUS",
            "Vanguard Total International Stock ETF",
            "holding",
            "Diversified core",
            "Diversified core",
            "Global ex-U.S.",
            (-0.10, 0.20, 0.00, -0.60, 1.10, 0.30, -0.20, 0.10, 0.00, 0.50),
        ),
        (
            "MSFT",
            "Microsoft Corp",
            "holding",
            "Information technology",
            "Enterprise software",
            "United States",
            (0.30, 1.40, 0.40, -0.20, 1.50, -0.50, 1.20, 1.00, -0.50, 0.00),
        ),
        (
            "BRK.B",
            "Berkshire Hathaway Class B",
            "holding",
            "Financials",
            "Insurance & asset management",
            "United States",
            (0.10, 1.40, -0.10, -0.50, 1.50, 1.00, -0.50, 1.20, -0.30, 0.30),
        ),
        (
            "AVGO",
            "Broadcom Inc",
            "holding",
            "Information technology",
            "Semiconductors",
            "United States",
            (0.70, 1.20, 0.50, 0.20, 1.40, -0.20, 1.20, 0.80, 0.20, 0.10),
        ),
        (
            "SPAXX",
            "Fidelity Government Money Market",
            "holding",
            "Cash",
            "Cash",
            "United States",
            (0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00),
        ),
        (
            "QQQ",
            "Invesco QQQ Trust",
            "holding",
            "Diversified core",
            "Growth index",
            "United States",
            (0.40, 1.00, 0.60, 0.10, 1.50, -0.80, 1.20, 0.80, -0.30, -0.20),
        ),
        (
            "CORE_US",
            "Broad U.S. equity",
            "completion_sleeve",
            "Diversified core",
            "Diversified core",
            "United States",
            (0.00, 0.30, 0.00, -0.80, 1.50, 0.00, 0.00, 0.20, 0.00, 0.00),
        ),
        (
            "CORE_DEV",
            "Developed ex-U.S. equity",
            "completion_sleeve",
            "Diversified core",
            "Diversified core",
            "Developed ex-U.S.",
            (-0.10, 0.20, 0.00, -0.60, 1.10, 0.30, -0.20, 0.10, 0.00, 0.50),
        ),
        (
            "CORE_EM",
            "Emerging-markets equity",
            "completion_sleeve",
            "Diversified core",
            "Diversified core",
            "Emerging markets",
            (0.30, -0.20, 0.00, 0.00, 0.50, 0.40, 0.20, -0.20, 0.10, 0.30),
        ),
        (
            "CORE_QUALITY",
            "Global low-volatility / quality",
            "completion_sleeve",
            "Diversified core",
            "Diversified core",
            "Global",
            (-1.00, 0.50, -0.20, -1.50, 1.30, 0.20, -0.30, 1.50, -0.80, 0.60),
        ),
        (
            "CORE_VALUE",
            "Global value",
            "completion_sleeve",
            "Diversified core",
            "Diversified core",
            "Global",
            (0.00, 0.10, -0.20, -0.30, 1.20, 1.50, -1.00, 0.00, 0.10, 1.00),
        ),
    ]
    factor_keys = (
        "beta",
        "size",
        "momentum",
        "residual_volatility",
        "liquidity",
        "value",
        "growth",
        "quality",
        "leverage",
        "dividend_yield",
    )
    return FactorModelEvidence(
        model_id="style_factor_proxy_v1",
        source_label="Synthetic illustrative factor profiles",
        as_of_date=date(2026, 7, 10),
        benchmark="Illustrative broad global equity policy benchmark",
        centering="Synthetic approximately benchmark-centered exposure units",
        origin="synthetic_demo",
        profiles=[
            SecurityFactorProfile(
                symbol=symbol,
                name=name,
                profile_kind=profile_kind,
                sector=sector,
                theme=theme,
                country=country,
                exposures=FactorExposureVector(**dict(zip(factor_keys, values, strict=True))),
            )
            for symbol, name, profile_kind, sector, theme, country, values in rows
        ],
    )


def demo_history() -> list[HistoryPeriod]:
    data = [
        ("2025-07-31", 307_500, 315_900, 2_000, 0, 0.021),
        ("2025-08-31", 315_900, 319_400, 0, 1_000, 0.014),
        ("2025-09-30", 319_400, 326_800, 2_500, 0, 0.017),
        ("2025-10-31", 326_800, 333_100, 0, 0, 0.018),
        ("2025-11-30", 333_100, 329_000, 0, 0, -0.009),
        ("2025-12-31", 329_000, 341_500, 3_000, 0, 0.025),
        ("2026-01-31", 341_500, 347_700, 0, 0, 0.016),
        ("2026-02-28", 347_700, 342_600, 0, 0, -0.012),
        ("2026-03-31", 342_600, 354_300, 2_000, 0, 0.022),
        ("2026-04-30", 354_300, 361_900, 0, 0, 0.019),
        ("2026-05-31", 361_900, 372_400, 2_500, 0, 0.021),
        ("2026-06-30", 372_400, 380_000, 0, 0, 0.018),
    ]
    return [
        HistoryPeriod(
            period_end=date.fromisoformat(period_end),
            beginning_value=beginning,
            ending_value=ending,
            contributions=contribution,
            withdrawals=withdrawal,
            benchmark_return=benchmark,
        )
        for period_end, beginning, ending, contribution, withdrawal, benchmark in data
    ]


def demo_daily_returns() -> DailyReturnSeries:
    current_date = date(2023, 7, 3)
    end_date = date(2026, 7, 10)
    dates: list[date] = []
    while current_date <= end_date:
        if current_date.weekday() < 5:
            dates.append(current_date)
        current_date += timedelta(days=1)

    wealth_path = [1.0]
    for index in range(1, len(dates)):
        return_value = 0.00042 + 0.0038 * sin(index * 0.19) + 0.0024 * cos(index * 0.047)
        if 180 <= index < 198:
            return_value -= 0.0065
        if 430 <= index < 452:
            return_value -= 0.008
        if 650 <= index < 660:
            return_value -= 0.005
        wealth_path.append(wealth_path[-1] * (1.0 + return_value))

    scale = 380_000 / wealth_path[-1]
    values = [
        DailyAccountValue(
            valuation_date=valuation_date,
            account_value=Decimal(f"{wealth * scale:.2f}"),
        )
        for valuation_date, wealth in zip(dates, wealth_path, strict=True)
    ]
    result = calculate_daily_return_series(values, [], flow_review_complete=True)
    if not result.available:
        raise RuntimeError("Synthetic daily return history failed deterministic validation")
    return result.model_copy(
        update={
            "detail": (
                "Synthetic illustrative history; no customer values or returns are used. "
                + result.detail
            )
        }
    )


def demo_issues() -> list[ValidationIssue]:
    return [
        ValidationIssue(
            code="illustrative_data",
            severity="low",
            message="This portfolio is synthetic and exists only to demonstrate the interface.",
        )
    ]
