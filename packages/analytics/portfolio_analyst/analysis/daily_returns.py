from collections import defaultdict
from decimal import Decimal
from math import sqrt
from statistics import stdev

from portfolio_analyst.analysis.return_conventions import (
    MINIMUM_VOLATILITY_OBSERVATIONS,
    TRADING_PERIODS_PER_YEAR,
)
from portfolio_analyst.types import (
    CashFlowCandidate,
    DailyAccountValue,
    DailyReturnPoint,
    DailyReturnSeries,
    ValidationIssue,
)

EXTERNAL_STATUSES = {"explicit_external_flow", "resolved_external_flow"}
BLOCKING_SEVERITIES = {"critical", "high"}


def _append_issue(issues: list[ValidationIssue], issue: ValidationIssue) -> None:
    key = (issue.code, issue.row, issue.field)
    if key not in {(item.code, item.row, item.field) for item in issues}:
        issues.append(issue)


def _unavailable(
    values: list[DailyAccountValue], issues: list[ValidationIssue], detail: str
) -> DailyReturnSeries:
    return DailyReturnSeries(
        available=False,
        evidence_status="unavailable",
        methodology="Unavailable",
        detail=detail,
        observations=len(values),
        start_date=values[0].valuation_date if values else None,
        end_date=values[-1].valuation_date if values else None,
        issues=issues,
    )


