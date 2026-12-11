from datetime import date, timedelta
from decimal import Decimal
from math import prod, sqrt
from statistics import fmean, stdev

import pytest
from portfolio_analyst.analysis.daily_returns import calculate_daily_return_series
from portfolio_analyst.analysis.tear_sheet import calculate_strategy_tear_sheet
from portfolio_analyst.types import DailyAccountValue, DailyReturnSeries, TearSheetMetric


def _series_from_returns(
    start_date: date,
    returns: list[str],
    *,
    business_days: bool = False,
) -> DailyReturnSeries:
    values = [DailyAccountValue(valuation_date=start_date, account_value=Decimal("100"))]
    current_date = start_date
    current_value = Decimal("100")
    for raw_return in returns:
        current_date += timedelta(days=1)
        if business_days:
            while current_date.weekday() >= 5:
                current_date += timedelta(days=1)
        current_value *= Decimal(1) + Decimal(raw_return)
        values.append(DailyAccountValue(valuation_date=current_date, account_value=current_value))
    result = calculate_daily_return_series(values, [], flow_review_complete=True)
    assert result.available
    return result


def _metrics(result) -> dict[str, TearSheetMetric]:
    return {metric.key: metric for metric in result.metrics}


def test_strategy_tear_sheet_builds_consistent_full_projection() -> None:
    pattern = ["0.0015", "-0.0008", "0.0004", "0", "-0.0003", "0.001", "-0.0002"]
    series = _series_from_returns(
        date(2022, 7, 1),
        [pattern[index % len(pattern)] for index in range(820)],
        business_days=True,
    )

    result = calculate_strategy_tear_sheet(series)
    metrics = _metrics(result)
    daily_values = [point.daily_return for point in series.points if point.daily_return is not None]
    elapsed_days = (series.end_date - series.start_date).days  # type: ignore[operator]
    expected_total = prod(1 + value for value in daily_values) - 1
    expected_cagr = (1 + expected_total) ** (365.2425 / elapsed_days) - 1
    daily_risk_free = (1.04 ** (1 / 252)) - 1
    excess_returns = [value - daily_risk_free for value in daily_values]
    expected_sharpe = fmean(excess_returns) / stdev(excess_returns) * sqrt(252)
    rolling_excess_returns = [value - daily_risk_free for value in daily_values[-252:]]
    expected_rolling_sharpe = (
        fmean(rolling_excess_returns) / stdev(rolling_excess_returns) * sqrt(252)
    )

    assert result.available is True
    assert result.evidence_status == series.evidence_status
    assert result.observations == series.observations == 821
    assert metrics["cumulative_return"].value == pytest.approx(expected_total)
    assert metrics["cagr"].value == pytest.approx(expected_cagr)
    assert metrics["annualized_volatility"].value == pytest.approx(stdev(daily_values) * sqrt(252))
    assert metrics["risk_free_rate_assumption"].value == pytest.approx(0.04)
    assert metrics["sharpe"].status == "available"
    assert metrics["sharpe"].value == pytest.approx(expected_sharpe)
    assert metrics["probabilistic_sharpe"].status == "available"
    assert metrics["probabilistic_sharpe"].value is not None
    assert 0 <= metrics["probabilistic_sharpe"].value <= 1
    assert metrics["rolling_sharpe"].status == "available"
    assert metrics["rolling_sharpe"].value == pytest.approx(expected_rolling_sharpe)
    assert metrics["common_sense_ratio"].value == pytest.approx(
        metrics["profit_factor"].value * metrics["tail_ratio"].value  # type: ignore[operator]
    )
    assert metrics["cpc_index"].value == pytest.approx(
        metrics["profit_factor"].value
        * metrics["positive_day_rate"].value
        * metrics["payoff_ratio"].value  # type: ignore[operator]
    )
    assert metrics["outlier_win_ratio"].status == "available"
    assert metrics["outlier_loss_ratio"].status == "available"
    assert len(result.daily_points) == series.observations
    assert result.daily_points[-1].rolling_return_252 == pytest.approx(
        prod(1 + value for value in daily_values[-252:]) - 1
    )
    assert result.daily_points[-1].rolling_volatility_63 == pytest.approx(
        stdev(daily_values[-63:]) * sqrt(252)
    )

    assert result.monthly_returns[0].is_partial is True
    assert result.monthly_returns[-1].is_partial is True
    assert all(not item.is_partial for item in result.monthly_returns[1:-1])
    assert result.annual_returns[0].is_partial is True
    assert result.annual_returns[-1].is_partial is True
    assert {item.horizon for item in result.distributions} == {
        "daily",
        "weekly",
        "monthly",
        "quarterly",
        "yearly",
    }
    yearly_distribution = next(item for item in result.distributions if item.horizon == "yearly")
    assert yearly_distribution.observations == 2
    assert sum(item.count for item in result.monthly_histogram) == len(
        [item for item in result.monthly_returns if not item.is_partial]
    )
    assert len(result.extremes) == 6

    three_year = next(
        item for item in result.trailing_returns if item.key == "three_year_annualized"
    )
    five_year = next(item for item in result.trailing_returns if item.key == "five_year_annualized")
    assert three_year.status == "available"
    assert five_year.status == "insufficient_history"
    for key in ("mtd", "qtd", "ytd", "three_month", "six_month", "one_year"):
        trailing = next(item for item in result.trailing_returns if item.key == key)
        expected_observations = sum(
            point.valuation_date > trailing.start_date
            for point in series.points
            if point.daily_return is not None
        )
        assert trailing.observations == expected_observations


