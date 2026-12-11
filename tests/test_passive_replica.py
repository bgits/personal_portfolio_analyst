import asyncio
import json
import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from math import cos, sin

import numpy as np
import pytest
from app import main as api_main
from app.bundled_demo_history import (
    BUNDLED_DEMO_FACTOR_VERSION,
    BUNDLED_DEMO_PROVIDER,
    BUNDLED_DEMO_SOURCE_LABEL,
)
from app.factor_data.provider import FactorProviderError
from app.factor_data.public_sources import PublicFactorDataset
from app.market_data.cache import AdjustedCloseCachePolicy, sync_adjusted_close_cache
from app.market_data.tiingo import MarketDataProviderError
from app.passive_replica.catalog import (
    PASSIVE_REPLICA_CATALOG,
    PASSIVE_REPLICA_CATALOG_VERSION,
)
from app.repo import PassiveReplicaCompilationTransitionError, PortfolioRepository
from fastapi.testclient import TestClient
from portfolio_analyst.analysis.factor_public_sources import PublicFactorObservation
from portfolio_analyst.analysis.passive_replica import (
    PassiveReplicaError,
    build_passive_replica,
    passive_replica_with_derived_volatility_match,
)
from portfolio_analyst.types import (
    BenchmarkPricePoint,
    DailyReturnPoint,
    DailyReturnSeries,
    Holding,
    PassiveReplicaAnalysis,
    PassiveReplicaCompilationIssue,
    PassiveReplicaCompilationProgress,
)


def _business_dates(start: date, count: int) -> list[date]:
    dates: list[date] = []
    current = start
    while len(dates) < count:
        if current.weekday() < 5:
            dates.append(current)
        current += timedelta(days=1)
    return dates


def _synthetic_replica_inputs(
    count: int = 320,
) -> tuple[
    DailyReturnSeries,
    dict[str, list[BenchmarkPricePoint]],
    list[PublicFactorObservation],
]:
    dates = _business_dates(date(2024, 1, 2), count)
    factor_rows: list[PublicFactorObservation] = []
    factor_values: list[np.ndarray] = []
    for index, observation_date in enumerate(dates):
        values = np.asarray(
            [
                0.0004 + 0.008 * sin(index * 0.17),
                0.006 * cos(index * 0.11),
                0.005 * sin(index * 0.07 + 0.4),
                0.004 * cos(index * 0.13 + 0.3),
                0.0035 * sin(index * 0.19 + 0.8),
                0.006 * cos(index * 0.23 + 0.2),
            ],
            dtype=float,
        )
        factor_values.append(values)
        factor_rows.append(
            PublicFactorObservation(
                observation_date=observation_date,
                market_excess=float(values[0]),
                size=float(values[1]),
                value=float(values[2]),
                profitability=float(values[3]),
                investment=float(values[4]),
                risk_free=0.00008,
                momentum=float(values[5]),
            )
        )

    candidate_loadings = np.asarray(
        [
            [1.00, 0.00, 0.00, 0.00, 0.00, 0.00],
            [1.05, 0.85, 0.10, -0.10, 0.05, 0.00],
            [0.95, -0.05, 0.85, 0.05, 0.10, -0.10],
            [1.10, -0.10, -0.75, -0.05, -0.10, 0.15],
            [0.95, -0.05, 0.10, 0.80, -0.10, 0.05],
            [1.05, 0.05, -0.05, 0.00, 0.00, 0.95],
            [0.70, -0.05, 0.15, 0.15, 0.10, -0.15],
            [0.85, -0.10, 0.55, 0.20, 0.05, -0.10],
        ],
        dtype=float,
    )
    candidate_returns = np.asarray(
        [
            [
                0.00008
                + float(values @ candidate_loadings[candidate_index])
                + 0.00012 * sin(index * (candidate_index + 2) * 0.031)
                for candidate_index in range(len(PASSIVE_REPLICA_CATALOG))
            ]
            for index, values in enumerate(factor_values)
        ],
        dtype=float,
    )
    target_weights = np.asarray([0.45, 0.25, 0.0, 0.0, 0.20, 0.10, 0.0, 0.0])
    portfolio_returns = candidate_returns @ target_weights + np.asarray(
        [0.00008 * cos(index * 0.37) for index in range(count)]
    )

    prices: dict[str, list[BenchmarkPricePoint]] = {}
    for candidate_index, candidate in enumerate(PASSIVE_REPLICA_CATALOG):
        price = 100.0
        points = [BenchmarkPricePoint(price_date=dates[0], adjusted_close=price)]
        for index in range(1, count):
            price *= 1.0 + float(candidate_returns[index, candidate_index])
            points.append(BenchmarkPricePoint(price_date=dates[index], adjusted_close=price))
        prices[candidate.symbol] = points

    account_value = Decimal("100000")
    cumulative = 1.0
    daily_points = [
        DailyReturnPoint(
            valuation_date=dates[0],
            account_value=account_value,
            external_flow=Decimal("0"),
            daily_return=None,
            cumulative_return=0.0,
            evidence_status="initial_value",
        )
    ]
    for index in range(1, count):
        value = float(portfolio_returns[index])
        account_value *= Decimal(str(1.0 + value))
        cumulative *= 1.0 + value
        daily_points.append(
            DailyReturnPoint(
                valuation_date=dates[index],
                account_value=account_value,
                external_flow=Decimal("0"),
                daily_return=value,
                cumulative_return=cumulative - 1.0,
                evidence_status="daily_valuation",
            )
        )
    series = DailyReturnSeries(
        available=True,
        evidence_status="cash_flow_reviewed",
        methodology="Cash-flow-reviewed daily returns",
        detail="Synthetic reviewed daily evidence.",
        observations=count,
        return_observations=count - 1,
        start_date=dates[0],
        end_date=dates[-1],
        points=daily_points,
    )
    return series, prices, factor_rows


