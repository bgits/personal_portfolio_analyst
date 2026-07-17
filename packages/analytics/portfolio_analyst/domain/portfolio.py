from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from portfolio_analyst.types import Holding


@dataclass(frozen=True)
class PortfolioSnapshot:
    """A holding collection that satisfies allocation-level domain invariants."""

    holdings: tuple[Holding, ...]
    positive_holdings: tuple[Holding, ...]
    total_value: float
    weights: Mapping[str, float]

    @classmethod
    def from_holdings(cls, holdings: Sequence[Holding]) -> PortfolioSnapshot:
        normalized_symbols = [holding.symbol.strip().upper() for holding in holdings]
        if any(not symbol for symbol in normalized_symbols):
            raise ValueError("A portfolio snapshot cannot contain a blank holding symbol")
        if len(normalized_symbols) != len(set(normalized_symbols)):
            raise ValueError("A portfolio snapshot cannot contain duplicate holding symbols")
        positive = tuple(holding for holding in holdings if holding.market_value > 0)
        if not positive:
            raise ValueError("A portfolio snapshot requires positive holding value")
        total_value = float(sum(holding.market_value for holding in positive))
        weights = MappingProxyType(
            {holding.symbol: holding.market_value / total_value for holding in positive}
        )
        return cls(
            holdings=tuple(holdings),
            positive_holdings=positive,
            total_value=total_value,
            weights=weights,
        )