def test_quantstats_window_fields_are_observation_based_and_strategy_safe() -> None:
    values = ["0.001", "-0.0005", "0.0002", "0.0008"] * 32
    series = _series_from_returns(date(2025, 1, 1), values, business_days=True)

    result = calculate_strategy_tear_sheet(series)
    final = result.daily_points[-1]
    daily_values = [float(value) for value in values]
    daily_risk_free = (1.04 ** (1 / 252)) - 1
    excess = [value - daily_risk_free for value in daily_values[-126:]]

    assert final.rolling_volatility_126 == pytest.approx(stdev(daily_values[-126:]) * sqrt(252))
    assert final.rolling_sharpe_126 == pytest.approx(fmean(excess) / stdev(excess) * sqrt(252))
    assert final.rolling_beta_126 is None
    assert final.benchmark_rolling_volatility_126 is None
    assert result.comparison_available is False
    assert "No aligned" in result.comparison_detail


def test_drawdown_periods_use_prior_peak_earliest_trough_and_inclusive_days() -> None:
    series = _series_from_returns(
        date(2026, 1, 1),
        ["0.1", "-0.1", "0", "0.111111111111111111", "-0.05"],
    )

    result = calculate_strategy_tear_sheet(series)
    first, ongoing = result.worst_drawdowns

    assert first.started == date(2026, 1, 2)
    assert first.trough == date(2026, 1, 3)
    assert first.recovered == date(2026, 1, 5)
    assert first.depth == pytest.approx(-0.1)
    assert first.days_to_trough == 2
    assert first.recovery_days == 3
    assert first.total_days == 4
    assert first.ongoing is False

    assert ongoing.started == date(2026, 1, 5)
    assert ongoing.trough == date(2026, 1, 6)
    assert ongoing.recovered is None
    assert ongoing.total_days == 2
    assert ongoing.ongoing is True
    assert _metrics(result)["current_drawdown"].value == pytest.approx(-0.05)


def test_period_statistics_exclude_zero_returns_and_never_claim_trades() -> None:
    mixed = _series_from_returns(
        date(2026, 1, 1),
        ["0.1", "0", "0.1", "-0.05", "-0.05", "0", "0.1"],
    )
    mixed_metrics = _metrics(calculate_strategy_tear_sheet(mixed))

    assert mixed_metrics["positive_day_rate"].value == pytest.approx(3 / 5)
    assert mixed_metrics["max_consecutive_positive_days"].value == 1
    assert mixed_metrics["max_consecutive_negative_days"].value == 2
    assert mixed_metrics["payoff_ratio"].status == "available"
    assert mixed_metrics["profit_factor"].status == "available"
    assert "not a trade statistic" in mixed_metrics["payoff_ratio"].detail
    assert mixed_metrics["common_sense_ratio"].status == "insufficient_history"
    assert mixed_metrics["cpc_index"].status == "insufficient_history"
    assert mixed_metrics["outlier_win_ratio"].status == "insufficient_history"
    assert mixed_metrics["outlier_loss_ratio"].status == "insufficient_history"

    positive_only = _series_from_returns(date(2026, 1, 1), ["0.01", "0", "0.02"])
    positive_metrics = _metrics(calculate_strategy_tear_sheet(positive_only))
    assert positive_metrics["payoff_ratio"].status == "not_derivable"
    assert positive_metrics["profit_factor"].status == "not_derivable"