def _build(series: DailyReturnSeries, prices, factors):
    return build_passive_replica(
        series,
        prices,
        factors,
        list(PASSIVE_REPLICA_CATALOG),
        compilation_id="replica-run-1",
        catalog_version=PASSIVE_REPLICA_CATALOG_VERSION,
        factor_source_version="synthetic_ff6_v1",
    )


def test_builds_simple_long_only_replica_and_reports_holdout_evidence() -> None:
    series, prices, factors = _synthetic_replica_inputs()

    replica = _build(series, prices, factors)

    assert replica.available is True
    assert replica.gate == "ready"
    assert 1 <= len(replica.weights) <= 5
    assert sum(item.weight for item in replica.weights) == pytest.approx(1.0)
    assert all(item.weight >= 0.05 - 1e-8 for item in replica.weights)
    assert replica.training_end_date < replica.holdout_end_date
    assert replica.holdout_observations >= 63
    assert len(replica.points) == replica.holdout_observations + 1
    assert replica.formula_version == "ff6_frozen_path_v3"
    assert replica.return_convention == "constant_weight_daily_rebalanced"
    assert replica.full_start_date == series.start_date
    assert replica.full_end_date == series.end_date
    assert replica.full_observations == series.return_observations
    assert len(replica.full_points) == replica.full_observations + 1
    matched_path = np.asarray(
        [
            point.portfolio_volatility_matched_to_replica_cumulative_return
            for point in replica.full_points
        ],
        dtype=float,
    )
    replica_path = np.asarray(
        [point.replica_cumulative_return for point in replica.full_points], dtype=float
    )
    matched_returns = (1.0 + matched_path[1:]) / (1.0 + matched_path[:-1]) - 1.0
    replica_returns = (1.0 + replica_path[1:]) / (1.0 + replica_path[:-1]) - 1.0
    assert np.std(matched_returns, ddof=1) == pytest.approx(np.std(replica_returns, ddof=1))
    assert {metric.key for metric in replica.full_period_metrics} >= {
        "cumulative_return",
        "annualized_volatility",
        "max_drawdown",
        "correlation",
    }
    assert {item.label for item in replica.factor_loadings} == {
        "Market",
        "Size",
        "Value",
        "Profitability",
        "Investment",
        "Momentum",
    }
    assert replica.diagnostics is not None
    assert replica.diagnostics.holdout_correlation > 0.95
    comparison_metrics = {metric.key: metric for metric in replica.comparison_metrics}
    assert set(comparison_metrics) == {
        "cumulative_return",
        "annualized_volatility",
        "maximum_drawdown",
        "correlation_to_portfolio",
    }
    assert comparison_metrics["cumulative_return"].portfolio_value == pytest.approx(
        replica.diagnostics.holdout_portfolio_return
    )
    assert comparison_metrics["cumulative_return"].replica_value == pytest.approx(
        replica.diagnostics.holdout_replica_return
    )
    assert comparison_metrics["correlation_to_portfolio"].replica_value == pytest.approx(
        replica.diagnostics.holdout_correlation
    )
    assert "recommendations" in replica.detail


