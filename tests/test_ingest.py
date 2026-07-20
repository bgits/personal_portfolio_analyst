import csv
import io
from itertools import permutations
from pathlib import Path

import pytest
from portfolio_analyst.ingest.fidelity import (
    parse_fidelity_position_files,
    parse_fidelity_positions,
)
from portfolio_analyst.ingest.history import parse_monthly_history

ROOT = Path(__file__).resolve().parents[1]


def test_fidelity_fixture_normalizes_positions() -> None:
    content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_text()

    holdings, issues = parse_fidelity_positions(content)

    assert len(holdings) == 9
    assert sum(item.market_value for item in holdings) == pytest.approx(380_000)
    assert holdings[0].symbol == "SEZL"
    assert holdings[0].price_as_of.isoformat() == "2026-07-10"
    assert holdings[0].source_security_type == "Stock"
    assert next(item for item in holdings if item.symbol == "SPAXX").security_type == "Cash"
    assert issues == []


def test_fidelity_positions_are_case_format_and_column_order_independent() -> None:
    fields = {
        "security-description": "Synthetic holding",
        "CURRENT_VALUE ($)": "$100.00",
        "ticker": "AAA",
        "Cost Basis Total ($)": "$80.00",
        "Qty": "2",
    }

    for order in permutations(fields):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(order)
        writer.writerow([fields[field] for field in order])

        holdings, issues = parse_fidelity_positions(output.getvalue())

        assert len(holdings) == 1
        assert holdings[0].symbol == "AAA"
        assert holdings[0].name == "Synthetic holding"
        assert holdings[0].quantity == 2
        assert holdings[0].market_value == 100
        assert holdings[0].cost_basis == 80
        assert issues == []


@pytest.mark.parametrize(
    "header",
    [
        "Account Number,Account Name,Symbol,Description,Quantity,Last Price,Current Value",
        "Account number,Account name,Symbol,Description,Quantity,Last price,Current value",
    ],
)
def test_fidelity_positions_accept_observed_title_to_sentence_case_change(header: str) -> None:
    content = f"""{header}
Synthetic account,Synthetic name,AAA,Synthetic holding,2,$50,$100
"""

    holdings, issues = parse_fidelity_positions(content)

    assert len(holdings) == 1
    assert holdings[0].symbol == "AAA"
    assert holdings[0].price == 50
    assert holdings[0].market_value == 100
    assert [issue.code for issue in issues] == ["partial_cost_basis"]


def test_fidelity_positions_tolerate_bom_preamble_and_additive_columns() -> None:
    content = """\ufeffAccount number,Synthetic account
Unrecognized note,Synthetic export
Ignored future field,Current Value,Symbol
future-value,$100,AAA
"""

    holdings, issues = parse_fidelity_positions(content)

    assert [holding.symbol for holding in holdings] == ["AAA"]
    assert holdings[0].market_value == 100
    assert [issue.code for issue in issues] == ["partial_cost_basis"]


@pytest.mark.parametrize(
    "header",
    [
        "Symbol,symbol,Current Value",
        "Symbol,Current Value,Market Value",
    ],
)
def test_fidelity_positions_reject_ambiguous_normalized_headers(header: str) -> None:
    with pytest.raises(ValueError, match="duplicate column headers|multiple columns"):
        parse_fidelity_positions(f"{header}\nAAA,AAA,$100\n")


def test_fidelity_positions_reject_malformed_holding_row_width() -> None:
    content = """Symbol,Description,Current Value
AAA,Synthetic holding,$100,unexpected
"""

    with pytest.raises(ValueError, match="does not match the header column count"):
        parse_fidelity_positions(content)


def test_fidelity_duplicate_symbols_are_aggregated_and_reported() -> None:
    content = """Symbol,Description,Quantity,Current Value,Cost Basis Total
VTI,Vanguard ETF,2,$200,$150
VTI,Vanguard ETF,3,$300,$250
"""

    holdings, issues = parse_fidelity_positions(content)

    assert len(holdings) == 1
    assert holdings[0].quantity == 5
    assert holdings[0].market_value == 500
    assert holdings[0].cost_basis == 400
    assert [issue.code for issue in issues] == ["duplicate_symbol_aggregated"]


