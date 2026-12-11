import asyncio
import csv
import io
import json
import sqlite3
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from app import main as api_main
from app.demo import demo_factor_model
from app.factor_data.orchestration import (
    AUTOMATED_FACTOR_FORMULA_VERSION,
    AUTOMATED_FACTOR_MODEL_ID,
    holdings_fingerprint,
    run_factor_compilation,
)
from app.factor_data.provider import (
    FactorProviderError,
    FactorProviderProgress,
    FactorProviderRequest,
    RemoteFactorEvidenceProvider,
)
from app.repo import (
    FactorCompilationSnapshotChangedError,
    FactorCompilationTransitionError,
    PortfolioRepository,
)
from fastapi.testclient import TestClient
from portfolio_analyst.analysis.factors import default_factor_policy, optimize_factor_transition
from portfolio_analyst.types import (
    FACTOR_KEYS,
    FactorCompilationIssue,
    FactorCompilationProgress,
    FactorEstimate,
    FactorExposureVector,
    FactorModelEvidence,
    FactorSourceReference,
    Holding,
    SecurityFactorProfile,
)

ROOT = Path(__file__).resolve().parents[1]


def _import_fixture(client: TestClient, name: str = "Automated factors") -> str:
    response = client.post(
        "/api/portfolios/import",
        data={"name": name},
        files={
            "positions_file": (
                "positions.csv",
                (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes(),
                "text/csv",
            )
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["portfolio"]["id"]


def _compiled_evidence() -> FactorModelEvidence:
    evidence = demo_factor_model()
    kinds = {
        "VTI": "fund",
        "VXUS": "fund",
        "QQQ": "fund",
        "SPAXX": "cash",
    }
    profiles = [
        profile.model_copy(
            update={
                "instrument_kind": (
                    "fund"
                    if profile.profile_kind == "completion_sleeve"
                    else kinds.get(profile.symbol, "equity")
                )
            }
        )
        for profile in evidence.profiles
    ]
    return evidence.model_copy(
        update={"profiles": profiles, "formula_version": "synthetic_formula_v1"}
    )


def _single_holding_evidence() -> FactorModelEvidence:
    return FactorModelEvidence(
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        source_label="Synthetic normalized provider",
        as_of_date=date(2026, 7, 10),
        benchmark="Synthetic broad benchmark",
        centering="Synthetic centered units",
        formula_version="synthetic_formula_v1",
        profiles=[
            SecurityFactorProfile(
                symbol="AAA",
                name="A",
                profile_kind="holding",
                instrument_kind="equity",
                sector="One",
                theme="One",
                country="US",
                exposures=FactorExposureVector(
                    **{key: 0 for key in FactorExposureVector.model_fields}
                ),
            )
        ],
    )


def _partial_tiered_evidence(symbols: list[str]) -> FactorModelEvidence:
    return FactorModelEvidence(
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        source_label="Synthetic tiered public-source evidence",
        as_of_date=date(2026, 7, 10),
        benchmark="Synthetic portfolio cross-section",
        centering="Synthetic portfolio-relative normalized units",
        formula_version="synthetic_tiered_v1",
        schema_version=2,
        source_manifest=[
            FactorSourceReference(
                source_label="Synthetic direct source",
                source_version="direct_v1",
                as_of_date=date(2026, 7, 10),
            ),
            FactorSourceReference(
                source_label="Synthetic evidence policy",
                source_version="policy_v1",
                as_of_date=date(2026, 7, 10),
            ),
        ],
        profiles=[
            SecurityFactorProfile(
                symbol=symbol,
                name=f"Synthetic {symbol}",
                profile_kind="holding",
                instrument_kind="equity",
                sector="Unclassified",
                theme="Unclassified",
                country="Unknown",
                factor_estimates=[
                    FactorEstimate(
                        key=key,
                        value=float(index - 2) / 2 if key == "beta" else None,
                        tier="direct_characteristic" if key == "beta" else "unavailable",
                        source_label=(
                            "Synthetic direct source"
                            if key == "beta"
                            else "Synthetic evidence policy"
                        ),
                        source_version="direct_v1" if key == "beta" else "policy_v1",
                        as_of_date=date(2026, 7, 10) if key == "beta" else None,
                        observation_start_date=date(2025, 7, 10) if key == "beta" else None,
                        observation_end_date=date(2026, 7, 10) if key == "beta" else None,
                        observation_count=252 if key == "beta" else 0,
                        formula_version=(
                            "synthetic_direct_v1" if key == "beta" else "synthetic_policy_v1"
                        ),
                        reason_code=None if key == "beta" else "no_reliable_public_mapping",
                        reason=None if key == "beta" else "No qualifying direct mapping.",
                    )
                    for key in FACTOR_KEYS
                ],
            )
            for index, symbol in enumerate(symbols)
        ],
    )


def _factor_csv(evidence: FactorModelEvidence) -> bytes:
    output = io.StringIO()
    fieldnames = [
        "symbol",
        "name",
        "profile_kind",
        "instrument_kind",
        "sector",
        "theme",
        "country",
        *FactorExposureVector.model_fields,
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for profile in evidence.profiles:
        writer.writerow(
            {
                "symbol": profile.symbol,
                "name": profile.name,
                "profile_kind": profile.profile_kind,
                "instrument_kind": profile.instrument_kind,
                "sector": profile.sector,
                "theme": profile.theme,
                "country": profile.country,
                **profile.exposures.model_dump(),
            }
        )
    return output.getvalue().encode()


class FakeFactorProvider:
    provider_name = "synthetic-test-provider"

    def __init__(
        self,
        evidence: FactorModelEvidence,
        callback: Callable[[], None] | None = None,
    ) -> None:
        self.evidence = evidence
        self.callback = callback
        self.requests: list[FactorProviderRequest] = []

    def fetch_factor_model(
        self,
        request: FactorProviderRequest,
        progress: FactorProviderProgress | None = None,
    ) -> FactorModelEvidence:
        del progress
        self.requests.append(request)
        if self.callback:
            self.callback()
        return self.evidence


class QuotaThenReadyFactorProvider:
    provider_name = "tiingo_french_public"

    def __init__(self, evidence: FactorModelEvidence) -> None:
        self.evidence = evidence
        self.calls = 0
        self.retry_at = datetime.now(UTC) + timedelta(hours=1)

    def fetch_factor_model(
        self,
        request: FactorProviderRequest,
        progress: FactorProviderProgress | None = None,
    ) -> FactorModelEvidence:
        self.calls += 1
        assert progress is not None
        if self.calls == 1:
            assert progress.on_price_ready is not None
            progress.on_price_ready(request.holdings[0].symbol, False)
            raise FactorProviderError(
                "provider_rate_limited",
                "Synthetic Tiingo quota pause.",
                retryable=True,
                retry_at=self.retry_at,
            )
        assert request.holdings[0].symbol in progress.completed_symbols
        return self.evidence


def _single_holding_compilation(repository: PortfolioRepository):
    record = repository.create_portfolio(
        "Lease test",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="A", quantity=1, market_value=100)],
        [],
        [],
    )
    holdings = repository.get_holdings(record.id)
    compilation = repository.create_factor_compilation(
        record.id,
        provider="synthetic-test-provider",
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=1),
        analysis_ready=False,
        rebalance_ready=False,
    )
    return record, compilation


def test_no_provider_creates_persisted_blocked_compilation(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", None)
    monkeypatch.delenv("PORTFOLIO_FACTOR_PROVIDER_URL", raising=False)
    monkeypatch.delenv("PORTFOLIO_FACTOR_PROVIDER_TOKEN", raising=False)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        created = client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")

    assert created.status_code == 202
    payload = created.json()
    assert payload["status"] == "blocked"
    assert payload["stage"] == "provider_preflight"
    assert [issue["code"] for issue in payload["issues"]] == ["provider_not_configured"]
    assert payload["analysis_ready"] is False
    assert payload["previous_model_preserved"] is False
    assert latest.json() == payload
    assert dashboard.json()["factor_compilation"] == payload


def test_tiingo_configuration_selects_public_source_compiler(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    public_provider = FakeFactorProvider(_compiled_evidence())
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", None)
    monkeypatch.setattr(
        api_main,
        "public_source_factor_provider_from_env",
        lambda *_: public_provider,
    )
    monkeypatch.delenv("PORTFOLIO_FACTOR_PROVIDER_URL", raising=False)
    monkeypatch.setenv("TIINGO_API_KEY", "backend-only-test-key")

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        response = client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")

    assert response.status_code == 202
    assert latest.json()["status"] == "ready"
    assert len(public_provider.requests) == 1


def test_partial_compilation_persists_coverage_counts_and_scoped_issues(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    symbols = ["AAA", "BBB", "CCC", "DDD", "EEE"]
    holdings = [
        Holding(
            symbol=symbol,
            name=f"Synthetic {symbol}",
            quantity=1,
            market_value=value,
        )
        for symbol, value in zip(symbols, [50, 20, 15, 10, 5], strict=True)
    ]
    portfolio = repository.create_portfolio(
        "Tiered compilation",
        "Synthetic",
        date(2026, 7, 10),
        holdings,
        [],
        [],
    )
    compilation = repository.create_factor_compilation(
        portfolio.id,
        provider="synthetic-public-source",
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(portfolio, holdings),
        progress=FactorCompilationProgress(total_holdings=len(holdings)),
        analysis_ready=False,
        rebalance_ready=False,
    )

    run_factor_compilation(
        repository,
        compilation.id,
        FakeFactorProvider(_partial_tiered_evidence(symbols)),
    )

    result = repository.get_factor_compilation(compilation.id)
    assert result is not None
    assert result.status == "ready"
    assert result.analysis_ready is True
    assert result.rebalance_ready is False
    assert result.progress.direct_estimates == 5
    assert result.progress.unavailable_estimates == 45
    assert result.progress.covered_holdings == 5
    coverage = {item.key: item for item in result.progress.factor_coverage}
    assert coverage["beta"].gate == "ready"
    assert coverage["beta"].coverage.direct_weight == pytest.approx(1)
    assert coverage["size"].gate == "missing_evidence"
    assert coverage["size"].coverage.unavailable_weight == pytest.approx(1)
    assert {issue.scope for issue in result.issues} == {"analysis", "rebalance"}
    assert any(issue.code == "scoped_factor_scenario_unavailable" for issue in result.issues)
    persisted = repository.get_factor_model(portfolio.id)
    assert persisted is not None
    assert persisted.schema_version == 2


def test_fake_provider_compiles_atomically_and_dashboard_never_refetches(
    tmp_path, monkeypatch
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    provider = FakeFactorProvider(_compiled_evidence())
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        created = client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")
        first_dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        second_dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")

    assert created.status_code == 202
    assert latest.json()["status"] == "ready"
    assert latest.json()["stage"] == "complete"
    assert latest.json()["analysis_ready"] is True
    assert latest.json()["rebalance_ready"] is True
    assert latest.json()["previous_model_preserved"] is False
    assert first_dashboard.json()["factor_analysis"]["available"] is True
    assert second_dashboard.json()["factor_compilation"]["status"] == "ready"
    assert len(provider.requests) == 1
    request_payload = provider.requests[0].model_dump(mode="json")
    assert set(request_payload) == {"as_of_date", "holdings"}
    assert all(
        set(holding) == {"symbol", "name", "security_type"}
        for holding in request_payload["holdings"]
    )
    assert not any(
        forbidden in json.dumps(request_payload).casefold()
        for forbidden in ("market_value", "weight", "quantity", "cost_basis")
    )
    stored = repository.get_factor_model(portfolio_id)
    assert stored is not None
    assert stored.model_id == AUTOMATED_FACTOR_MODEL_ID
    assert stored.formula_version == "synthetic_formula_v1"
    assert latest.json()["formula_version"] == "synthetic_formula_v1"
    assert stored.origin == "compiled_provider"
    assert stored.provider == provider.provider_name
    assert all(
        profile.instrument_kind != "unknown"
        for profile in stored.profiles
        if profile.profile_kind == "holding"
    )


def test_invalid_generated_model_preserves_previous_valid_model(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    previous = _compiled_evidence()
    incomplete = previous.model_copy(
        update={"profiles": [profile for profile in previous.profiles if profile.symbol != "SEZL"]}
    )
    provider = FakeFactorProvider(incomplete)
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        repository.replace_factor_model(portfolio_id, previous)
        stored_before = repository.get_factor_model(portfolio_id)
        response = client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")

    assert response.status_code == 202
    assert latest.json()["status"] == "blocked"
    assert latest.json()["stage"] == "validation"
    assert latest.json()["analysis_ready"] is True
    assert latest.json()["previous_model_preserved"] is True
    assert repository.get_factor_model(portfolio_id) == stored_before


def test_manual_attach_is_rejected_while_compilation_is_active(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        portfolio = repository.get_portfolio(portfolio_id)
        assert portfolio is not None
        holdings = repository.get_holdings(portfolio_id)
        repository.create_factor_compilation(
            portfolio_id,
            provider="synthetic-test-provider",
            model_id=AUTOMATED_FACTOR_MODEL_ID,
            formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
            snapshot_fingerprint=holdings_fingerprint(portfolio, holdings),
            progress=FactorCompilationProgress(total_holdings=len(holdings)),
            analysis_ready=False,
            rebalance_ready=False,
        )
        response = client.post(
            f"/api/portfolios/{portfolio_id}/factor-model",
            data={
                "model_id": "style_factor_proxy_v1",
                "source_label": "Synthetic manual replacement",
                "as_of_date": "2026-07-10",
                "benchmark": "Synthetic broad benchmark",
                "centering": "Synthetic centered units",
            },
            files={"profile_file": ("factors.csv", _factor_csv(_compiled_evidence()))},
        )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "factor_compilation_active"
    assert repository.get_factor_model(portfolio_id) is None


def test_manual_replacement_marks_ready_compilation_superseded(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    provider = FakeFactorProvider(_compiled_evidence())
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        ready = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")
        manual = client.post(
            f"/api/portfolios/{portfolio_id}/factor-model",
            data={
                "model_id": "style_factor_proxy_v1",
                "source_label": "Synthetic manual replacement",
                "as_of_date": "2026-07-10",
                "benchmark": "Synthetic broad benchmark",
                "centering": "Synthetic centered units",
            },
            files={"profile_file": ("factors.csv", _factor_csv(_compiled_evidence()))},
        )
        superseded = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")

    assert ready.json()["current_model"] is True
    assert manual.status_code == 200
    assert superseded.json()["status"] == "ready"
    assert superseded.json()["current_model"] is False
    assert manual.json()["factor_compilation"]["current_model"] is False


def test_changed_portfolio_fingerprint_blocks_attachment(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    portfolio_id = ""

    def mutate_portfolio() -> None:
        with closing(sqlite3.connect(repository.path)) as connection, connection:
            connection.execute(
                "UPDATE holdings SET market_value = market_value + 1 "
                "WHERE portfolio_id = ? AND symbol = 'SEZL'",
                (portfolio_id,),
            )

    provider = FakeFactorProvider(_compiled_evidence(), mutate_portfolio)
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")

    assert latest.json()["status"] == "blocked"
    assert latest.json()["issues"][0]["code"] == "portfolio_changed"
    assert repository.get_factor_model(portfolio_id) is None


@pytest.mark.parametrize(
    ("evidence_update", "expected_message"),
    [
        ({"formula_version": None}, "formula_version"),
        ({"formula_version": "official_model_v1"}, "must not imply"),
        ({"as_of_date": date(2026, 7, 11)}, "after the portfolio snapshot"),
    ],
)
def test_generated_lineage_requires_formula_and_no_future_evidence(
    tmp_path,
    monkeypatch,
    evidence_update,
    expected_message,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    provider = FakeFactorProvider(_compiled_evidence().model_copy(update=evidence_update))
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")

    assert latest.json()["status"] == "blocked"
    assert latest.json()["stage"] == "validation"
    assert expected_message in latest.json()["issues"][0]["message"]
    assert repository.get_factor_model(portfolio_id) is None


def test_unexpected_persistence_failure_reports_the_actual_stage(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    provider = FakeFactorProvider(_compiled_evidence())
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    def fail_persistence(*_args, **_kwargs):
        raise RuntimeError("synthetic storage failure")

    monkeypatch.setattr(repository, "complete_factor_compilation", fail_persistence)
    with TestClient(api_main.app) as client:
        portfolio_id = _import_fixture(client)
        client.post(f"/api/portfolios/{portfolio_id}/factor-compilations")
        latest = client.get(f"/api/portfolios/{portfolio_id}/factor-compilations/latest")

    assert latest.json()["status"] == "failed"
    assert latest.json()["stage"] == "persistence"
    assert latest.json()["issues"][0]["stage"] == "persistence"
    assert "synthetic storage failure" not in json.dumps(latest.json())
    assert repository.get_factor_model(portfolio_id) is None


def test_duplicate_positive_symbols_block_before_provider_request(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Duplicate symbols",
        "Synthetic",
        date(2026, 7, 10),
        [
            Holding(symbol="AAA", name="A", quantity=1, market_value=60),
            Holding(symbol="AAA", name="A duplicate", quantity=1, market_value=40),
        ],
        [],
        [],
    )
    provider = FakeFactorProvider(_compiled_evidence())
    holdings = repository.get_holdings(record.id)
    compilation = repository.create_factor_compilation(
        record.id,
        provider=provider.provider_name,
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=2),
        analysis_ready=False,
        rebalance_ready=False,
    )

    run_factor_compilation(repository, compilation.id, provider)

    terminal = repository.get_factor_compilation(compilation.id)
    assert terminal is not None
    assert terminal.status == "blocked"
    assert terminal.stage == "provider_preflight"
    assert provider.requests == []


def test_unexpired_job_survives_other_api_startup_then_expired_lease_is_recovered(
    tmp_path,
) -> None:
    path = tmp_path / "test.sqlite3"
    first_api = PortfolioRepository(path)
    second_api = PortfolioRepository(path)
    first_api.ensure_schema()
    record = first_api.create_portfolio(
        "Interrupted",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="A", quantity=1, market_value=100)],
        [],
        [],
    )
    holdings = first_api.get_holdings(record.id)
    compilation = first_api.create_factor_compilation(
        record.id,
        provider="synthetic-test-provider",
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=1),
        analysis_ready=False,
        rebalance_ready=False,
    )
    worker_token = first_api.claim_factor_compilation(compilation.id)
    assert worker_token is not None
    first_api.set_factor_compilation_state(
        compilation.id,
        status="running",
        stage="provider_request",
        worker_token=worker_token,
    )

    # Starting a second API process against the same local-main DB must not kill live work.
    assert second_api.recover_stale_factor_compilations() == 0
    still_running = second_api.get_factor_compilation(compilation.id)
    assert still_running is not None
    assert still_running.status == "running"

    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", compilation.id),
        )
    assert second_api.recover_stale_factor_compilations() == 1

    recovered = second_api.get_factor_compilation(compilation.id)
    assert recovered is not None
    assert recovered.status == "failed"
    assert recovered.stage == "provider_request"
    assert recovered.issues[0].stage == "provider_request"
    assert recovered.issues[0].code == "worker_lease_expired"


def test_status_poll_reaps_a_lease_that_expired_after_startup(tmp_path) -> None:
    path = tmp_path / "test.sqlite3"
    first_api = PortfolioRepository(path)
    polling_api = PortfolioRepository(path)
    first_api.ensure_schema()
    record, compilation = _single_holding_compilation(first_api)

    assert polling_api.recover_stale_factor_compilations() == 0
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", compilation.id),
        )

    latest = polling_api.get_latest_factor_compilation(record.id)

    assert latest is not None
    assert latest.status == "failed"
    assert latest.issues[0].code == "worker_lease_expired"
    assert latest.issues[0].retryable is True


def test_create_reaps_expired_job_before_returning_active(tmp_path) -> None:
    path = tmp_path / "test.sqlite3"
    first_api = PortfolioRepository(path)
    retrying_api = PortfolioRepository(path)
    first_api.ensure_schema()
    record, expired = _single_holding_compilation(first_api)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", expired.id),
        )
    holdings = retrying_api.get_holdings(record.id)

    replacement, created = retrying_api.create_or_get_factor_compilation(
        record.id,
        provider="synthetic-test-provider",
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=1),
        analysis_ready=False,
        rebalance_ready=False,
    )

    assert created is True
    assert replacement.id != expired.id
    recovered = first_api.get_factor_compilation(expired.id)
    assert recovered is not None
    assert recovered.status == "failed"


def test_quota_pause_checkpoints_and_auto_resumes_the_same_factor_run(
    tmp_path,
    monkeypatch,
) -> None:
    path = tmp_path / "factor-resume.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Quota resume",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="A", quantity=1, market_value=100)],
        [],
        [],
    )
    holdings = repository.get_holdings(record.id)
    compilation = repository.create_factor_compilation(
        record.id,
        provider="tiingo_french_public",
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=1),
        analysis_ready=False,
        rebalance_ready=False,
    )
    provider = QuotaThenReadyFactorProvider(_single_holding_evidence())

    run_factor_compilation(repository, compilation.id, provider)

    paused = repository.get_factor_compilation(compilation.id)
    assert paused is not None
    assert paused.status == "paused"
    assert paused.completed_at is None
    assert paused.next_retry_at == provider.retry_at
    assert paused.progress.completed_holdings == 1
    assert paused.progress.fetched_holdings == 1
    assert paused.progress.completed_symbol_ids == ["AAA"]
    assert paused.issues[0].code == "provider_rate_limited"
    active, created = repository.create_or_get_factor_compilation(
        record.id,
        provider=provider.provider_name,
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=1),
        analysis_ready=False,
        rebalance_ready=False,
    )
    assert created is False
    assert active.id == compilation.id

    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET next_retry_at = ? WHERE id = ?",
            ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), compilation.id),
        )
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", provider)

    asyncio.run(api_main._resume_due_factor_compilations())

    ready = repository.get_factor_compilation(compilation.id)
    assert ready is not None
    assert ready.status == "ready"
    assert ready.id == compilation.id
    assert ready.next_retry_at is None
    assert ready.progress.completed_symbol_ids == ["AAA"]
    assert provider.calls == 2