def test_passive_replica_contract_rejects_incoherent_ready_states() -> None:
    series, prices, factors = _synthetic_replica_inputs()
    valid = _build(series, prices, factors).model_dump(mode="python")
    cases = [
        ({"available": False}, "Unavailable passive replicas cannot use the ready gate"),
        ({"gate": "not_generated"}, "Available passive replicas require the ready gate"),
        ({"compilation_id": None}, "require compilation and generation lineage"),
        ({"training_observations": 0}, "require training and holdout observations"),
        ({"weights": []}, "require one to five proxy weights"),
        (
            {"weights": [{**valid["weights"][0], "weight": 0.5}]},
            "weights must sum to one",
        ),
        ({"factor_loadings": []}, "require loadings, diagnostics, and points"),
        ({"full_start_date": None}, "require explicit start and end dates"),
        ({"full_observations": 1}, "path length must match"),
        ({"full_period_metrics": []}, "require same-interval metric catalogs"),
        ({"full_points": []}, "require a complete comparison path"),
    ]
    for update, message in cases:
        with pytest.raises(ValueError, match=message):
            PassiveReplicaAnalysis.model_validate({**valid, **update})

    unmatched_points = [dict(point) for point in valid["full_points"]]
    unmatched_points[0]["portfolio_volatility_matched_to_replica_cumulative_return"] = None
    with pytest.raises(ValueError, match="V3 passive replica formula"):
        PassiveReplicaAnalysis.model_validate({**valid, "full_points": unmatched_points})


def test_frozen_performance_path_extends_beyond_factor_source_end_date() -> None:
    series, prices, factors = _synthetic_replica_inputs(340)
    factor_rows_ending_early = factors[:-20]

    replica = _build(series, prices, factor_rows_ending_early)

    assert factor_rows_ending_early[-1].observation_date < series.end_date
    assert replica.full_end_date == series.end_date
    assert replica.holdout_end_date == series.end_date
    assert replica.as_of_date == series.end_date
    factor_holdout_observations = len(factor_rows_ending_early) - replica.training_observations
    assert replica.holdout_observations > factor_holdout_observations


def test_v1_stored_replica_remains_readable_without_full_history_fields() -> None:
    series, prices, factors = _synthetic_replica_inputs()
    payload = _build(series, prices, factors).model_dump(mode="json")
    payload["formula_version"] = "ff6_holdout_subset_v1"
    for key in (
        "full_start_date",
        "full_end_date",
        "full_observations",
        "return_convention",
        "full_period_metrics",
        "full_period_portfolio_metrics",
        "full_period_benchmark_metrics",
        "full_points",
    ):
        payload.pop(key)

    restored = PassiveReplicaAnalysis.model_validate(payload)

    assert restored.available is True
    assert restored.points
    assert restored.full_points == []
    assert restored.full_period_metrics == []


def test_v2_stored_replica_derives_replica_volatility_match_without_refitting() -> None:
    series, prices, factors = _synthetic_replica_inputs()
    current = _build(series, prices, factors)
    payload = current.model_dump(mode="json")
    payload["formula_version"] = "ff6_frozen_path_v2"
    for key in ("points", "full_points"):
        for point in payload[key]:
            point.pop("portfolio_volatility_matched_to_replica_cumulative_return")
    stored = PassiveReplicaAnalysis.model_validate(payload)

    projected = passive_replica_with_derived_volatility_match(stored)

    assert all(
        point.portfolio_volatility_matched_to_replica_cumulative_return is None
        for point in stored.full_points
    )
    assert [
        point.portfolio_volatility_matched_to_replica_cumulative_return
        for point in projected.full_points
    ] == pytest.approx(
        [
            point.portfolio_volatility_matched_to_replica_cumulative_return
            for point in current.full_points
        ]
    )


