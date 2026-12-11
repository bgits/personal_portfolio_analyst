"""Documented corrections to individual provider distribution records.

Each correction is a reviewed, visible override of one provider record that an independent
issuer document contradicts. Corrections are applied only to adjusted-close series fetched for
operator-configured demo allocations; they never rewrite bundled snapshots or observed account
data, and every applied correction is disclosed on the dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from portfolio_analyst.types import BenchmarkPricePoint

from app.market_data.tiingo import AdjustedCloseProvider


@dataclass(frozen=True)
class DistributionRecordCorrection:
    symbol: str
    provider_ex_date: date
    provider_amount: float
    provider_close_on_ex_date: float
    corrected_ex_date: date
    corrected_amount: float
    corrected_close_on_ex_date: float
    source_label: str
    source_url: str

    def __post_init__(self) -> None:
        if self.corrected_ex_date < self.provider_ex_date:
            raise ValueError("A corrected ex-date must not precede the provider ex-date")
        for value in (
            self.provider_amount,
            self.provider_close_on_ex_date,
            self.corrected_amount,
            self.corrected_close_on_ex_date,
        ):
            if value <= 0:
                raise ValueError("Distribution correction amounts and closes must be positive")

    @property
    def provider_factor(self) -> float:
        return self.provider_close_on_ex_date / (
            self.provider_close_on_ex_date + self.provider_amount
        )

    @property
    def corrected_factor(self) -> float:
        return self.corrected_close_on_ex_date / (
            self.corrected_close_on_ex_date + self.corrected_amount
        )

    def apply(self, points: list[BenchmarkPricePoint]) -> list[BenchmarkPricePoint]:
        """Re-adjust a provider-adjusted close series using the corrected record.

        The provider scales every close before its ex-date by ``provider_factor``. The
        corrected series scales every close before ``corrected_ex_date`` by
        ``corrected_factor`` instead, so dates between the two ex-dates gain the corrected
        factor and earlier dates swap one factor for the other.
        """

        ratio = self.corrected_factor / self.provider_factor
        output: list[BenchmarkPricePoint] = []
        for point in points:
            if point.price_date < self.provider_ex_date:
                multiplier = ratio
            elif point.price_date < self.corrected_ex_date:
                multiplier = self.corrected_factor
            else:
                multiplier = 1.0
            output.append(
                point.model_copy(update={"adjusted_close": point.adjusted_close * multiplier})
            )
        return output

    def disclosure(self) -> str:
        return (
            f"{self.symbol}: the provider recorded a {self.provider_amount:.2f} per-share "
            f"distribution on {self.provider_ex_date.isoformat()}; the adjusted history uses the "
            f"issuer's published {self.corrected_amount:.2f} figure applied on "
            f"{self.corrected_ex_date.isoformat()}, the first date the provider's net asset "
            f"value reflects it ({self.source_label})."
        )


# Tiingo (and Alpha Vantage) carry a 5.43 distribution for BPLSX on 2024-12-13. Boston Partners'
# final 2024 capital-gain notice lists 2.71 per share for the institutional class with the same
# ex-date, and the provider's net asset value does not reflect the payout until 2024-12-16.
DISTRIBUTION_RECORD_CORRECTIONS: tuple[DistributionRecordCorrection, ...] = (
    DistributionRecordCorrection(
        symbol="BPLSX",
        provider_ex_date=date(2024, 12, 13),
        provider_amount=5.42798594,
        provider_close_on_ex_date=15.38,
        corrected_ex_date=date(2024, 12, 16),
        corrected_amount=2.71,
        corrected_close_on_ex_date=12.60,
        source_label="Boston Partners 2024 final capital gain distributions",
        source_url=(
            "https://bostonpartners.com/uploads/2024/12/"
            "6a90ad46be706c82555fd6c9ea3d7cd2/bp-funds-2024-final-cap-gain-dist.pdf"
        ),
    ),
)


def corrections_for_symbol(
    symbol: str,
    corrections: tuple[DistributionRecordCorrection, ...] = DISTRIBUTION_RECORD_CORRECTIONS,
) -> tuple[DistributionRecordCorrection, ...]:
    return tuple(item for item in corrections if item.symbol == symbol.upper())


class CorrectedAdjustedCloseProvider:
    """Wrap a provider and apply documented record corrections to what it returns."""

    def __init__(
        self,
        inner: AdjustedCloseProvider,
        corrections: tuple[DistributionRecordCorrection, ...] = DISTRIBUTION_RECORD_CORRECTIONS,
    ) -> None:
        self._inner = inner
        self._corrections = corrections
        self.provider_name = inner.provider_name

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        points = self._inner.fetch_adjusted_closes(symbol, start_date, end_date)
        for correction in corrections_for_symbol(symbol, self._corrections):
            points = correction.apply(points)
        return points