def test_concurrent_create_and_claim_have_exactly_one_owner(tmp_path) -> None:
    path = tmp_path / "test.sqlite3"
    setup_repository = PortfolioRepository(path)
    setup_repository.ensure_schema()
    record = setup_repository.create_portfolio(
        "Concurrent lease",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="A", quantity=1, market_value=100)],
        [],
        [],
    )
    holdings = setup_repository.get_holdings(record.id)
    barrier = threading.Barrier(2)

    def create(repository: PortfolioRepository):
        barrier.wait()
        return repository.create_or_get_factor_compilation(
            record.id,
            provider="synthetic-test-provider",
            model_id=AUTOMATED_FACTOR_MODEL_ID,
            formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
            snapshot_fingerprint=holdings_fingerprint(record, holdings),
            progress=FactorCompilationProgress(total_holdings=1),
            analysis_ready=False,
            rebalance_ready=False,
        )

    repositories = [PortfolioRepository(path), PortfolioRepository(path)]
    with ThreadPoolExecutor(max_workers=2) as executor:
        created_results = list(executor.map(create, repositories))

    assert len({compilation.id for compilation, _ in created_results}) == 1
    assert sorted(created for _, created in created_results) == [False, True]
    compilation_id = created_results[0][0].id
    claim_barrier = threading.Barrier(2)

    def claim(repository: PortfolioRepository):
        claim_barrier.wait()
        return repository.claim_factor_compilation(compilation_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        tokens = list(executor.map(claim, repositories))

    assert sum(token is not None for token in tokens) == 1


def test_terminal_and_wrong_stage_completion_cannot_replace_model(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    _, compilation = _single_holding_compilation(repository)
    worker_token = repository.claim_factor_compilation(compilation.id)
    assert worker_token is not None
    repository.set_factor_compilation_state(
        compilation.id,
        status="running",
        stage="provider_request",
        worker_token=worker_token,
    )

    with pytest.raises(FactorCompilationTransitionError, match="persistence-ready"):
        repository.complete_factor_compilation(
            compilation.id,
            _single_holding_evidence(),
            FactorCompilationProgress(total_holdings=1, completed_holdings=1),
            worker_token=worker_token,
        )
    assert repository.get_factor_model(compilation.portfolio_id) is None

    repository.set_factor_compilation_state(
        compilation.id,
        status="blocked",
        stage="provider_request",
        worker_token=worker_token,
    )
    with pytest.raises(FactorCompilationTransitionError, match="Terminal"):
        repository.set_factor_compilation_state(
            compilation.id,
            status="running",
            stage="validation",
            worker_token=worker_token,
        )
    with pytest.raises(FactorCompilationTransitionError, match="persistence-ready"):
        repository.complete_factor_compilation(
            compilation.id,
            _single_holding_evidence(),
            FactorCompilationProgress(total_holdings=1, completed_holdings=1),
            worker_token=worker_token,
        )
    assert repository.get_factor_model(compilation.portfolio_id) is None


def test_completion_rechecks_portfolio_fingerprint_inside_write_transaction(tmp_path) -> None:
    path = tmp_path / "test.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    _, compilation = _single_holding_compilation(repository)
    worker_token = repository.claim_factor_compilation(compilation.id)
    assert worker_token is not None
    repository.set_factor_compilation_state(
        compilation.id,
        status="running",
        stage="persistence",
        worker_token=worker_token,
    )
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE holdings SET market_value = market_value + 1 WHERE portfolio_id = ?",
            (compilation.portfolio_id,),
        )

    with pytest.raises(FactorCompilationSnapshotChangedError):
        repository.complete_factor_compilation(
            compilation.id,
            _single_holding_evidence(),
            FactorCompilationProgress(total_holdings=1, completed_holdings=1),
            worker_token=worker_token,
        )

    assert repository.get_factor_model(compilation.portfolio_id) is None
    still_running = repository.get_factor_compilation(compilation.id)
    assert still_running is not None
    assert still_running.status == "running"
    assert still_running.stage == "persistence"


def test_expired_worker_cannot_write_after_polling_api_recovers_job(tmp_path) -> None:
    path = tmp_path / "test.sqlite3"
    worker_api = PortfolioRepository(path)
    polling_api = PortfolioRepository(path)
    worker_api.ensure_schema()
    _, compilation = _single_holding_compilation(worker_api)
    worker_token = worker_api.claim_factor_compilation(compilation.id)
    assert worker_token is not None
    worker_api.set_factor_compilation_state(
        compilation.id,
        status="running",
        stage="persistence",
        worker_token=worker_token,
    )
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", compilation.id),
        )

    assert polling_api.get_factor_compilation(compilation.id).status == "failed"  # type: ignore[union-attr]
    with pytest.raises(FactorCompilationTransitionError):
        worker_api.complete_factor_compilation(
            compilation.id,
            _single_holding_evidence(),
            FactorCompilationProgress(total_holdings=1, completed_holdings=1),
            worker_token=worker_token,
        )
    assert polling_api.get_factor_model(compilation.portfolio_id) is None