def test_holdout_changes_do_not_change_training_selected_weights() -> None:
    series, prices, factors = _synthetic_replica_inputs()
    first = _build(series, prices, factors)
    split_point = first.training_observations + 1
    changed_points = list(series.points)
    for index in range(split_point, len(changed_points)):
        point = changed_points[index]
        changed_points[index] = point.model_copy(
            update={"daily_return": float(point.daily_return or 0.0) - 0.002}
        )
    changed = series.model_copy(update={"points": changed_points})

    second = _build(changed, prices, factors)

    first_weights = {item.symbol: item.weight for item in first.weights}
    second_weights = {item.symbol: item.weight for item in second.weights}
    assert second_weights == pytest.approx(first_weights)
    assert second.diagnostics is not None and first.diagnostics is not None
    assert second.diagnostics.holdout_residual_return != pytest.approx(
        first.diagnostics.holdout_residual_return
    )


def test_blocks_when_common_history_cannot_support_holdout() -> None:
    series, prices, factors = _synthetic_replica_inputs(220)

    with pytest.raises(PassiveReplicaError, match="at least 252") as captured:
        _build(series, prices, factors)

    assert captured.value.code == "common_history_insufficient"
    assert captured.value.gate == "insufficient_history"


class _SyntheticPriceProvider:
    provider_name = "tiingo"

    def __init__(self) -> None:
        self.calls = 0

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        self.calls += 1
        return [
            BenchmarkPricePoint(
                price_date=start_date + timedelta(days=index),
                adjusted_close=100.0 + index,
            )
            for index in range((end_date - start_date).days + 1)
        ]


def test_adjusted_close_cache_avoids_repeated_provider_calls(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "replica-cache.sqlite3")
    repository.ensure_schema()
    provider = _SyntheticPriceProvider()
    policy = AdjustedCloseCachePolicy(ttl_hours=12)

    first = sync_adjusted_close_cache(
        repository,
        provider,
        "SPY",
        date(2025, 1, 1),
        date(2026, 1, 1),
        policy=policy,
    )
    second = sync_adjusted_close_cache(
        repository,
        provider,
        "SPY",
        date(2025, 1, 1),
        date(2026, 1, 1),
        policy=policy,
    )

    assert first.status == "refreshed"
    assert second.status == "cached"
    assert provider.calls == 1


def test_governed_catalog_is_unique_and_uses_official_https_sources() -> None:
    symbols = [item.symbol for item in PASSIVE_REPLICA_CATALOG]
    assert symbols == ["SPY", "IWM", "IVE", "IVW", "QUAL", "MTUM", "USMV", "VYM"]
    assert len(symbols) == len(set(symbols))
    assert all(item.official_url.startswith("https://") for item in PASSIVE_REPLICA_CATALOG)


class _CatalogPriceProvider:
    provider_name = "tiingo"

    def __init__(self, prices: dict[str, list[BenchmarkPricePoint]]) -> None:
        self.prices = prices
        self.calls: list[str] = []

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        self.calls.append(symbol)
        points = [
            point for point in self.prices[symbol] if start_date <= point.price_date <= end_date
        ]
        if points and points[0].price_date > start_date:
            points.insert(
                0,
                BenchmarkPricePoint(
                    price_date=start_date,
                    adjusted_close=points[0].adjusted_close,
                ),
            )
        return points


