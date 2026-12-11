from datetime import date

import pytest
from app.market_data.corrections import (
    DISTRIBUTION_RECORD_CORRECTIONS,
    CorrectedAdjustedCloseProvider,
    DistributionRecordCorrection,
    corrections_for_symbol,
)
from portfolio_analyst.types import BenchmarkPricePoint


def _points(rows: list[tuple[date, float]]) -> list[BenchmarkPricePoint]:
    return [BenchmarkPricePoint(price_date=day, adjusted_close=close) for day, close in rows]


def _correction() -> DistributionRecordCorrection:
    return DistributionRecordCorrection(
        symbol="BPLSX",
        provider_ex_date=date(2024, 12, 13),
        provider_amount=5.42798594,
        provider_close_on_ex_date=15.38,
        corrected_ex_date=date(2024, 12, 16),
        corrected_amount=2.71,
        corrected_close_on_ex_date=12.60,
        source_label="issuer notice",
        source_url="https://example.invalid/notice",
    )


def test_correction_removes_the_spurious_spike_and_keeps_later_prices() -> None:
    correction = _correction()
    # Provider-adjusted closes observed from Tiingo around the record.
    provider = _points(
        [
            (date(2024, 12, 12), 10.5922),
            (date(2024, 12, 13), 14.2379),
            (date(2024, 12, 16), 11.6643),
            (date(2024, 12, 17), 11.5902),
        ]
    )

    corrected = correction.apply(provider)

    closes = [point.adjusted_close for point in corrected]
    returns = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
    # Raw closes were 15.48 -> 15.38 -> 12.60 -> 12.52 with the 2.71 payout reflected on 12-16.
    assert returns[0] == pytest.approx(15.38 / 15.48 - 1, abs=1e-4)
    assert returns[1] == pytest.approx((12.60 + 2.71) / 15.38 - 1, abs=1e-4)
    assert returns[2] == pytest.approx(12.52 / 12.60 - 1, abs=1e-4)
    assert closes[2] == provider[2].adjusted_close
    assert closes[3] == provider[3].adjusted_close
    assert all(abs(value) < 0.02 for value in returns)


def test_correction_is_applied_only_to_its_symbol_through_the_provider_wrapper() -> None:
    class _Inner:
        provider_name = "stub"

        def fetch_adjusted_closes(self, symbol, start_date, end_date):
            return _points([(date(2024, 12, 12), 10.0), (date(2024, 12, 16), 10.0)])

    wrapped = CorrectedAdjustedCloseProvider(_Inner(), (_correction(),))
    assert wrapped.provider_name == "stub"
    untouched = wrapped.fetch_adjusted_closes("AQMIX", date(2024, 1, 1), date(2024, 12, 31))
    assert [point.adjusted_close for point in untouched] == [10.0, 10.0]
    corrected = wrapped.fetch_adjusted_closes("bplsx", date(2024, 1, 1), date(2024, 12, 31))
    assert corrected[0].adjusted_close != 10.0
    assert corrected[1].adjusted_close == 10.0


def test_registered_corrections_are_documented_and_validated() -> None:
    assert corrections_for_symbol("BPLSX") == DISTRIBUTION_RECORD_CORRECTIONS
    for item in DISTRIBUTION_RECORD_CORRECTIONS:
        assert item.source_url.startswith("https://")
        assert "2.71" in item.disclosure()
    with pytest.raises(ValueError, match="must not precede"):
        DistributionRecordCorrection(
            symbol="X",
            provider_ex_date=date(2024, 12, 16),
            provider_amount=1.0,
            provider_close_on_ex_date=10.0,
            corrected_ex_date=date(2024, 12, 13),
            corrected_amount=1.0,
            corrected_close_on_ex_date=10.0,
            source_label="s",
            source_url="https://example.invalid",
        )