def test_expired_factor_worker_cannot_extend_or_pause_its_lease(tmp_path) -> None:
    path = tmp_path / "test.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    _, compilation = _single_holding_compilation(repository)
    worker_token = repository.claim_factor_compilation(compilation.id)
    assert worker_token is not None
    repository.set_factor_compilation_state(
        compilation.id,
        status="running",
        stage="provider_request",
        worker_token=worker_token,
    )
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE factor_compilations SET lease_expires_at = ? WHERE id = ?",
            ("2000-01-01T00:00:00+00:00", compilation.id),
        )

    progress = FactorCompilationProgress(total_holdings=1)
    with pytest.raises(FactorCompilationTransitionError):
        repository.set_factor_compilation_progress(
            compilation.id,
            progress,
            worker_token=worker_token,
        )
    with pytest.raises(FactorCompilationTransitionError):
        repository.pause_factor_compilation(
            compilation.id,
            FactorCompilationIssue(
                code="provider_rate_limited",
                message="Synthetic pause.",
                stage="provider_request",
                retryable=True,
            ),
            progress,
            retry_at=datetime.now(UTC) + timedelta(minutes=1),
            worker_token=worker_token,
        )


def test_atomic_claim_prevents_duplicate_provider_fanout(tmp_path) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Claim test",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="A", quantity=1, market_value=100)],
        [],
        [],
    )
    provider = FakeFactorProvider(
        FactorModelEvidence(
            model_id="style_factor_proxy_v2",
            source_label="Synthetic normalized provider",
            as_of_date=date(2026, 7, 10),
            benchmark="Synthetic broad benchmark",
            centering="Synthetic centered units",
            formula_version="synthetic_formula_v1",
            profiles=[
                SecurityFactorProfile(
                    symbol="AAA",
                    name="A",
                    profile_kind="holding",
                    instrument_kind="equity",
                    sector="One",
                    theme="One",
                    country="US",
                    exposures=FactorExposureVector(
                        **{key: 0 for key in FactorExposureVector.model_fields}
                    ),
                )
            ],
        )
    )
    holdings = repository.get_holdings(record.id)
    compilation = repository.create_factor_compilation(
        record.id,
        provider=provider.provider_name,
        model_id=AUTOMATED_FACTOR_MODEL_ID,
        formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
        snapshot_fingerprint=holdings_fingerprint(record, holdings),
        progress=FactorCompilationProgress(total_holdings=1),
        analysis_ready=False,
        rebalance_ready=False,
    )

    run_factor_compilation(repository, compilation.id, provider)
    run_factor_compilation(repository, compilation.id, provider)

    assert len(provider.requests) == 1
    assert repository.get_factor_compilation(compilation.id).status == "ready"  # type: ignore[union-attr]