class _RateLimitedCatalogPriceProvider(_CatalogPriceProvider):
    def __init__(
        self,
        prices: dict[str, list[BenchmarkPricePoint]],
        *,
        fail_symbol: str,
    ) -> None:
        super().__init__(prices)
        self.fail_symbol = fail_symbol
        self.failures_remaining = 1

    def fetch_adjusted_closes(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[BenchmarkPricePoint]:
        if symbol == self.fail_symbol and self.failures_remaining:
            self.calls.append(symbol)
            self.failures_remaining -= 1
            raise MarketDataProviderError(
                "provider_rate_limited",
                "Synthetic provider quota reached.",
                retry_at=datetime.now(UTC) + timedelta(hours=1),
            )
        return super().fetch_adjusted_closes(symbol, start_date, end_date)


class _SyntheticFactorSource:
    def __init__(self, factors: list[PublicFactorObservation]) -> None:
        self.factors = factors
        self.failure: FactorProviderError | None = None

    def fetch_daily_factors(self) -> PublicFactorDataset:
        if self.failure is not None:
            raise self.failure
        return PublicFactorDataset(
            points=self.factors,
            source_version="synthetic_ff6_v1",
            as_of_date=self.factors[-1].observation_date,
            retrieved_at=datetime.now(UTC),
        )


def _api_portfolio(
    repository: PortfolioRepository,
    series: DailyReturnSeries,
) -> str:
    record = repository.create_portfolio(
        "Synthetic replica portfolio",
        "Synthetic test evidence",
        series.end_date or date(2025, 1, 1),
        [
            Holding(
                symbol="AAA",
                name="Synthetic holding",
                quantity=100,
                price=100,
                market_value=10_000,
                cost_basis=9_000,
            )
        ],
        [],
        [],
        daily_returns=series,
    )
    return record.id


def test_expired_passive_replica_worker_cannot_mutate_compilation(tmp_path) -> None:
    series, _, _ = _synthetic_replica_inputs()
    path = tmp_path / "replica-lease.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    portfolio_id = _api_portfolio(repository, series)
    progress = PassiveReplicaCompilationProgress(total_symbols=len(PASSIVE_REPLICA_CATALOG))
    compilation, created = repository.create_or_get_passive_replica_compilation(
        portfolio_id,
        provider="synthetic-provider",
        catalog_version=PASSIVE_REPLICA_CATALOG_VERSION,
        input_fingerprint="synthetic-fingerprint",
        progress=progress,
    )
    assert created is True
    worker_token = repository.claim_passive_replica_compilation(compilation.id)
    assert worker_token is not None
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE passive_replica_compilations SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", compilation.id),
        )

    issue = PassiveReplicaCompilationIssue(
        code="provider_rate_limited",
        message="Synthetic pause.",
        stage="market_data",
        retryable=True,
    )
    with pytest.raises(PassiveReplicaCompilationTransitionError):
        repository.set_passive_replica_compilation_stage(
            compilation.id,
            "market_data",
            worker_token=worker_token,
        )
    with pytest.raises(PassiveReplicaCompilationTransitionError):
        repository.set_passive_replica_compilation_progress(
            compilation.id,
            progress,
            worker_token=worker_token,
        )
    with pytest.raises(PassiveReplicaCompilationTransitionError):
        repository.pause_passive_replica_compilation(
            compilation.id,
            issue,
            progress,
            retry_at=datetime.now(UTC) + timedelta(minutes=1),
            worker_token=worker_token,
        )
    with pytest.raises(PassiveReplicaCompilationTransitionError):
        repository.fail_passive_replica_compilation(
            compilation.id,
            issue,
            blocked=False,
            worker_token=worker_token,
        )


def test_api_compiles_persists_and_reuses_cached_candidate_prices(tmp_path, monkeypatch) -> None:
    series, prices, factors = _synthetic_replica_inputs()
    repository = PortfolioRepository(tmp_path / "replica-api.sqlite3")
    repository.ensure_schema()
    portfolio_id = _api_portfolio(repository, series)
    provider = _CatalogPriceProvider(prices)
    factor_source = _SyntheticFactorSource(factors)
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", provider)
    monkeypatch.setattr(api_main, "passive_replica_factor_source", factor_source)
    monkeypatch.setattr(api_main, "benchmark_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        first = client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/passive-replica-compilations/latest")
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        second = client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
        second_latest = client.get(
            f"/api/portfolios/{portfolio_id}/passive-replica-compilations/latest"
        )

    assert first.status_code == 202
    assert latest.json()["status"] == "ready"
    assert latest.json()["stage"] == "complete"
    assert dashboard.json()["passive_replica"]["available"] is True
    assert dashboard.json()["passive_replica"]["compilation_id"] == latest.json()["id"]
    assert len(dashboard.json()["passive_replica"]["comparison_metrics"]) == 4
    assert dashboard.json()["passive_replica"]["full_observations"] == series.return_observations
    assert dashboard.json()["passive_replica"]["full_end_date"] == series.end_date.isoformat()
    assert len(dashboard.json()["passive_replica"]["full_period_metrics"]) > 20
    assert len(dashboard.json()["passive_replica_catalog"]) == 8
    assert second.status_code == 202
    assert second_latest.json()["status"] == "ready"
    assert provider.calls == [item.symbol for item in PASSIVE_REPLICA_CATALOG]


