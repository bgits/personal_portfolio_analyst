from datetime import date

from portfolio_analyst.types import (
    FactorExposureVector,
    FactorModelEvidence,
    Holding,
    SecurityFactorProfile,
    ValidationIssue,
)

DEMO_SNAPSHOT_DATE = date(2026, 7, 10)
DEMO_PORTFOLIO_NAME = "demo high sharpe + return"
LEGACY_DEMO_PORTFOLIO_NAME = "Illustrative growth portfolio"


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
            price_as_of=DEMO_SNAPSHOT_DATE,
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


def demo_issues() -> list[ValidationIssue]:
    return [
        ValidationIssue(
            code="illustrative_data",
            severity="low",
            message=(
                "This portfolio is illustrative and exists only to demonstrate the interface."
            ),
        )
    ]