def test_generated_instrument_kind_controls_direct_sector_constraints() -> None:
    zero = FactorExposureVector(**{key: 0 for key in FactorExposureVector.model_fields})
    holdings = [
        Holding(
            symbol="AAA",
            name="A",
            quantity=1,
            market_value=60,
            security_type="Margin",
        ),
        Holding(
            symbol="BBB",
            name="B",
            quantity=1,
            market_value=40,
            security_type="Margin",
        ),
    ]
    evidence = FactorModelEvidence(
        model_id="style_factor_proxy_v2",
        source_label="Synthetic normalized provider",
        as_of_date=date(2026, 7, 10),
        benchmark="Synthetic broad benchmark",
        centering="Synthetic centered units",
        profiles=[
            SecurityFactorProfile(
                symbol=symbol,
                name=symbol,
                profile_kind="holding",
                instrument_kind="equity",
                sector="Shared",
                theme="Shared",
                country="US",
                exposures=zero,
            )
            for symbol in ("AAA", "BBB")
        ]
        + [
            SecurityFactorProfile(
                symbol="CORE",
                name="Core",
                profile_kind="completion_sleeve",
                instrument_kind="fund",
                sector="Diversified core",
                theme="Diversified core",
                country="Global",
                exposures=zero,
            )
        ],
    )
    policy = default_factor_policy().model_copy(
        update={
            "max_position_weight": 1,
            "max_sector_weight": 0.5,
            "max_theme_weight": 0.5,
            "min_completion_weight": 0,
            "max_completion_sleeve_weight": 1,
            "turnover_limit": 1,
        }
    )

    result = optimize_factor_transition(date(2026, 7, 10), holdings, evidence, policy)

    assert result.solver_success is True
    sector = next(check for check in result.constraint_checks if check.key == "sector")
    assert sector.target_value == pytest.approx(0.5)
    assert sector.passed is True