def test_demo_replica_is_prepared_automatically_from_bundled_observed_evidence(
    tmp_path,
    monkeypatch,
) -> None:
    series, _, _ = _synthetic_replica_inputs()
    series = series.model_copy(
        update={
            "evidence_status": "hypothetical_historical",
            "methodology": "Illustrative portfolio from deterministic synthetic paths",
            "points": [
                point.model_copy(update={"evidence_status": "hypothetical_historical"})
                for point in series.points
            ],
        }
    )
    repository = PortfolioRepository(tmp_path / "demo-replica.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Illustrative historical portfolio",
        "Historical demo",
        series.end_date or date(2025, 1, 1),
        [Holding(symbol="AAA", name="Synthetic holding", quantity=1, market_value=100)],
        [],
        [],
        is_demo=True,
    )
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", None)
    monkeypatch.setattr(
        api_main,
        "_passive_replica_daily_returns",
        lambda portfolio_id: series if portfolio_id == record.id else None,
    )
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    asyncio.run(api_main._ensure_demo_passive_replicas())

    replica = repository.get_passive_replica(record.id)
    first_run = repository.get_latest_passive_replica_compilation(record.id)
    assert replica is not None
    assert replica.available is True
    assert replica.evidence_status == "hypothetical_historical"
    assert first_run is not None
    assert first_run.status == "ready"
    assert first_run.provider == BUNDLED_DEMO_PROVIDER
    assert first_run.progress.cached_symbols == 0
    assert first_run.progress.fetched_symbols == len(PASSIVE_REPLICA_CATALOG)
    assert BUNDLED_DEMO_SOURCE_LABEL in replica.source_label
    assert replica.factor_source_version == BUNDLED_DEMO_FACTOR_VERSION

    asyncio.run(api_main._ensure_demo_passive_replicas())

    latest = repository.get_latest_passive_replica_compilation(record.id)
    assert latest is not None
    assert latest.id == first_run.id


def test_rate_limited_replica_resumes_same_compilation_without_refetching_checkpoints(
    tmp_path,
    monkeypatch,
) -> None:
    series, prices, factors = _synthetic_replica_inputs()
    repository = PortfolioRepository(tmp_path / "replica-resume.sqlite3")
    repository.ensure_schema()
    portfolio_id = _api_portfolio(repository, series)
    provider = _RateLimitedCatalogPriceProvider(prices, fail_symbol="IVE")
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", provider)
    monkeypatch.setattr(
        api_main,
        "passive_replica_factor_source",
        _SyntheticFactorSource(factors),
    )
    monkeypatch.setattr(api_main, "benchmark_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        response = client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
        paused = client.get(
            f"/api/portfolios/{portfolio_id}/passive-replica-compilations/latest"
        ).json()

    assert response.status_code == 202
    assert paused["status"] == "paused"
    assert paused["issue"]["code"] == "provider_rate_limited"
    assert paused["progress"]["completed_symbol_ids"] == ["SPY", "IWM"]
    assert paused["progress"]["active_symbol"] == "IVE"
    compilation_id = paused["id"]

    with closing(sqlite3.connect(repository.path)) as connection, connection:
        connection.execute(
            "UPDATE passive_replica_compilations SET next_retry_at = ? WHERE id = ?",
            ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), compilation_id),
        )
    asyncio.run(api_main._resume_due_passive_replica_compilations())

    completed = repository.get_passive_replica_compilation(compilation_id)
    assert completed is not None
    assert completed.status == "ready"
    assert completed.progress.completed_symbols == len(PASSIVE_REPLICA_CATALOG)
    assert provider.calls.count("SPY") == 1
    assert provider.calls.count("IWM") == 1
    assert provider.calls.count("IVE") == 2