def test_multiple_fidelity_position_files_are_combined() -> None:
    first = """Symbol,Description,Quantity,Current Value,Cost Basis Total
AAA,Synthetic A,2,$200,$150
"""
    second = """Symbol,Description,Quantity,Current Value,Cost Basis Total
AAA,Synthetic A,1,$100,$75
BBB,Synthetic B,1,$50,$40
"""

    holdings, issues = parse_fidelity_position_files([first, second])

    assert [holding.symbol for holding in holdings] == ["AAA", "BBB"]
    assert holdings[0].market_value == 300
    assert holdings[0].cost_basis == 225
    assert [issue.code for issue in issues] == ["duplicate_symbol_aggregated"]


def test_fidelity_skips_trailing_summary_row_with_missing_symbol_field() -> None:
    content = """Description,Current Value,Symbol,Cost Basis Total
Synthetic holding,$100,AAA,$80
Account Total,$100
"""

    holdings, issues = parse_fidelity_positions(content)

    assert [holding.symbol for holding in holdings] == ["AAA"]
    assert issues == []


def test_fidelity_excludes_unvalued_cusip_like_position_with_warning() -> None:
    content = """Symbol,Description,Quantity,Current Value,Cost Basis Total
AAA,Synthetic valued holding,1,$100,$80
SYNTH0001,Synthetic unvalued identifier,1,--,--
"""

    holdings, issues = parse_fidelity_positions(content)

    assert [holding.symbol for holding in holdings] == ["AAA"]
    assert [issue.code for issue in issues] == ["unvalued_cusip_like_position_excluded"]
    assert issues[0].severity == "medium"


def test_fidelity_requires_market_value_column() -> None:
    with pytest.raises(ValueError, match="market_value"):
        parse_fidelity_positions("Symbol,Description\nVTI,Vanguard ETF\n")


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_fidelity_rejects_non_finite_position_values(value: str) -> None:
    content = f"""Symbol,Description,Quantity,Current Value,Cost Basis Total
AAA,Synthetic holding,1,{value},100
"""

    with pytest.raises(ValueError, match="must be finite"):
        parse_fidelity_positions(content)


def test_fidelity_rejects_more_than_v1_holding_limit() -> None:
    rows = ["Symbol,Description,Quantity,Current Value"]
    rows.extend(f"S{index},Holding {index},1,$1" for index in range(251))

    with pytest.raises(ValueError, match="250 normalized holdings"):
        parse_fidelity_positions("\n".join(rows))


def test_monthly_history_fixture_parses_percentages() -> None:
    content = (ROOT / "fixtures/monthly_history_sample.csv").read_text()

    periods, issues = parse_monthly_history(content)

    assert len(periods) == 12
    assert periods[0].benchmark_return == pytest.approx(0.021)
    assert issues == []


def test_monthly_history_is_case_format_and_column_order_independent() -> None:
    content = """WITHDRAWALS,Ending-Value,PeriodEnd,Contributions,Beginning Value
0,110,2026-01-31,0,100
"""

    periods, issues = parse_monthly_history(content)

    assert len(periods) == 1
    assert periods[0].period_end.isoformat() == "2026-01-31"
    assert periods[0].ending_value == 110
    assert issues == []


def test_history_discontinuity_blocks_capability() -> None:
    content = """period_end,beginning_value,ending_value,contributions,withdrawals
2026-01-31,100,110,0,0
2026-02-28,150,155,0,0
"""

    _, issues = parse_monthly_history(content)

    assert [issue.code for issue in issues] == ["history_discontinuity"]
    assert issues[0].severity == "high"


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity"])
def test_monthly_history_rejects_non_finite_values(value: str) -> None:
    content = f"""period_end,beginning_value,ending_value,contributions,withdrawals
2026-01-31,100,{value},0,0
"""

    with pytest.raises(ValueError, match="must be finite"):
        parse_monthly_history(content)


def test_empty_history_is_rejected() -> None:
    content = "period_end,beginning_value,ending_value,contributions,withdrawals\n"

    with pytest.raises(ValueError, match="did not contain any periods"):
        parse_monthly_history(content)