def test_monthly_gain_to_pain_uses_only_complete_calendar_months() -> None:
    start_date = date(2025, 1, 1)
    returns: list[str] = []
    for offset in range(1, 141):
        current = start_date + timedelta(days=offset)
        value = 0.001 if current.month in {2, 4} else -0.0005 if current.month == 3 else 0.0
        returns.append(str(value))
    series = _series_from_returns(start_date, returns)

    result = calculate_strategy_tear_sheet(series)
    metric = _metrics(result)["monthly_gain_to_pain_ratio"]
    complete_months = [row.return_value for row in result.monthly_returns if not row.is_partial]
    expected = sum(complete_months) / abs(sum(value for value in complete_months if value < 0))

    assert len(complete_months) == 3
    assert metric.status == "available"
    assert metric.value == pytest.approx(expected)


def test_assumed_risk_free_and_missing_input_gates_remain_explicit() -> None:
    series = _series_from_returns(date(2026, 1, 1), ["0.01", "-0.005", "0.002"])

    result = calculate_strategy_tear_sheet(series)
    metrics = _metrics(result)
    gates = {gate.key: gate for gate in result.gates}

    assert metrics["risk_free_rate_assumption"].value == pytest.approx(0.04)
    assert metrics["sharpe"].status == "insufficient_history"
    assert metrics["probabilistic_sharpe"].status == "insufficient_history"
    assert metrics["rolling_sharpe"].status == "insufficient_history"
    assert metrics["common_sense_ratio"].status == "insufficient_history"
    assert metrics["cpc_index"].status == "insufficient_history"
    assert metrics["sortino"].status == "missing_target"
    assert metrics["rolling_sortino"].status == "missing_target"
    assert metrics["beta"].status == "missing_benchmark"
    assert metrics["rolling_beta"].status == "missing_benchmark"
    assert "fixed 4.00%" in metrics["treynor_ratio"].detail
    assert metrics["time_in_market"].status == "not_derivable"
    assert gates["daily_series"].available is True
    assert gates["risk_free"].available is True
    assert "4.00%" in gates["risk_free"].detail
    assert "assumption" in gates["risk_free"].detail
    assert "treynor_ratio" in gates["risk_free"].affected_metrics
    assert gates["target_return"].available is False
    assert gates["benchmark"].available is False
    assert "treynor_ratio" in gates["benchmark"].affected_metrics
    assert gates["exposure"].available is False


def test_calendar_to_date_windows_exclude_the_return_ending_on_the_cutoff() -> None:
    series = _series_from_returns(date(2026, 3, 31), ["0.10", "0.20"])

    result = calculate_strategy_tear_sheet(series)
    qtd = next(item for item in result.trailing_returns if item.key == "qtd")
    mtd = next(item for item in result.trailing_returns if item.key == "mtd")

    assert qtd.start_date == date(2026, 4, 1)
    assert qtd.status == "available"
    assert qtd.observations == 1
    assert qtd.return_value == pytest.approx(0.20)
    assert mtd.return_value == pytest.approx(0.20)

    uncovered = _series_from_returns(date(2026, 4, 2), ["0.05"])
    uncovered_qtd = next(
        item
        for item in calculate_strategy_tear_sheet(uncovered).trailing_returns
        if item.key == "qtd"
    )
    assert uncovered_qtd.status == "insufficient_history"


def test_short_history_retains_every_distribution_horizon_as_insufficient() -> None:
    series = _series_from_returns(date(2026, 1, 1), ["0.01", "-0.005", "0.002"])

    distributions = {
        item.horizon: item for item in calculate_strategy_tear_sheet(series).distributions
    }

    assert set(distributions) == {"daily", "weekly", "monthly", "quarterly", "yearly"}
    assert distributions["daily"].status == "available"
    assert distributions["monthly"].status == "insufficient_history"
    assert distributions["monthly"].observations == 0
    assert distributions["monthly"].median is None


def test_cumulative_path_is_recomputed_from_returns_not_persisted_cumulative_values() -> None:
    series = _series_from_returns(date(2026, 1, 1), ["0.10", "-0.05"])
    series.points[-1] = series.points[-1].model_copy(update={"cumulative_return": 9.0})

    result = calculate_strategy_tear_sheet(series)
    metrics = _metrics(result)

    assert result.daily_points[-1].cumulative_return == pytest.approx(0.045)
    assert metrics["cumulative_return"].value == pytest.approx(0.045)