def test_existing_factor_tables_are_migrated_in_place(tmp_path) -> None:
    path = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(
            """
            CREATE TABLE portfolios (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, source_label TEXT NOT NULL,
                snapshot_date TEXT NOT NULL, created_at TEXT NOT NULL,
                is_demo INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE factor_models (
                portfolio_id TEXT PRIMARY KEY, model_id TEXT NOT NULL,
                source_label TEXT NOT NULL, as_of_date TEXT NOT NULL,
                benchmark TEXT NOT NULL, centering TEXT NOT NULL
            );
            CREATE TABLE factor_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id TEXT NOT NULL,
                symbol TEXT NOT NULL, name TEXT NOT NULL, profile_kind TEXT NOT NULL,
                sector TEXT NOT NULL, theme TEXT NOT NULL, country TEXT NOT NULL,
                exposures_json TEXT NOT NULL, UNIQUE(portfolio_id, symbol)
            );
            CREATE TABLE factor_compilations (
                id TEXT PRIMARY KEY, portfolio_id TEXT NOT NULL, status TEXT NOT NULL,
                stage TEXT NOT NULL, provider TEXT NOT NULL, model_id TEXT NOT NULL,
                formula_version TEXT NOT NULL, snapshot_fingerprint TEXT NOT NULL,
                requested_at TEXT NOT NULL, started_at TEXT, completed_at TEXT,
                progress_json TEXT NOT NULL, issues_json TEXT NOT NULL,
                analysis_ready INTEGER NOT NULL DEFAULT 0,
                rebalance_ready INTEGER NOT NULL DEFAULT 0,
                previous_model_preserved INTEGER NOT NULL DEFAULT 0
            );
            """
        )

    repository = PortfolioRepository(path)
    repository.ensure_schema()

    with closing(sqlite3.connect(path)) as connection, connection:
        model_columns = {row[1] for row in connection.execute("PRAGMA table_info(factor_models)")}
        profile_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(factor_profiles)")
        }
        compilation_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(factor_compilations)")
        }
    expected_model_columns = {
        "origin",
        "compilation_id",
        "formula_version",
        "generated_at",
        "provider",
    }
    assert expected_model_columns <= model_columns
    assert "instrument_kind" in profile_columns
    assert {"lease_expires_at", "worker_token", "next_retry_at"} <= compilation_columns


