import hashlib
import json

from portfolio_analyst.types import Holding, PortfolioRecord


def holdings_fingerprint(portfolio: PortfolioRecord, holdings: list[Holding]) -> str:
    """Hash every portfolio field that normalized factor evidence is allowed to depend on."""

    normalized = {
        "snapshot_date": portfolio.snapshot_date.isoformat(),
        "holdings": [
            {
                "symbol": holding.symbol.upper(),
                "name": holding.name,
                "quantity": holding.quantity,
                "market_value": holding.market_value,
                "security_type": holding.security_type,
                "source_security_type": holding.source_security_type,
                "price_as_of": (holding.price_as_of.isoformat() if holding.price_as_of else None),
                "supported": holding.supported,
            }
            for holding in sorted(holdings, key=lambda item: item.symbol.upper())
        ],
    }
    encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()
