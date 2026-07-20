import csv
import io
from datetime import date
from decimal import Decimal
from itertools import permutations

import pytest
from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.ingest.daily_history import (
    parse_cash_flow_candidate_files,
    parse_cash_flow_candidates,
    parse_daily_account_values,
    parse_fidelity_balance_history,
)
from portfolio_analyst.ingest.fidelity_activity import (
    apply_cash_flow_resolutions,
    cash_flow_candidate_id,
    parse_cash_flow_evidence_files,
)
from portfolio_analyst.types import CashFlowCandidate, DailyAccountValue


def account_values(*values: str) -> list[DailyAccountValue]:
    return [
        DailyAccountValue(valuation_date=date(2026, 1, index + 2), account_value=Decimal(value))
        for index, value in enumerate(values)
    ]


def test_daily_value_parser_sorts_and_validates_values() -> None:
    content = """date,account_value
2026-01-03,$110.00
2026-01-02,$100.00
"""

    values, issues = parse_daily_account_values(content)

    assert [item.valuation_date.isoformat() for item in values] == [
        "2026-01-02",
        "2026-01-03",
    ]
    assert values[0].account_value == Decimal("100.00")
    assert issues == []


def test_daily_value_headers_are_case_format_and_order_independent() -> None:
    content = """ACCOUNT-VALUE,DATE,Future Field
$110.00,2026-01-03,ignored
$100.00,2026-01-02,ignored
"""

    values, issues = parse_daily_account_values(content)

    assert [item.valuation_date.isoformat() for item in values] == [
        "2026-01-02",
        "2026-01-03",
    ]
    assert issues == []


def test_daily_value_parser_flags_duplicates_and_long_gaps() -> None:
    content = """date,account_value
2026-01-02,100
2026-01-02,101
2026-01-10,102
"""

    _, issues = parse_daily_account_values(content)

    assert {issue.code for issue in issues} == {
        "duplicate_daily_value_date",
        "daily_value_gap",
    }


def test_balance_history_parser_accepts_response_file_json_shape() -> None:
    content = """{
      "sysMsg": null,
      "balHistoryDetail": {
        "requestedDateRangeGainLoss": 1,
        "balances": [
          {"date": "07/10/2026", "value": 101.25},
          {"date": "07/09/2026", "value": 100}
        ]
      }
    }"""

    values, issues = parse_fidelity_balance_history(content)

    assert [item.valuation_date.isoformat() for item in values] == [
        "2026-07-09",
        "2026-07-10",
    ]
    assert values[1].account_value == Decimal("101.25")
    assert issues == []


def test_balance_history_parser_rejects_non_json_paste() -> None:
    with pytest.raises(ValueError, match="must be valid JSON"):
        parse_fidelity_balance_history("{balHistoryDetail: nope}")


def test_balance_history_parser_accepts_nested_graphql_response() -> None:
    content = """{
      "data": {
        "balanceHistory": {
          "balHistoryDetail": {
            "balances": [
              {"date": "2026-07-09", "value": 100},
              {"date": "2026-07-10", "value": 101}
            ]
          }
        }
      }
    }"""

    values, issues = parse_fidelity_balance_history(content)

    assert len(values) == 2
    assert issues == []


def test_balance_history_fields_are_case_and_format_independent() -> None:
    content = """{
      "BALANCES": [
        {"AccountValue": 101, "Balance-Date": "2026-07-10", "futureField": true},
        {"AccountValue": 100, "Balance-Date": "2026-07-09", "futureField": true}
      ]
    }"""

    values, issues = parse_fidelity_balance_history(content)

    assert [item.valuation_date.isoformat() for item in values] == [
        "2026-07-09",
        "2026-07-10",
    ]
    assert values[1].account_value == Decimal("101")
    assert issues == []


def test_balance_history_rejects_ambiguous_case_variant_fields() -> None:
    content = """{
      "balances": [
        {"date": "2026-07-09", "Date": "2026-07-10", "value": 100}
      ]
    }"""

    with pytest.raises(ValueError, match="duplicate column headers"):
        parse_fidelity_balance_history(content)


def test_balance_history_rejects_exact_duplicate_json_fields() -> None:
    content = """{
      "balances": [
        {"date": "2026-07-09", "date": "2026-07-10", "value": 100}
      ]
    }"""

    with pytest.raises(ValueError, match="duplicate object field: date"):
        parse_fidelity_balance_history(content)