def test_remote_provider_rejects_unsafe_url_content_and_oversized_body() -> None:
    with pytest.raises(FactorProviderError, match="URL is invalid"):
        RemoteFactorEvidenceProvider("https://provider.example/compile?token=secret", "token")

    request = FactorProviderRequest(
        as_of_date=date(2026, 7, 10),
        holdings=[{"symbol": "AAA", "name": "A", "security_type": "Stock"}],
    )

    def wrong_type(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="{}", headers={"Content-Type": "text/html"})

    provider = RemoteFactorEvidenceProvider(
        "http://127.0.0.1:9999/compile",
        client=httpx.Client(transport=httpx.MockTransport(wrong_type)),
    )
    with pytest.raises(FactorProviderError) as wrong_type_error:
        provider.fetch_factor_model(request)
    assert wrong_type_error.value.code == "provider_content_type_invalid"

    def oversized(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"x" * 65,
            headers={"Content-Type": "application/json"},
        )

    provider = RemoteFactorEvidenceProvider(
        "http://127.0.0.1:9999/compile",
        client=httpx.Client(transport=httpx.MockTransport(oversized)),
        max_response_bytes=64,
    )
    with pytest.raises(FactorProviderError) as size_error:
        provider.fetch_factor_model(request)
    assert size_error.value.code == "provider_response_too_large"


