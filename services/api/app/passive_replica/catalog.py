from portfolio_analyst.types import PassiveReplicaCatalogItem

PASSIVE_REPLICA_CATALOG_VERSION = "us_equity_index_proxies_v1"

PASSIVE_REPLICA_CATALOG: tuple[PassiveReplicaCatalogItem, ...] = (
    PassiveReplicaCatalogItem(
        symbol="SPY",
        name="State Street SPDR S&P 500 ETF Trust",
        category="U.S. large-cap broad market",
        sponsor="State Street",
        tracked_exposure="S&P 500 Index large-cap U.S. equity exposure",
        official_url=(
            "https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy"
        ),
    ),
    PassiveReplicaCatalogItem(
        symbol="IWM",
        name="iShares Russell 2000 ETF",
        category="U.S. small-cap broad market",
        sponsor="iShares",
        tracked_exposure="Russell 2000 Index small-cap U.S. equity exposure",
        official_url="https://www.ishares.com/us/products/239710/IWM",
    ),
    PassiveReplicaCatalogItem(
        symbol="IVE",
        name="iShares S&P 500 Value ETF",
        category="U.S. large-cap value",
        sponsor="iShares",
        tracked_exposure="S&P 500 Value Index equity exposure",
        official_url=("https://www.ishares.com/us/products/239728/ishares-sp-500-value-etf"),
    ),
    PassiveReplicaCatalogItem(
        symbol="IVW",
        name="iShares S&P 500 Growth ETF",
        category="U.S. large-cap growth",
        sponsor="iShares",
        tracked_exposure="S&P 500 Growth Index equity exposure",
        official_url=("https://www.ishares.com/us/products/239725/ishares-sp-500-growth-etf"),
    ),
    PassiveReplicaCatalogItem(
        symbol="QUAL",
        name="iShares MSCI USA Quality Factor ETF",
        category="U.S. quality factor",
        sponsor="iShares",
        tracked_exposure="U.S. equity quality characteristics defined by its tracked index",
        official_url="https://www.ishares.com/us/products/256101/QUAL",
    ),
    PassiveReplicaCatalogItem(
        symbol="MTUM",
        name="iShares MSCI USA Momentum Factor ETF",
        category="U.S. momentum factor",
        sponsor="iShares",
        tracked_exposure="U.S. equity momentum characteristics defined by its tracked index",
        official_url=(
            "https://www.ishares.com/us/products/251614/ishares-msci-usa-momentum-factor-etf"
        ),
    ),
    PassiveReplicaCatalogItem(
        symbol="USMV",
        name="iShares MSCI USA Min Vol Factor ETF",
        category="U.S. minimum-volatility factor",
        sponsor="iShares",
        tracked_exposure="Lower-volatility U.S. equity characteristics defined by its index",
        official_url=(
            "https://www.ishares.com/us/products/239695/ishares-msci-minimum-volatility-etf"
        ),
    ),
    PassiveReplicaCatalogItem(
        symbol="VYM",
        name="Vanguard High Dividend Yield ETF",
        category="U.S. high-dividend equity",
        sponsor="Vanguard",
        tracked_exposure="FTSE High Dividend Yield Index equity exposure",
        official_url=(
            "https://advisors.vanguard.com/investments/products/vym/"
            "vanguard-high-dividend-yield-etf.html"
        ),
    ),
)