def test_cash_flow_parser_blocks_review_and_sign_mismatches() -> None:
    content = """date,flow_amount,direction,status,rule
2026-01-03,20,unknown,needs_review,transfer_requires_boundary_review
2026-01-04,-10,deposit,resolved_external_flow,reviewed_deposit
"""

    candidates, issues = parse_cash_flow_candidates(content)

    assert len(candidates) == 2
    assert {issue.code for issue in issues} == {
        "unresolved_cash_flow",
        "external_flow_sign_mismatch",
    }


def test_multiple_reviewed_cash_flow_files_are_combined() -> None:
    first = """date,flow_amount,direction,status
2026-01-03,20,deposit,resolved_external_flow
"""
    second = """date,flow_amount,direction,status
2026-01-04,-10,withdrawal,resolved_external_flow
"""

    candidates, issues = parse_cash_flow_candidate_files([first, second])

    assert [candidate.flow_date.isoformat() for candidate in candidates] == [
        "2026-01-03",
        "2026-01-04",
    ]
    assert issues == []


def test_reviewed_cash_flow_headers_are_case_format_and_order_independent() -> None:
    fields = {
        "STATUS": "resolved_external_flow",
        "Flow-Amount": "20",
        "DATE": "2026-01-03",
        "Direction": "deposit",
    }

    for order in permutations(fields):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(order)
        writer.writerow([fields[field] for field in order])

        candidates, issues = parse_cash_flow_candidates(output.getvalue())

        assert len(candidates) == 1
        assert candidates[0].flow_amount == Decimal("20")
        assert candidates[0].direction == "deposit"
        assert issues == []


def test_raw_fidelity_activity_is_normalized_and_requires_ambiguous_flow_review() -> None:
    content = """Account activity export
Run Date,Action,Symbol,Description,Type,Amount ($),Settlement Date
07/09/2026,ELECTRONIC FUNDS TRANSFER RECEIVED,,Synthetic deposit,Cash,20.00,07/09/2026
07/10/2026,TRANSFERRED TO ANOTHER ACCOUNT,,Synthetic transfer,Cash,-10.00,07/10/2026
07/10/2026,YOU BOUGHT,AAA,Synthetic trade,Trade,-50.00,07/10/2026
"""

    evidence = parse_cash_flow_evidence_files([content, content])

    assert evidence.input_kind == "fidelity_activity"
    assert len(evidence.candidates) == 2
    assert evidence.candidates[0].status == "explicit_external_flow"
    assert evidence.candidates[1].status == "needs_review"
    assert cash_flow_candidate_id(1) == "cash-flow-2"

    resolved = apply_cash_flow_resolutions(evidence, {"cash-flow-2": "withdrawal"})
    assert resolved.candidates[1].status == "resolved_external_flow"
    assert resolved.candidates[1].direction == "withdrawal"


def test_raw_activity_is_case_format_and_column_order_independent() -> None:
    first = """\ufeffSynthetic preamble
Run Date,Action,Symbol,Description,Type,Amount ($),Settlement Date,Future Field
07/09/2026,DIRECT DEPOSIT,,Synthetic deposit,Cash,20.00,07/09/2026,ignored
"""
    reordered = (
        "future field,settlement-date,AMOUNT,security_type,DESCRIPTION,SYMBOL,"
        "ACTION,run_date\n"
        "ignored,07/09/2026,20.00,Cash,Synthetic deposit,,DIRECT DEPOSIT,2026-07-09\n"
    )

    evidence = parse_cash_flow_evidence_files([first, reordered])

    assert evidence.input_kind == "fidelity_activity"
    assert len(evidence.candidates) == 1
    assert evidence.candidates[0].flow_date.isoformat() == "2026-07-09"
    assert evidence.candidates[0].flow_amount == Decimal("20.00")
    assert evidence.candidates[0].status == "explicit_external_flow"


def test_raw_activity_requires_only_fields_used_for_conservative_classification() -> None:
    content = """amount,symbol,action,run date
20.00,,DIRECT DEPOSIT,07/09/2026
"""

    evidence = parse_cash_flow_evidence_files([content])

    assert len(evidence.candidates) == 1
    assert evidence.candidates[0].direction == "deposit"


