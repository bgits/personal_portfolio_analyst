from collections.abc import Collection
from datetime import date

from portfolio_analyst.types import (
    FactorExposureVector,
    FactorModelEvidence,
    SecurityFactorProfile,
    ValidationIssue,
)

DEMO_SNAPSHOT_DATE = date(2026, 7, 10)
DEMO_PORTFOLIO_NAME = "demo high sharpe + return"
HIGH_RETURN_LOW_SHARPE_DEMO_NAME = "Demo High Return Low Sharpe"
LEGACY_DEMO_PORTFOLIO_NAME = "Illustrative growth portfolio"


def demo_factor_model(
    holding_symbols: Collection[str] | None = None,
) -> FactorModelEvidence:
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
    selected_holdings = set(holding_symbols) if holding_symbols is not None else None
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
            if profile_kind != "holding" or selected_holdings is None or symbol in selected_holdings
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