def test_tail_ratio_is_non_negative_for_an_all_negative_return_series() -> None:
    series = _series_from_returns(
        date(2026, 1, 1),
        [f"-{index / 10000:.4f}" for index in range(1, 21)],
    )

    tail_ratio = _metrics(calculate_strategy_tear_sheet(series))["tail_ratio"]

    assert tail_ratio.status == "available"
    assert tail_ratio.value is not None
    assert tail_ratio.value >= 0


def test_unavailable_daily_series_keeps_tear_sheet_locked() -> None:
    series = DailyReturnSeries(
        available=False,
        evidence_status="unavailable",
        methodology="Unavailable",
        detail="No reviewed daily history.",
    )

    result = calculate_strategy_tear_sheet(series)

    assert result.available is False
    assert result.metrics == []
    assert next(gate for gate in result.gates if gate.key == "daily_series").available is False


def test_rolling_daily_statistics_match_their_window_definitions() -> None:
    """The vectorized rolling series equal the per-window definitions on every day."""

    import random
    from statistics import covariance

    from portfolio_analyst.analysis.return_conventions import ASSUMED_DAILY_RISK_FREE_RATE
    from portfolio_analyst.analysis.tear_sheet_periods import daily_points

    rng = random.Random(7)
    start = date(2020, 1, 1)
    strategy = [rng.gauss(0.0004, 0.012) for _ in range(400)]
    benchmark = [rng.gauss(0.0003, 0.010) for _ in range(400)]
    # A flat stretch makes the benchmark variance and the excess volatility zero for a window.
    strategy[150:290] = [0.0] * 140
    benchmark[150:290] = [0.0] * 140
    dates = [start + timedelta(days=offset) for offset in range(401)]

    def path(values: list[float]) -> list[tuple[date, float, float]]:
        wealth, peak, rows = 1.0, 1.0, [(dates[0], 1.0, 0.0)]
        for day, value in zip(dates[1:], values, strict=True):
            wealth *= 1 + value
            peak = max(peak, wealth)
            rows.append((day, wealth, wealth / peak - 1))
        return rows

    strategy_returns = list(zip(dates[1:], strategy, strict=True))
    benchmark_returns = list(zip(dates[1:], benchmark, strict=True))
    points = daily_points(
        path(strategy),
        strategy_returns,
        benchmark_path=path(benchmark),
        benchmark_dated_returns=benchmark_returns,
    )
    assert len(points) == 401

    risk_free = ASSUMED_DAILY_RISK_FREE_RATE
    for index, point in enumerate(points[1:], start=1):
        observed = strategy[:index]
        benchmark_observed = benchmark[:index]

        def expect_volatility(values: list[float], window: int) -> float | None:
            return stdev(values[-window:]) * sqrt(252) if len(values) >= window else None

        def expect_sharpe(values: list[float], window: int) -> float | None:
            if len(values) < window:
                return None
            excess = [value - risk_free for value in values[-window:]]
            spread = stdev(excess)
            return None if spread == 0 else fmean(excess) / spread * sqrt(252)

        def expect_beta(
            window: int, left: list[float] = observed, right: list[float] = benchmark_observed
        ) -> float | None:
            if len(left) < window:
                return None
            variance = covariance(right[-window:], right[-window:])
            if variance == 0:
                return None
            return covariance(left[-window:], right[-window:]) / variance

        assert point.rolling_volatility_63 == pytest.approx(expect_volatility(observed, 63))
        assert point.rolling_volatility_126 == pytest.approx(expect_volatility(observed, 126))
        assert point.benchmark_rolling_volatility_126 == pytest.approx(
            expect_volatility(benchmark_observed, 126)
        )
        assert point.rolling_sharpe_126 == pytest.approx(expect_sharpe(observed, 126))
        assert point.benchmark_rolling_sharpe_126 == pytest.approx(
            expect_sharpe(benchmark_observed, 126)
        )
        assert point.rolling_beta_126 == pytest.approx(expect_beta(126))
        assert point.rolling_beta_252 == pytest.approx(expect_beta(252))
        assert point.rolling_return_252 == pytest.approx(
            prod(1 + value for value in observed[-252:]) - 1 if len(observed) >= 252 else None
        )
    # The flat stretch produced undefined windows, so the guards were exercised.
    assert any(point.rolling_sharpe_126 is None for point in points[200:290])
    assert any(point.rolling_beta_126 is None for point in points[200:290])
    assert points[-1].rolling_sharpe_126 is not None