def test_raw_activity_rejects_ambiguous_or_nonfinite_amounts() -> None:
    ambiguous = """Run Date,Action,Symbol,Amount,Amount ($)
07/09/2026,DIRECT DEPOSIT,,20.00,20.00
"""
    nonfinite = """Run Date,Action,Symbol,Amount
07/09/2026,DIRECT DEPOSIT,,NaN
"""

    with pytest.raises(ValueError, match="multiple columns for amount"):
        parse_cash_flow_evidence_files([ambiguous])
    with pytest.raises(ValueError, match="non-finite amount"):
        parse_cash_flow_evidence_files([nonfinite])


def test_raw_and_reviewed_cash_flow_inputs_cannot_be_mixed() -> None:
    raw = """Run Date,Action,Symbol,Description,Type,Amount ($),Settlement Date
07/09/2026,DIRECT DEPOSIT,,Synthetic,Cash,20.00,07/09/2026
"""
    reviewed = "date,flow_amount,direction,status\n"

    with pytest.raises(ValueError, match="cannot mix"):
        parse_cash_flow_evidence_files([raw, reviewed])


def test_no_flow_daily_returns_are_cash_flow_reviewed() -> None:
    result = calculate_daily_return_series(
        account_values("100", "110", "99"), [], flow_review_complete=True
    )

    assert result.available is True
    assert result.evidence_status == "cash_flow_reviewed"
    assert result.return_observations == 2
    assert result.points[1].daily_return == pytest.approx(0.1)
    assert result.points[2].daily_return == pytest.approx(-0.1)
    assert result.points[2].cumulative_return == pytest.approx(-0.01)
    assert result.max_drawdown == pytest.approx(-0.1)
    assert result.annualized_volatility is None


def test_external_flow_uses_daily_modified_dietz() -> None:
    candidate = CashFlowCandidate(
        flow_date=date(2026, 1, 3),
        flow_amount=Decimal("20"),
        direction="deposit",
        status="resolved_external_flow",
    )

    result = calculate_daily_return_series(
        account_values("100", "132"), [candidate], flow_review_complete=True
    )

    assert result.available is True
    assert result.evidence_status == "modified_dietz_estimate"
    assert result.methodology == "Daily Modified Dietz estimate"
    assert result.points[1].daily_return == pytest.approx(12 / 110)


def test_zero_timing_weight_is_not_replaced_by_default() -> None:
    candidate = CashFlowCandidate(
        flow_date=date(2026, 1, 3),
        flow_amount=Decimal("20"),
        direction="deposit",
        status="resolved_external_flow",
        timing_weight=Decimal("0"),
    )

    result = calculate_daily_return_series(
        account_values("100", "132"), [candidate], flow_review_complete=True
    )

    assert result.points[1].daily_return == pytest.approx(0.12)


def test_unresolved_flow_or_missing_attestation_blocks_series() -> None:
    unresolved = CashFlowCandidate(
        flow_date=date(2026, 1, 3),
        flow_amount=Decimal("20"),
        direction="unknown",
        status="needs_review",
    )

    unresolved_result = calculate_daily_return_series(
        account_values("100", "120"), [unresolved], flow_review_complete=True
    )
    unconfirmed_result = calculate_daily_return_series(
        account_values("100", "120"), [], flow_review_complete=False
    )

    assert unresolved_result.available is False
    assert {issue.code for issue in unresolved_result.issues} == {"unresolved_cash_flow"}
    assert unconfirmed_result.available is False
    assert {issue.code for issue in unconfirmed_result.issues} == {"flow_review_not_confirmed"}


def test_unmapped_flow_and_nonpositive_denominator_block_series() -> None:
    unmapped = CashFlowCandidate(
        flow_date=date(2026, 1, 10),
        flow_amount=Decimal("10"),
        direction="deposit",
        status="resolved_external_flow",
    )
    oversized_withdrawal = CashFlowCandidate(
        flow_date=date(2026, 1, 3),
        flow_amount=Decimal("-250"),
        direction="withdrawal",
        status="resolved_external_flow",
    )

    unmapped_result = calculate_daily_return_series(
        account_values("100", "110"), [unmapped], flow_review_complete=True
    )
    denominator_result = calculate_daily_return_series(
        account_values("100", "1"), [oversized_withdrawal], flow_review_complete=True
    )

    assert unmapped_result.available is False
    assert "unmapped_external_flow_date" in {issue.code for issue in unmapped_result.issues}
    assert denominator_result.available is False
    assert "nonpositive_daily_return_denominator" in {
        issue.code for issue in denominator_result.issues
    }