def test_remote_provider_stops_deterministic_slow_drip_at_monotonic_deadline() -> None:
    class FakeClock:
        value = 0.0

        def __call__(self) -> float:
            return self.value

    clock = FakeClock()
    evidence_bytes = _single_holding_evidence().model_dump_json().encode()
    chunks = [evidence_bytes[index : index + 20] for index in range(0, len(evidence_bytes), 20)]
    emitted = 0

    class SlowDrip(httpx.SyncByteStream):
        def __iter__(self):
            nonlocal emitted
            for chunk in chunks:
                clock.value += 0.4
                emitted += 1
                yield chunk

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=SlowDrip(),
        )

    request = FactorProviderRequest(
        as_of_date=date(2026, 7, 10),
        holdings=[{"symbol": "AAA", "name": "A", "security_type": "Stock"}],
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        provider = RemoteFactorEvidenceProvider(
            "http://127.0.0.1:9999/compile",
            client=client,
            overall_deadline_seconds=1,
            monotonic=clock,
        )
        with pytest.raises(FactorProviderError) as deadline_error:
            provider.fetch_factor_model(request)

    assert deadline_error.value.code == "provider_deadline_exceeded"
    assert deadline_error.value.retryable is True
    assert emitted < len(chunks)


def test_remote_provider_supervisor_bounds_a_blocking_stream() -> None:
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    class BlockingStream(httpx.SyncByteStream):
        def __iter__(self):
            try:
                started.set()
                release.wait(timeout=1)
                yield _single_holding_evidence().model_dump_json().encode()
            finally:
                finished.set()

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=BlockingStream(),
        )

    request = FactorProviderRequest(
        as_of_date=date(2026, 7, 10),
        holdings=[{"symbol": "AAA", "name": "A", "security_type": "Stock"}],
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        provider = RemoteFactorEvidenceProvider(
            "http://127.0.0.1:9999/compile",
            client=client,
            timeout_seconds=1,
            overall_deadline_seconds=0.05,
        )
        started_at = time.monotonic()
        try:
            with pytest.raises(FactorProviderError) as deadline_error:
                provider.fetch_factor_model(request)
        finally:
            release.set()
            assert finished.wait(timeout=1)
        elapsed = time.monotonic() - started_at

    assert started.is_set()
    assert deadline_error.value.code == "provider_deadline_exceeded"
    assert elapsed < 0.5


def test_remote_provider_uses_backend_header_and_sanitized_json_contract() -> None:
    seen: dict[str, object] = {}
    evidence = _compiled_evidence()

    def handler(request: httpx.Request) -> httpx.Response:
        seen["authorization"] = request.headers.get("authorization")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json=evidence.model_dump(mode="json"))

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        provider = RemoteFactorEvidenceProvider(
            "http://127.0.0.1:9999/compile",
            "secret-test-token",
            client=client,
        )
        result = provider.fetch_factor_model(
            FactorProviderRequest(
                as_of_date=date(2026, 7, 10),
                holdings=[{"symbol": "AAA", "name": "A", "security_type": "Stock"}],
            )
        )

    assert seen["authorization"] == "Bearer secret-test-token"
    assert seen["payload"] == {
        "as_of_date": "2026-07-10",
        "holdings": [{"symbol": "AAA", "name": "A", "security_type": "Stock"}],
    }
    assert result == evidence