def test_replica_requests_missing_symbols_before_refreshing_stale_complete_ranges(
    tmp_path,
    monkeypatch,
) -> None:
    series, prices, factors = _synthetic_replica_inputs()
    repository = PortfolioRepository(tmp_path / "replica-missing-first.sqlite3")
    repository.ensure_schema()
    portfolio_id = _api_portfolio(repository, series)
    fetch_start = (series.start_date or date(2024, 1, 2)) - timedelta(days=10)
    seed = _CatalogPriceProvider(prices)
    repository.upsert_market_prices(
        "SPY",
        "tiingo",
        seed.fetch_adjusted_closes("SPY", fetch_start, series.end_date or fetch_start),
    )
    with closing(sqlite3.connect(repository.path)) as connection, connection:
        connection.execute(
            "UPDATE benchmark_prices SET fetched_at = ? WHERE symbol = 'SPY'",
            ((datetime.now(UTC) - timedelta(days=2)).isoformat(),),
        )
    provider = _RateLimitedCatalogPriceProvider(prices, fail_symbol="IWM")
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", provider)
    monkeypatch.setattr(
        api_main,
        "passive_replica_factor_source",
        _SyntheticFactorSource(factors),
    )
    monkeypatch.setattr(api_main, "benchmark_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
        paused = client.get(
            f"/api/portfolios/{portfolio_id}/passive-replica-compilations/latest"
        ).json()

    assert paused["status"] == "paused"
    assert provider.calls == ["IWM"]
    assert paused["progress"]["completed_symbols"] == 0


def test_dashboard_projects_v2_replica_volatility_match_without_provider_or_write(
    tmp_path,
    monkeypatch,
) -> None:
    series, prices, factors = _synthetic_replica_inputs()
    repository = PortfolioRepository(tmp_path / "replica-v2-read.sqlite3")
    repository.ensure_schema()
    portfolio_id = _api_portfolio(repository, series)
    provider = _CatalogPriceProvider(prices)
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", provider)
    monkeypatch.setattr(api_main, "passive_replica_factor_source", _SyntheticFactorSource(factors))
    monkeypatch.setattr(api_main, "benchmark_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        response = client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
    assert response.status_code == 202
    stored = repository.get_passive_replica(portfolio_id)
    assert stored is not None
    payload = stored.model_dump(mode="json")
    payload["formula_version"] = "ff6_frozen_path_v2"
    for key in ("points", "full_points"):
        for point in payload[key]:
            point.pop("portfolio_volatility_matched_to_replica_cumulative_return")
    with closing(sqlite3.connect(repository.path)) as connection, connection:
        connection.execute(
            "UPDATE passive_replicas SET payload_json = ? WHERE portfolio_id = ?",
            (json.dumps(payload), portfolio_id),
        )
    provider_calls_before_read = list(provider.calls)

    with TestClient(api_main.app) as client:
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")

    assert dashboard.status_code == 200
    projected_points = dashboard.json()["passive_replica"]["full_points"]
    assert projected_points
    assert all(
        point["portfolio_volatility_matched_to_replica_cumulative_return"] is not None
        for point in projected_points
    )
    assert provider.calls == provider_calls_before_read
    with closing(sqlite3.connect(repository.path)) as connection, connection:
        persisted = json.loads(
            connection.execute(
                "SELECT payload_json FROM passive_replicas WHERE portfolio_id = ?",
                (portfolio_id,),
            ).fetchone()[0]
        )
    assert all(
        "portfolio_volatility_matched_to_replica_cumulative_return" not in point
        for point in persisted["full_points"]
    )


def test_failed_refresh_preserves_prior_ready_replica(tmp_path, monkeypatch) -> None:
    series, prices, factors = _synthetic_replica_inputs()
    repository = PortfolioRepository(tmp_path / "replica-preserve.sqlite3")
    repository.ensure_schema()
    portfolio_id = _api_portfolio(repository, series)
    provider = _CatalogPriceProvider(prices)
    factor_source = _SyntheticFactorSource(factors)
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", provider)
    monkeypatch.setattr(api_main, "passive_replica_factor_source", factor_source)
    monkeypatch.setattr(api_main, "benchmark_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
        before = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        factor_source.failure = FactorProviderError(
            "public_factor_source_unavailable",
            "The public factor source is temporarily unavailable.",
            retryable=True,
        )
        refresh = client.post(f"/api/portfolios/{portfolio_id}/passive-replica-compilations")
        latest = client.get(
            f"/api/portfolios/{portfolio_id}/passive-replica-compilations/latest"
        ).json()
        after = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()

    assert refresh.status_code == 202
    assert latest["status"] == "failed"
    assert latest["prior_result_preserved"] is True
    assert after["passive_replica"] == before["passive_replica"]