def calculate_daily_return_series(
    values: list[DailyAccountValue],
    candidates: list[CashFlowCandidate],
    *,
    flow_review_complete: bool,
    default_flow_weight: Decimal = Decimal("0.5"),
    input_issues: list[ValidationIssue] | None = None,
) -> DailyReturnSeries:
    if not Decimal(0) <= default_flow_weight <= Decimal(1):
        raise ValueError("default_flow_weight must be between zero and one")

    ordered_values = sorted(values, key=lambda item: item.valuation_date)
    issues = list(input_issues or [])
    if len(ordered_values) < 2:
        _append_issue(
            issues,
            ValidationIssue(
                code="insufficient_daily_values",
                severity="high",
                message="At least two daily account values are required.",
            ),
        )
    value_dates = [item.valuation_date for item in ordered_values]
    if len(value_dates) != len(set(value_dates)):
        _append_issue(
            issues,
            ValidationIssue(
                code="duplicate_daily_value_date",
                severity="critical",
                message="Daily account values contain duplicate dates.",
                field="date",
            ),
        )
    if any(item.account_value <= 0 for item in ordered_values):
        _append_issue(
            issues,
            ValidationIssue(
                code="nonpositive_daily_value",
                severity="critical",
                message="Every daily account value must be positive.",
                field="account_value",
            ),
        )
    if not flow_review_complete:
        _append_issue(
            issues,
            ValidationIssue(
                code="flow_review_not_confirmed",
                severity="high",
                message="External cash-flow review must be explicitly confirmed.",
                field="status",
            ),
        )

    value_date_set = set(value_dates)
    external_by_date: dict = defaultdict(list)
    for candidate in candidates:
        if candidate.status == "needs_review":
            _append_issue(
                issues,
                ValidationIssue(
                    code="unresolved_cash_flow",
                    severity="high",
                    message=f"Cash-flow candidate on {candidate.flow_date} still requires review.",
                    field="status",
                    row=candidate.source_row,
                ),
            )
            continue
        if candidate.status == "resolved_non_external":
            continue
        if candidate.status not in EXTERNAL_STATUSES:
            continue
        if candidate.flow_date not in value_date_set:
            _append_issue(
                issues,
                ValidationIssue(
                    code="unmapped_external_flow_date",
                    severity="high",
                    message=f"External flow on {candidate.flow_date} has no daily valuation.",
                    field="date",
                    row=candidate.source_row,
                ),
            )
        if candidate.flow_amount is None or candidate.flow_amount == 0:
            _append_issue(
                issues,
                ValidationIssue(
                    code="invalid_external_flow_amount",
                    severity="high",
                    message=f"External flow on {candidate.flow_date} requires a nonzero amount.",
                    field="flow_amount",
                    row=candidate.source_row,
                ),
            )
            continue
        if (
            candidate.direction == "unknown"
            or (candidate.direction == "deposit" and candidate.flow_amount <= 0)
            or (candidate.direction == "withdrawal" and candidate.flow_amount >= 0)
        ):
            _append_issue(
                issues,
                ValidationIssue(
                    code="external_flow_direction_invalid",
                    severity="high",
                    message=f"External flow direction is invalid on {candidate.flow_date}.",
                    field="direction",
                    row=candidate.source_row,
                ),
            )
        weight = candidate.timing_weight
        if weight is not None and not Decimal(0) <= weight <= Decimal(1):
            _append_issue(
                issues,
                ValidationIssue(
                    code="invalid_flow_timing_weight",
                    severity="critical",
                    message=f"Cash-flow timing weight on {candidate.flow_date} is invalid.",
                    field="timing_weight",
                    row=candidate.source_row,
                ),
            )
        external_by_date[candidate.flow_date].append(candidate)

    if any(issue.severity in BLOCKING_SEVERITIES for issue in issues):
        return _unavailable(
            ordered_values,
            issues,
            "Daily returns are blocked until account values and external flows pass review.",
        )

    weighted_flows: dict = {}
    net_flows: dict = {}
    for flow_date, flow_candidates in external_by_date.items():
        net_flows[flow_date] = sum(
            (candidate.flow_amount or Decimal(0) for candidate in flow_candidates), Decimal(0)
        )
        weighted_flows[flow_date] = sum(
            (
                (candidate.flow_amount or Decimal(0))
                * (
                    candidate.timing_weight
                    if candidate.timing_weight is not None
                    else default_flow_weight
                )
                for candidate in flow_candidates
            ),
            Decimal(0),
        )

    return_values: list[Decimal] = []
    for previous, current in zip(ordered_values, ordered_values[1:], strict=False):
        flow = net_flows.get(current.valuation_date, Decimal(0))
        denominator = previous.account_value + weighted_flows.get(
            current.valuation_date, Decimal(0)
        )
        if denominator <= 0:
            _append_issue(
                issues,
                ValidationIssue(
                    code="nonpositive_daily_return_denominator",
                    severity="critical",
                    message=(
                        f"Daily return denominator is non-positive on {current.valuation_date}."
                    ),
                    field="account_value",
                ),
            )
            continue
        daily_return = (current.account_value - previous.account_value - flow) / denominator
        if daily_return <= Decimal(-1):
            _append_issue(
                issues,
                ValidationIssue(
                    code="invalid_daily_return",
                    severity="critical",
                    message=(
                        f"Daily return is at or below negative 100% on {current.valuation_date}."
                    ),
                    field="daily_return",
                ),
            )
        return_values.append(daily_return)

    if any(issue.severity in BLOCKING_SEVERITIES for issue in issues):
        return _unavailable(
            ordered_values,
            issues,
            "Daily returns are blocked by an invalid flow-adjustment denominator or result.",
        )

    cumulative = Decimal(1)
    points = [
        DailyReturnPoint(
            valuation_date=ordered_values[0].valuation_date,
            account_value=ordered_values[0].account_value,
            external_flow=net_flows.get(ordered_values[0].valuation_date, Decimal(0)),
            daily_return=None,
            cumulative_return=0.0,
            evidence_status="initial_value",
        )
    ]
    peak = Decimal(1)
    max_drawdown = Decimal(0)
    for current, daily_return in zip(ordered_values[1:], return_values, strict=True):
        flow = net_flows.get(current.valuation_date, Decimal(0))
        cumulative *= Decimal(1) + daily_return
        peak = max(peak, cumulative)
        max_drawdown = min(max_drawdown, cumulative / peak - Decimal(1))
        points.append(
            DailyReturnPoint(
                valuation_date=current.valuation_date,
                account_value=current.account_value,
                external_flow=flow,
                daily_return=float(daily_return),
                cumulative_return=float(cumulative - Decimal(1)),
                evidence_status=("modified_dietz_estimate" if flow != 0 else "daily_valuation"),
            )
        )

    flow_dates = {flow_date for flow_date, flow in net_flows.items() if flow != 0}
    uses_modified_dietz = any(flow_date != value_dates[0] for flow_date in flow_dates)
    return DailyReturnSeries(
        available=True,
        evidence_status=(
            "modified_dietz_estimate" if uses_modified_dietz else "cash_flow_reviewed"
        ),
        methodology=(
            "Daily Modified Dietz estimate"
            if uses_modified_dietz
            else "Cash-flow-reviewed daily valuation returns"
        ),
        detail=(
            "External flows use date-level timing weights; affected dates are estimates, "
            "not exact time-weighted returns."
            if uses_modified_dietz
            else "No external flow affects a return interval after completed activity review."
        ),
        observations=len(ordered_values),
        return_observations=len(return_values),
        external_flow_dates=len(flow_dates),
        start_date=value_dates[0],
        end_date=value_dates[-1],
        annualized_volatility=(
            stdev(float(value) for value in return_values) * sqrt(TRADING_PERIODS_PER_YEAR)
            if len(return_values) >= MINIMUM_VOLATILITY_OBSERVATIONS
            else None
        ),
        max_drawdown=float(max_drawdown),
        points=points,
        issues=issues,
    )
