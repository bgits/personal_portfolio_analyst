import csv
import io
import json
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from math import sin
from pathlib import Path
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from app import main as api_main
from app.demo import (
    DEMO_BENCHMARK_PROVIDER,
    DEMO_SECURITY_PRICE_PROVIDER,
    DEMO_SNAPSHOT_DATE,
    demo_benchmark,
    demo_daily_returns,
    demo_factor_model,
    demo_holdings,
    demo_security_prices,
)
from app.factor_data.fingerprint import holdings_fingerprint
from app.factor_data.orchestration import (
    AUTOMATED_FACTOR_FORMULA_VERSION,
    AUTOMATED_FACTOR_MODEL_ID,
)
from app.market_data.security_history import SecurityHistoryConfig
from app.market_data.security_history_jobs import (
    initial_security_history_progress,
    security_history_input_fingerprint,
)
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient
from portfolio_analyst.types import BenchmarkPricePoint, FactorCompilationProgress, Holding

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "host",
    [
        "attacker.example",
        "attacker.example@localhost",
        "localhost/path",
        "localhost:99999",
        "[::1].attacker.example",
    ],
)
def test_api_rejects_untrusted_host_before_routing(host: str, tmp_path: Path) -> None:
    isolated_app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=PortfolioRepository(tmp_path / "host-boundary.sqlite3"),
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            seed_demo=False,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )
    with TestClient(isolated_app) as client:
        response = client.get(
            "/api/health",
            headers={"host": host},
        )

    assert response.status_code == 400
    assert response.json() == {"detail": "untrusted_host"}


def test_create_app_keeps_repository_and_handoff_dependencies_isolated(tmp_path: Path) -> None:
    first_repository = PortfolioRepository(tmp_path / "first.sqlite3")
    second_repository = PortfolioRepository(tmp_path / "second.sqlite3")
    first_repository.ensure_schema()
    first_repository.create_portfolio(
        "First app only",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="Alpha", quantity=1, market_value=100)],
        [],
        [],
    )

    def isolated_app(repository: PortfolioRepository, name: str):
        return api_main.create_app(
            api_main.ApplicationDependencies(
                repository=repository,
                return_view_handoff_store=ReturnViewHandoffStore(tmp_path / name),
                seed_demo=False,
                run_startup_sync=False,
                run_background_jobs=False,
            )
        )

    with (
        TestClient(isolated_app(first_repository, "first-handoffs")) as first,
        TestClient(isolated_app(second_repository, "second-handoffs")) as second,
    ):
        first_portfolios = first.get("/api/portfolios")
        second_portfolios = second.get("/api/portfolios")

    assert [item["name"] for item in first_portfolios.json()] == ["First app only"]
    assert second_portfolios.json() == []


def test_api_rejects_untrusted_browser_origin_before_mutation(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    sync = Mock()
    monkeypatch.setattr(api_main, "sync_security_history_cache", sync)

    with TestClient(api_main.app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        sync.reset_mock()
        response = client.post(
            f"/api/portfolios/{portfolio_id}/security-history/refresh",
            headers={"origin": "https://attacker.example"},
        )

    assert response.status_code == 403
    assert response.json() == {"detail": "untrusted_origin"}
    sync.assert_not_called()


def test_api_allows_trusted_browser_origin_and_originless_cli(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "security_history_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        browser_response = client.post(
            f"/api/portfolios/{portfolio_id}/security-history/refresh",
            headers={"origin": "http://localhost:5173"},
        )
        cli_response = client.post(
            f"/api/portfolios/{portfolio_id}/security-history/refresh",
        )

    assert browser_response.status_code == 200
    assert cli_response.status_code == 200


def test_provider_readiness_reports_capability_impact_without_secrets(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "readiness.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "factor_evidence_provider", None)
    monkeypatch.setattr(api_main, "passive_replica_price_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    monkeypatch.delenv("PORTFOLIO_FACTOR_PROVIDER_URL", raising=False)
    monkeypatch.delenv("PORTFOLIO_FACTOR_PROVIDER_TOKEN", raising=False)

    with TestClient(api_main.app) as client:
        response = client.get("/api/provider-readiness")

    assert response.status_code == 200
    assert response.json() == {
        "market_data_configured": False,
        "factor_source_configured": False,
        "detail": (
            "Account import remains available, but provider-backed analysis needs backend "
            "configuration."
        ),
        "unavailable_capabilities": [
            "Broad benchmark",
            "Passive comparison",
            "Historical risk",
            "Style exposures",
        ],
    }
    assert "TIINGO_API_KEY" not in response.text


def test_web_file_path_cannot_escape_distribution_directory(
    tmp_path,
    monkeypatch,
) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    index = dist / "index.html"
    index.write_text("synthetic app", encoding="utf-8")
    secret = tmp_path / "private.txt"
    secret.write_text("private", encoding="utf-8")
    symlink = dist / "linked-private.txt"
    symlink.symlink_to(secret)
    monkeypatch.setattr(api_main, "WEB_DIST", dist)

    assert api_main._web_file_path("../private.txt") == index
    assert api_main._web_file_path("%2e%2e/private.txt") == index
    assert api_main._web_file_path(str(secret)) == index
    assert api_main._web_file_path("linked-private.txt") == index


def test_spreadsheet_formula_prefixes_are_neutralized() -> None:
    assert api_main._spreadsheet_safe_cell("=SUM(1,1)") == "'=SUM(1,1)"
    assert api_main._spreadsheet_safe_cell(" +CMD") == "' +CMD"
    assert api_main._spreadsheet_safe_cell("Ordinary name") == "Ordinary name"


def test_holdings_csv_neutralizes_formula_shaped_text(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Synthetic formula test",
        "Synthetic fixture",
        date(2026, 7, 10),
        [
            Holding(
                symbol="=FORMULA",
                name="+Synthetic name",
                quantity=1,
                market_value=100,
                security_type="@Synthetic type",
            ),
            Holding(
                symbol="SAFE",
                name="Ordinary name",
                quantity=1,
                market_value=100,
                security_type="Stock",
            ),
        ],
        [],
        [],
    )
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        response = client.get(f"/api/portfolios/{record.id}/holdings.csv")

    assert response.status_code == 200
    rows = list(csv.DictReader(io.StringIO(response.text)))
    formula_row = next(row for row in rows if row["symbol"] == "'=FORMULA")
    safe_row = next(row for row in rows if row["symbol"] == "SAFE")
    assert formula_row["name"] == "'+Synthetic name"
    assert formula_row["security_type"] == "'@Synthetic type"
    assert safe_row["name"] == "Ordinary name"


def test_full_risk_matrix_endpoint_expands_the_compact_dashboard_projection(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Synthetic matrix test",
        "Synthetic fixture",
        date(2026, 7, 10),
        [
            Holding(
                symbol=f"ASSET-{index:02d}",
                name=f"Asset {index}",
                quantity=1,
                market_value=float(index),
                security_type="Stock" if index % 2 else "ETF",
            )
            for index in range(1, 23)
        ],
        [],
        [],
    )
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        compact_response = client.get(f"/api/portfolios/{record.id}/dashboard")
        full_response = client.get(f"/api/portfolios/{record.id}/risk-matrix")

    assert compact_response.status_code == 200
    assert full_response.status_code == 200
    compact = compact_response.json()["risk"]["matrix"]
    full = full_response.json()
    assert len(compact["symbols"]) == 20
    assert compact["total_modeled_assets"] == 22
    assert len(full["symbols"]) == 22
    assert full["symbols"][:20] == compact["symbols"]
    assert [row[:20] for row in full["correlation"][:20]] == compact["correlation"]
    assert [row[:20] for row in full["covariance"][:20]] == compact["covariance"]


def test_full_risk_matrix_endpoint_preserves_the_risk_availability_gate(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Synthetic unavailable matrix test",
        "Synthetic fixture",
        date(2026, 7, 10),
        [
            Holding(
                symbol="ONLY",
                name="Only modeled asset",
                quantity=1,
                market_value=100,
                security_type="Stock",
            )
        ],
        [],
        [],
    )
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        response = client.get(f"/api/portfolios/{record.id}/risk-matrix")

    assert response.status_code == 409
    assert response.json() == {"detail": "Risk matrix is unavailable for this portfolio"}


def test_black_litterman_endpoint_uses_cached_history_and_ephemeral_views(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    snapshot_date = date(2026, 7, 13)
    record = repository.create_portfolio(
        "Synthetic Black-Litterman test",
        "Synthetic fixture",
        snapshot_date,
        [
            Holding(symbol="ONE", name="One", quantity=1, market_value=70),
            Holding(symbol="TWO", name="Two", quantity=1, market_value=30),
        ],
        [],
        [],
    )
    for symbol, phase in (("ONE", 0.0), ("TWO", 1.7)):
        value = 100.0
        points = []
        for index in range(800):
            value *= 1 + 0.0004 + 0.002 * sin(index / 9 + phase)
            points.append(
                BenchmarkPricePoint(
                    price_date=snapshot_date - timedelta(days=799 - index),
                    adjusted_close=value,
                )
            )
        repository.upsert_security_prices(symbol, symbol, "tiingo", points)
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(
        api_main,
        "return_view_handoff_store",
        ReturnViewHandoffStore(tmp_path / "return-view-handoffs"),
    )

    with TestClient(api_main.app) as client:
        response = client.post(
            f"/api/portfolios/{record.id}/black-litterman",
            json={
                "views": [
                    {"symbol": "ONE", "expected_return": 0.18, "confidence": 0.8},
                    {"symbol": "TWO", "expected_return": 0.08, "confidence": 0.55},
                ]
            },
        )
        dashboard = client.get(f"/api/portfolios/{record.id}/dashboard")
        unknown = client.post(
            f"/api/portfolios/{record.id}/black-litterman",
            json={"views": [{"symbol": "UNKNOWN", "expected_return": 0.12, "confidence": 0.6}]},
        )
        imported = client.post(
            f"/api/portfolios/{record.id}/black-litterman/views/import",
            files={
                "file": (
                    "return-views.csv",
                    ("symbol,expected_return_pct,confidence_pct\nONE,17.5,75\nTWO,,\n"),
                    "text/csv",
                )
            },
        )
        handoff = client.post(
            f"/api/portfolios/{record.id}/black-litterman/handoffs",
            json={
                "browser_origin": "http://127.0.0.1:5173",
                "views": [{"symbol": "ONE", "expected_return": 0.175, "confidence": 0.75}],
            },
        )
        handoff_payload = handoff.json()
        prompt = parse_qs(urlsplit(handoff_payload["codex_url"]).query)["prompt"][0]
        token_match = re.search(
            r"X-Return-View-Handoff-Token: ([A-Za-z0-9_-]+)",
            prompt,
        )
        assert token_match is not None
        completed = client.post(
            (
                f"/api/portfolios/{record.id}/black-litterman/handoffs/"
                f"{handoff_payload['handoff_id']}/complete"
            ),
            headers={"X-Return-View-Handoff-Token": token_match.group(1)},
            files={
                "file": (
                    "return-views.csv",
                    ("symbol,expected_return_pct,confidence_pct\nONE,19,85\nTWO,,\n"),
                    "text/csv",
                )
            },
        )
        handoff_status = client.get(
            f"/api/portfolios/{record.id}/black-litterman/handoffs/{handoff_payload['handoff_id']}"
        )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["available"] is True
    assert payload["gate"] == "ready"
    assert payload["view_count"] == 2
    assert payload["observations"] == 799
    assert payload["frontier"]["available"] is True
    assert payload["frontier"]["model"] == "black_litterman_v1"
    assert len(payload["frontier"]["points"]) == 15
    assert len(payload["frontier"]["feasible_portfolios"]) == 100
    assert sum(row["target_weight"] for row in payload["allocations"]) == pytest.approx(1)
    assert all(row["prior_return"] == pytest.approx(0.04) for row in payload["allocations"])
    assert dashboard.status_code == 200
    assert "black_litterman" not in dashboard.json()
    assert unknown.status_code == 422
    assert "UNKNOWN" in unknown.json()["detail"]
    assert imported.status_code == 200
    assert imported.json()["views"] == [
        {"symbol": "ONE", "expected_return": 0.175, "confidence": 0.75}
    ]
    assert handoff.status_code == 200
    assert handoff_payload["status"] == "pending"
    assert "codex://threads/new?" in handoff_payload["codex_url"]
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"
    assert completed.json()["view_count"] == 1
    assert handoff_status.status_code == 200
    assert handoff_status.json()["views"] == [
        {"symbol": "ONE", "expected_return": 0.19, "confidence": 0.85}
    ]


def factor_profile_csv() -> bytes:
    evidence = demo_factor_model()
    factor_keys = list(evidence.profiles[0].exposures.model_dump())
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "symbol",
            "name",
            "profile_kind",
            "sector",
            "theme",
            "country",
            *factor_keys,
        ],
    )
    writer.writeheader()
    for profile in evidence.profiles:
        writer.writerow(
            {
                "symbol": profile.symbol,
                "name": profile.name,
                "profile_kind": profile.profile_kind,
                "sector": profile.sector,
                "theme": profile.theme,
                "country": profile.country,
                **profile.exposures.model_dump(),
            }
        )
    return output.getvalue().encode()


def test_demo_security_prices_are_deterministic_aligned_and_snapshot_bounded() -> None:
    holdings = demo_holdings()
    first = demo_security_prices(holdings)
    second = demo_security_prices(holdings)

    assert first == second
    assert {series.symbol for series in first} == {
        holding.symbol for holding in holdings if holding.security_type != "Cash"
    }
    assert {series.provider for series in first} == {DEMO_SECURITY_PRICE_PROVIDER}
    assert {len(series.points) for series in first} == {790}
    assert {tuple(point.price_date for point in series.points) for series in first} == {
        tuple(point.price_date for point in first[0].points)
    }
    assert all(point.adjusted_close > 0 for series in first for point in series.points)
    assert all(series.points[-1].price_date == DEMO_SNAPSHOT_DATE for series in first)
    holding_by_symbol = {holding.symbol: holding for holding in holdings}
    assert all(
        series.points[-1].adjusted_close == pytest.approx(holding_by_symbol[series.symbol].price)
        for series in first
    )


def test_demo_benchmark_is_deterministic_aligned_and_visibly_synthetic() -> None:
    portfolio = demo_daily_returns()
    first = demo_benchmark(portfolio)
    second = demo_benchmark(portfolio)

    assert first == second
    assert first.available is True
    assert first.provider == DEMO_BENCHMARK_PROVIDER
    assert first.symbol == "PASSIVE"
    assert first.observations == portfolio.observations
    assert first.return_observations == portfolio.return_observations
    assert first.start_date == portfolio.start_date
    assert first.end_date == portfolio.end_date
    assert "Synthetic illustrative passive benchmark" in first.detail
    assert "no observed market prices or customer data" in first.detail


def test_seeded_demo_exposes_complete_synthetic_analysis(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    unexpected_provider = Mock()
    unexpected_provider.fetch_adjusted_closes.side_effect = AssertionError(
        "The demo must not request provider history"
    )
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "security_history_provider", unexpected_provider)

    with TestClient(api_main.app) as client:
        portfolios = client.get("/api/portfolios").json()
        portfolio_id = portfolios[0]["id"]
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        full_matrix_response = client.get(f"/api/portfolios/{portfolio_id}/risk-matrix")
        benchmark_stress = client.post(
            f"/api/portfolios/{portfolio_id}/benchmark-stress",
            json={"shock": -0.40},
        )
        invalid_benchmark_stress = client.post(
            f"/api/portfolios/{portfolio_id}/benchmark-stress",
            json={"shock": -0.75},
        )
        posterior = client.post(
            f"/api/portfolios/{portfolio_id}/black-litterman",
            json={"views": [{"symbol": "SEZL", "expected_return": 0.18, "confidence": 0.7}]},
        )
        refresh = client.post(f"/api/portfolios/{portfolio_id}/security-history/refresh")

    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert payload["portfolio"]["is_demo"] is True
    assert payload["tear_sheet"]["available"] is True
    assert payload["tear_sheet"]["observations"] > 750
    assert "Synthetic illustrative history" in payload["tear_sheet"]["detail"]
    assert payload["benchmark"]["available"] is True
    assert payload["benchmark"]["provider"] == DEMO_BENCHMARK_PROVIDER
    assert payload["benchmark"]["symbol"] == "PASSIVE"
    assert "Synthetic illustrative passive benchmark" in payload["benchmark"]["detail"]
    metrics = {metric["key"]: metric for metric in payload["tear_sheet"]["metrics"]}
    gates = {gate["key"]: gate for gate in payload["tear_sheet"]["gates"]}
    assert metrics["risk_free_rate_assumption"]["value"] == 0.04
    assert metrics["sharpe"]["status"] == "available"
    assert metrics["probabilistic_sharpe"]["status"] == "available"
    assert metrics["rolling_sharpe"]["status"] == "available"
    assert gates["risk_free"]["available"] is True
    assert payload["factor_analysis"]["available"] is True
    assert payload["factor_analysis"]["model_id"] == "style_factor_proxy_v1"
    assert payload["factor_analysis"]["risk_attribution_available"] is False
    evidence = payload["risk"]["evidence"]
    assert payload["risk"]["model"] == "historical_shrinkage_v1"
    assert payload["risk"]["coverage"] == pytest.approx(0.95)
    assert evidence["status"] == "historical_adjusted_returns"
    assert evidence["confidence"] == "medium"
    assert evidence["security_return_observations"] == 789
    assert evidence["estimator"] == "Ledoit-Wolf shrinkage"
    assert evidence["provider"] == DEMO_SECURITY_PRICE_PROVIDER
    assert evidence["start_date"] is not None
    assert evidence["shrinkage"] is not None
    assert any("Deterministic synthetic" in item for item in evidence["observed_inputs"])
    assert any("not observed market returns" in item for item in evidence["limitations"])
    frontier = payload["efficient_frontier"]
    assert frontier["available"] is True
    assert frontier["gate"] == "ready"
    assert frontier["observations"] == 789
    assert len(frontier["points"]) == 41
    assert len(frontier["feasible_portfolios"]) == 160
    assert [item["method"] for item in frontier["portfolios"]] == [
        "current",
        "minimum_variance",
        "maximum_sharpe",
        "risk_parity",
    ]
    assert "deterministic synthetic" in frontier["return_methodology"]
    assert len(evidence["exclusions"]) == 1
    assert evidence["history_exceptions"] == []
    assert any(
        item["symbol"] == "SPAXX" and "Cash" in item["reason"] for item in evidence["exclusions"]
    )
    matrix = payload["risk"]["matrix"]
    assert matrix["total_modeled_assets"] >= len(matrix["symbols"])
    assert matrix["default_display_asset_count"] == len(matrix["symbols"])
    assert matrix["default_displayed_modeled_value_share"] == 1.0
    assert len(matrix["correlation"]) == len(matrix["symbols"])
    assert len(matrix["covariance"]) == len(matrix["symbols"])
    assert all(len(row) == len(matrix["symbols"]) for row in matrix["correlation"])
    assert all(len(row) == len(matrix["symbols"]) for row in matrix["covariance"])
    assert all(row[index] == 1.0 for index, row in enumerate(matrix["correlation"]))
    assert full_matrix_response.status_code == 200
    full_matrix = full_matrix_response.json()
    assert len(full_matrix["symbols"]) == full_matrix["total_modeled_assets"]
    assert full_matrix["default_display_asset_count"] == len(matrix["symbols"])
    assert full_matrix["symbols"][: len(matrix["symbols"])] == matrix["symbols"]
    assert len(full_matrix["correlation"]) == full_matrix["total_modeled_assets"]
    assert len(full_matrix["covariance"]) == full_matrix["total_modeled_assets"]
    assert {scenario["key"] for scenario in payload["risk"]["stress_scenarios"]} == {
        "largest_position_down_30",
        "top_three_down_20",
        "modeled_non_cash_down_15",
    }
    default_stress = payload["risk"]["benchmark_stress"]
    assert default_stress["available"] is True
    assert default_stress["shock"] == pytest.approx(-0.30)
    assert default_stress["benchmark_symbol"] == "SPY"
    assert default_stress["beta_coverage"] == pytest.approx(1.0)
    assert default_stress["modeled_weight"] == pytest.approx(0.95)
    assert default_stress["unchanged_weight"] == pytest.approx(0.05)
    assert default_stress["minimum_observations"] == 252
    assert len(default_stress["drivers"]) == 8
    assert benchmark_stress.status_code == 200
    requested_stress = benchmark_stress.json()
    assert requested_stress["available"] is True
    assert requested_stress["shock"] == pytest.approx(-0.40)
    assert requested_stress["portfolio_impact"] < default_stress["portfolio_impact"]
    assert requested_stress["ending_value"] < default_stress["ending_value"]
    assert invalid_benchmark_stress.status_code == 422
    assert payload["risk"]["largest_contributor_symbol"]
    contributor = next(
        holding
        for holding in payload["holdings"]
        if holding["symbol"] == payload["risk"]["largest_contributor_symbol"]
    )
    assert contributor["modeled_capital_share"] is not None
    assert contributor["risk_share_delta"] == payload["risk"]["largest_contributor_delta"]
    assert contributor["weighted_average_correlation"] is not None
    assert posterior.status_code == 200, posterior.text
    assert posterior.json()["available"] is True
    assert posterior.json()["frontier"]["available"] is True
    assert posterior.json()["frontier"]["model"] == "black_litterman_v1"
    assert refresh.status_code == 200
    assert refresh.json()["status"] == "cached"
    assert refresh.json()["provider"] == DEMO_SECURITY_PRICE_PROVIDER
    unexpected_provider.fetch_adjusted_closes.assert_not_called()
    assert (
        repository.get_security_price_series(
            [holding.symbol for holding in demo_holdings()],
            "tiingo",
            date(2021, 7, 10),
            DEMO_SNAPSHOT_DATE,
        )
        == []
    )

    with TestClient(api_main.app) as client:
        methodology = client.get("/api/methodology")

    assert methodology.status_code == 200
    assert "annual decimal-return covariance" in methodology.json()["risk_matrix"]
    assert "not forecasts" in methodology.json()["risk_stress_scenarios"]
    assert "126 to 252" in methodology.json()["benchmark_stress"]
    assert "not a forecast" in methodology.json()["benchmark_stress"]
    assert "annualized arithmetic mean" in methodology.json()["efficient_frontier"]
    assert "not expected-return forecasts" in methodology.json()["efficient_frontier"]
    assert "User-authored absolute annual return views" in methodology.json()["black_litterman"]
    assert "ephemeral" in methodology.json()["black_litterman"]


def test_security_history_refresh_endpoint_returns_typed_provider_state(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Synthetic provider-state test",
        "Synthetic fixture",
        date(2026, 7, 10),
        [
            Holding(symbol="ONE", name="One", quantity=1, market_value=60),
            Holding(symbol="TWO", name="Two", quantity=1, market_value=40),
        ],
        [],
        [],
    )
    monkeypatch.setattr(api_main, "repository", repository)
    monkeypatch.setattr(api_main, "security_history_provider", None)
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)

    with TestClient(api_main.app) as client:
        response = client.post(f"/api/portfolios/{record.id}/security-history/refresh")

    assert response.status_code == 200
    assert response.json() == {
        "status": "disabled",
        "provider": "tiingo",
        "requested_assets": 2,
        "refreshed_assets": 0,
        "cached_assets": 0,
        "failed_assets": 0,
        "deferred_assets": 0,
        "detail": "The market-data source is not configured.",
        "issue_code": "provider_not_configured",
    }


def test_dashboard_projects_rate_limited_security_history_as_paused_with_eta(
    tmp_path,
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    repository.ensure_schema()
    holdings = [
        Holding(symbol="ONE", name="One", quantity=1, market_value=60),
        Holding(symbol="TWO", name="Two", quantity=1, market_value=40),
    ]
    record = repository.create_portfolio(
        "Synthetic preparation test",
        "Synthetic fixture",
        date(2026, 7, 10),
        holdings,
        [],
        [],
    )
    config = SecurityHistoryConfig()
    job, _ = repository.create_or_get_security_history_job(
        record.id,
        provider="tiingo",
        input_fingerprint=security_history_input_fingerprint(record, holdings, config),
        requested_start=date(2021, 7, 10),
        requested_end=record.snapshot_date,
        progress=initial_security_history_progress(holdings),
    )
    worker_token = repository.claim_security_history_job(job.id)
    assert worker_token is not None
    retry_at = datetime.now(UTC) + timedelta(hours=1)
    repository.pause_security_history_job(
        job.id,
        job.progress,
        issue_code="provider_rate_limited",
        issue_detail="Market-data capacity is temporarily unavailable.",
        retry_at=retry_at,
        worker_token=worker_token,
    )
    provider = Mock(provider_name="tiingo")
    isolated_app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            security_history_provider=provider,
            passive_replica_price_provider=provider,
            seed_demo=False,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )

    with TestClient(isolated_app) as client:
        response = client.get(f"/api/portfolios/{record.id}/dashboard")

    assert response.status_code == 200
    payload = response.json()
    task = next(
        item
        for item in payload["analysis_preparation"]["tasks"]
        if item["key"] == "security_history"
    )
    assert task["status"] == "paused"
    assert task["detail"] == "Market-data capacity is temporarily unavailable."
    assert task["next_retry_at"] is not None
    assert task["estimated_ready_at"] is not None


def test_factor_profile_round_trip_and_rebalance_are_explicitly_gated(
    tmp_path, monkeypatch
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        positions_content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes()
        imported = client.post(
            "/api/portfolios/import",
            data={"name": "Factor fixture"},
            files={"positions_file": ("positions.csv", positions_content, "text/csv")},
        )
        portfolio_id = imported.json()["portfolio"]["id"]
        assert imported.json()["factor_analysis"]["available"] is False

        attached = client.post(
            f"/api/portfolios/{portfolio_id}/factor-model",
            data={
                "model_id": "style_factor_proxy_v1",
                "source_label": "Synthetic normalized profiles",
                "as_of_date": "2026-07-10",
                "benchmark": "Synthetic broad equity benchmark",
                "centering": "Approximately benchmark-centered units",
            },
            files={"profile_file": ("factor-profile.csv", factor_profile_csv(), "text/csv")},
        )
        assert attached.status_code == 200, attached.text
        factor_analysis = attached.json()["factor_analysis"]
        assert factor_analysis["available"] is True
        assert factor_analysis["coverage"] == 1
        assert factor_analysis["risk_attribution_available"] is False
        assert factor_analysis["scenario_configurable"] is True

        reloaded = client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        assert reloaded.json()["factor_analysis"] == factor_analysis

        incomplete_csv = b"\n".join(
            line for line in factor_profile_csv().splitlines() if not line.startswith(b"SEZL,")
        )
        rejected = client.post(
            f"/api/portfolios/{portfolio_id}/factor-model",
            data={
                "model_id": "style_factor_proxy_v1",
                "source_label": "Synthetic incomplete profiles",
                "as_of_date": "2026-07-10",
                "benchmark": "Synthetic broad equity benchmark",
                "centering": "Approximately benchmark-centered units",
            },
            files={"profile_file": ("factor-profile.csv", incomplete_csv, "text/csv")},
        )
        assert rejected.status_code == 422
        assert "SEZL" in rejected.json()["detail"]
        after_rejection = client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        assert after_rejection.json()["factor_analysis"] == factor_analysis

        scoped_policy = factor_analysis["default_policy"]
        scoped_policy["completion_destination_symbols"] = [
            candidate["symbol"] for candidate in factor_analysis["completion_candidates"]
        ]
        scenario = client.post(
            f"/api/portfolios/{portfolio_id}/factor-rebalance",
            json=scoped_policy,
        )
        assert scenario.status_code == 200, scenario.text
        payload = scenario.json()
        assert payload["solver_success"] is True, payload["solver_message"]
        assert sum(item["target_weight"] for item in payload["target_weights"]) == pytest.approx(1)
        assert payload["constraint_checks"]
        assert all(item["passed"] for item in payload["constraint_checks"])
        assert payload["gain_estimate_coverage"] == pytest.approx(1)
        assert payload["remaining_violations"] == []

        invalid_policy = factor_analysis["default_policy"]
        invalid_policy["factor_bands"][0]["upper_bound"] = "1e309"
        invalid = client.post(
            f"/api/portfolios/{portfolio_id}/factor-rebalance",
            json=invalid_policy,
        )
        assert invalid.status_code == 422


def test_api_import_journey(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        health = client.get("/api/health")
        portfolios = client.get("/api/portfolios")
        with (
            (ROOT / "fixtures/fidelity_positions_sample.csv").open("rb") as positions,
            (ROOT / "fixtures/monthly_history_sample.csv").open("rb") as history,
        ):
            imported = client.post(
                "/api/portfolios/import",
                data={"name": "Imported fixture"},
                files={
                    "positions_file": (
                        "private-customer-account-1234.csv",
                        positions,
                        "text/csv",
                    ),
                    "history_file": ("history.csv", history, "text/csv"),
                },
            )

        assert health.status_code == 200
        assert health.json()["storage"] == "sqlite"
        assert portfolios.status_code == 200
        assert portfolios.json()[0]["is_demo"] is True
        assert imported.status_code == 200, imported.text
        payload = imported.json()
        assert payload["portfolio"]["name"] == "Imported fixture"
        assert payload["portfolio"]["source_label"] == "Fidelity CSV"
        assert "private-customer-account-1234.csv" not in imported.text
        assert payload["concentration"]["total_value"] == 380_000
        assert payload["performance"]["available"] is True
        assert payload["performance"]["methodology"] == "Modified Dietz estimate"

        export = client.get(f"/api/portfolios/{payload['portfolio']['id']}/holdings.csv")
        assert export.status_code == 200
        assert "SEZL" in export.text


def test_reviewed_portfolio_creation_rolls_back_if_decision_storage_fails(
    tmp_path,
    monkeypatch,
) -> None:
    repository = PortfolioRepository(tmp_path / "atomic-create.sqlite3")
    repository.ensure_schema()

    def fail_decision_storage(*_args, **_kwargs) -> None:
        raise RuntimeError("synthetic decision write failure")

    monkeypatch.setattr(repository, "_upsert_cash_flow_resolutions", fail_decision_storage)
    with pytest.raises(RuntimeError, match="synthetic decision write failure"):
        repository.create_portfolio(
            "Atomic import",
            "Fidelity reviewed evidence",
            date(2026, 7, 10),
            [Holding(symbol="AAA", name="Alpha", quantity=1, market_value=100)],
            [],
            [],
            cash_flow_resolutions={"synthetic-fingerprint": "withdrawal"},
        )

    assert repository.list_portfolios() == []


def test_dashboard_inputs_use_one_repository_connection(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "dashboard-snapshot.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Snapshot",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="Alpha", quantity=1, market_value=100)],
        [],
        [],
    )
    original_connect = repository._connect
    connection_count = 0

    def counted_connect():
        nonlocal connection_count
        connection_count += 1
        return original_connect()

    monkeypatch.setattr(repository, "_connect", counted_connect)

    inputs = repository.get_dashboard_inputs(record.id)

    assert inputs is not None
    assert inputs.portfolio.revision_number == 1
    assert connection_count == 1


def test_api_rejects_non_csv_positions(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        response = client.post(
            "/api/portfolios/import",
            data={"name": "Bad import"},
            files={"positions_file": ("positions.txt", b"nope", "text/plain")},
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Positions must be a CSV file"


def test_api_rejects_non_csv_history(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        response = client.post(
            "/api/portfolios/import",
            data={"name": "Bad history"},
            files={
                "positions_file": ("positions.csv", b"Symbol,Current Value\nVTI,$100"),
                "history_file": ("statement.pdf", b"not a csv", "application/pdf"),
            },
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "History must be a CSV file"


def test_codex_import_persists_validated_daily_returns(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    daily_values = b"date,account_value\n2026-07-08,100\n2026-07-09,102\n2026-07-10,101\n"
    reviewed_flows = b"date,flow_amount,direction,status\n"

    with TestClient(api_main.app) as client:
        positions_content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes()
        imported = client.post(
            "/api/portfolios/import/codex",
            data={"name": "Codex fixture", "flow_review_complete": "true"},
            files={
                "positions_file": ("positions.csv", positions_content, "text/csv"),
                "account_values_file": ("account-values.csv", daily_values, "text/csv"),
                "cash_flows_file": ("cash-flows.csv", reviewed_flows, "text/csv"),
            },
        )

        assert imported.status_code == 200, imported.text
        payload = imported.json()
        assert payload["portfolio"]["source_label"] == (
            "Fidelity via Codex · reviewed daily evidence"
        )
        assert payload["daily_returns"]["available"] is True
        assert payload["daily_returns"]["evidence_status"] == "cash_flow_reviewed"
        assert payload["daily_returns"]["return_observations"] == 2
        assert payload["daily_returns"]["start_date"] == "2026-07-08"
        assert payload["tear_sheet"]["available"] is True
        assert payload["tear_sheet"]["observations"] == 3
        metrics = {metric["key"]: metric for metric in payload["tear_sheet"]["metrics"]}
        assert metrics["risk_free_rate_assumption"]["value"] == 0.04
        assert metrics["sharpe"]["status"] == "insufficient_history"
        assert metrics["sortino"]["status"] == "missing_target"

        reloaded = client.get(f"/api/portfolios/{payload['portfolio']['id']}/dashboard")
        assert reloaded.status_code == 200
        assert reloaded.json()["daily_returns"] == payload["daily_returns"]
        assert reloaded.json()["tear_sheet"] == payload["tear_sheet"]


def test_codex_import_is_atomic_when_flow_review_is_unconfirmed(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        positions_content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes()
        response = client.post(
            "/api/portfolios/import/codex",
            data={"name": "Blocked fixture", "flow_review_complete": "false"},
            files={
                "positions_file": ("positions.csv", positions_content, "text/csv"),
                "account_values_file": (
                    "account-values.csv",
                    b"date,account_value\n2026-07-09,100\n2026-07-10,101\n",
                    "text/csv",
                ),
                "cash_flows_file": (
                    "cash-flows.csv",
                    b"date,flow_amount,direction,status\n",
                    "text/csv",
                ),
            },
        )
        portfolios = client.get("/api/portfolios")

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "daily_return_import_blocked"
    assert response.json()["detail"]["issue_counts"] == {"flow_review_not_confirmed": 1}
    assert len(portfolios.json()) == 1
    assert portfolios.json()[0]["is_demo"] is True


def test_manual_evidence_import_persists_validated_daily_returns(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        positions_content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes()
        imported = client.post(
            "/api/portfolios/import/fidelity-evidence",
            data={
                "name": "Manual fixture",
                "flow_review_complete": "true",
                "balance_history_payload": """{
                    "balHistoryDetail": {
                        "balances": [
                            {"date": "07/09/2026", "value": 100},
                            {"date": "07/10/2026", "value": 101}
                        ]
                    }
                }""",
            },
            files={
                "positions_files": ("positions.csv", positions_content, "text/csv"),
                "cash_flows_files": (
                    "cash-flows.csv",
                    b"date,flow_amount,direction,status\n",
                    "text/csv",
                ),
            },
        )

        assert imported.status_code == 200, imported.text
        payload = imported.json()
        assert payload["portfolio"]["source_label"] == (
            "Fidelity manual paste · reviewed daily evidence"
        )
        assert payload["daily_returns"]["available"] is True
        assert payload["daily_returns"]["return_observations"] == 1
        assert payload["factor_compilation"]["status"] == "blocked"
        assert payload["factor_compilation"]["issues"][0]["code"] == ("provider_not_configured")
        assert payload["passive_replica_compilation"]["status"] == "blocked"
        assert payload["passive_replica_compilation"]["issue"]["code"] == ("insufficient_history")
        assert payload["analysis_preparation"]["status"] == "action_required"
        preparation_tasks = {task["key"]: task for task in payload["analysis_preparation"]["tasks"]}
        assert preparation_tasks["style_factors"]["status"] == "action_required"
        assert preparation_tasks["passive_replica"]["status"] == "not_eligible"
        assert payload["analysis_preparation"]["market_data_configured"] is False

        reloaded = client.get(f"/api/portfolios/{payload['portfolio']['id']}/dashboard")
        assert reloaded.status_code == 200
        assert reloaded.json()["daily_returns"] == payload["daily_returns"]
        stored_points = repository.get_daily_returns(payload["portfolio"]["id"])
        assert stored_points is not None
        assert [point.account_value for point in stored_points.points] == [
            Decimal("100"),
            Decimal("101"),
        ]


def test_manual_evidence_import_merges_multiple_csv_files(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    positions_one = b"""Symbol,Description,Quantity,Current Value,Cost Basis Total,Price As Of
AAA,Synthetic A,1,$60,$50,07/10/2026
"""
    positions_two = b"""Symbol,Description,Quantity,Current Value,Cost Basis Total,Price As Of
BBB,Synthetic B,1,$40,$30,07/10/2026
"""
    cash_flow_header = b"date,flow_amount,direction,status\n"

    with TestClient(api_main.app) as client:
        imported = client.post(
            "/api/portfolios/import/fidelity-evidence",
            data={
                "name": "Multi-file fixture",
                "flow_review_complete": "true",
                "balance_history_payload": """{
                    "balHistoryDetail": {
                        "balances": [
                            {"date": "07/09/2026", "value": 100},
                            {"date": "07/10/2026", "value": 101}
                        ]
                    }
                }""",
            },
            files=[
                ("positions_files", ("positions-1.csv", positions_one, "text/csv")),
                ("positions_files", ("positions-2.csv", positions_two, "text/csv")),
                ("cash_flows_files", ("cash-flows-1.csv", cash_flow_header, "text/csv")),
                ("cash_flows_files", ("cash-flows-2.csv", cash_flow_header, "text/csv")),
            ],
        )

    assert imported.status_code == 200, imported.text
    payload = imported.json()
    assert payload["concentration"]["total_value"] == 100
    assert {holding["symbol"] for holding in payload["holdings"]} == {"AAA", "BBB"}
    assert payload["daily_returns"]["available"] is True


def test_manual_activity_preview_and_resolution_feed_daily_return_etl(
    tmp_path, monkeypatch
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    raw_activity = b"""Account activity export
Run Date,Action,Symbol,Description,Type,Amount ($),Settlement Date
07/10/2026,TRANSFERRED TO ANOTHER ACCOUNT,,Synthetic transfer,Cash,-10.00,07/10/2026
"""
    balance_history = """{
        "balHistoryDetail": {
            "balances": [
                {"date": "07/09/2026", "value": 100},
                {"date": "07/10/2026", "value": 95}
            ]
        }
    }"""

    with TestClient(api_main.app) as client:
        preview = client.post(
            "/api/portfolios/import/fidelity-evidence/preview-cash-flows",
            files={
                "cash_flows_files": ("activity.csv", raw_activity, "text/csv"),
            },
        )

        assert preview.status_code == 200, preview.text
        assert preview.json() == {
            "input_kind": "fidelity_activity",
            "total_candidates": 1,
            "accepted_external_flows": 0,
            "resolved_non_external": 0,
            "review_candidates": [
                {
                    "id": "cash-flow-1",
                    "date": "2026-07-10",
                    "amount": "-10.00",
                    "direction": "unknown",
                    "rule": "transfer_requires_boundary_review",
                }
            ],
        }
        assert "Synthetic transfer" not in preview.text

        positions_content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes()
        imported = client.post(
            "/api/portfolios/import/fidelity-evidence",
            data={
                "name": "Raw activity fixture",
                "flow_review_complete": "true",
                "balance_history_payload": balance_history,
                "cash_flow_resolutions": json.dumps({"cash-flow-1": "withdrawal"}),
            },
            files={
                "positions_files": ("positions.csv", positions_content, "text/csv"),
                "cash_flows_files": ("activity.csv", raw_activity, "text/csv"),
            },
        )

    assert imported.status_code == 200, imported.text
    payload = imported.json()
    assert payload["daily_returns"]["available"] is True
    assert payload["daily_returns"]["external_flow_dates"] == 1
    assert payload["daily_returns"]["evidence_status"] == "modified_dietz_estimate"


def test_manual_raw_activity_import_blocks_without_candidate_resolution(
    tmp_path, monkeypatch
) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    raw_activity = b"""Run Date,Action,Symbol,Description,Type,Amount ($),Settlement Date
07/10/2026,TRANSFERRED TO ANOTHER ACCOUNT,,Synthetic transfer,Cash,-10.00,07/10/2026
"""

    with TestClient(api_main.app) as client:
        positions_content = (ROOT / "fixtures/fidelity_positions_sample.csv").read_bytes()
        response = client.post(
            "/api/portfolios/import/fidelity-evidence",
            data={
                "name": "Blocked raw activity fixture",
                "flow_review_complete": "true",
                "balance_history_payload": """{
                    "balHistoryDetail": {
                        "balances": [
                            {"date": "07/09/2026", "value": 100},
                            {"date": "07/10/2026", "value": 95}
                        ]
                    }
                }""",
            },
            files={
                "positions_files": ("positions.csv", positions_content, "text/csv"),
                "cash_flows_files": ("activity.csv", raw_activity, "text/csv"),
            },
        )
        portfolios = client.get("/api/portfolios")

    assert response.status_code == 422
    assert response.json()["detail"]["issue_counts"] == {"unresolved_cash_flow": 1}
    assert len(portfolios.json()) == 1


def test_portfolio_update_preflight_reuses_exact_decisions_and_archives_revision(
    tmp_path, monkeypatch
) -> None:
    repository = PortfolioRepository(tmp_path / "updates.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)
    positions_v1 = b"""Symbol,Description,Quantity,Current Value,Cost Basis Total,Price As Of
AAA,Synthetic A,1,$100,$80,07/10/2026
"""
    positions_v2 = b"""Symbol,Description,Quantity,Current Value,Cost Basis Total,Price As Of
AAA,Synthetic A,2,$120,$90,07/11/2026
BBB,Synthetic B,1,$30,$25,07/11/2026
"""
    raw_activity = b"""Run Date,Action,Symbol,Description,Type,Amount ($),Settlement Date
07/10/2026,TRANSFERRED TO ANOTHER ACCOUNT,,Synthetic transfer,Cash,-10.00,07/10/2026
"""
    first_values = """{
        "balHistoryDetail": {"balances": [
            {"date": "07/09/2026", "value": 100},
            {"date": "07/10/2026", "value": 95}
        ]}
    }"""
    next_values = """{
        "balHistoryDetail": {"balances": [
            {"date": "07/09/2026", "value": 100},
            {"date": "07/10/2026", "value": 95},
            {"date": "07/11/2026", "value": 97}
        ]}
    }"""

    def evidence_files(positions: bytes):
        return {
            "positions_files": ("positions.csv", positions, "text/csv"),
            "cash_flows_files": ("activity.csv", raw_activity, "text/csv"),
        }

    with TestClient(api_main.app) as client:
        imported = client.post(
            "/api/portfolios/import/fidelity-evidence",
            data={
                "name": "Long-term account",
                "flow_review_complete": "true",
                "balance_history_payload": first_values,
                "cash_flow_resolutions": json.dumps({"cash-flow-1": "withdrawal"}),
            },
            files=evidence_files(positions_v1),
        )
        assert imported.status_code == 200, imported.text
        original = imported.json()
        portfolio_id = original["portfolio"]["id"]
        assert original["portfolio"]["revision_number"] == 1
        portfolio = repository.get_portfolio(portfolio_id)
        assert portfolio is not None
        active_factor, created = repository.create_or_get_factor_compilation(
            portfolio_id,
            provider="synthetic_pending_provider",
            model_id=AUTOMATED_FACTOR_MODEL_ID,
            formula_version=AUTOMATED_FACTOR_FORMULA_VERSION,
            snapshot_fingerprint=holdings_fingerprint(
                portfolio,
                repository.get_holdings(portfolio_id),
            ),
            progress=FactorCompilationProgress(total_holdings=1),
            analysis_ready=False,
            rebalance_ready=False,
        )
        assert created is True
        assert active_factor.status == "queued"
        current_holdings = repository.get_holdings(portfolio_id)
        security_config = SecurityHistoryConfig()
        active_security, security_created = repository.create_or_get_security_history_job(
            portfolio_id,
            provider="tiingo",
            input_fingerprint=security_history_input_fingerprint(
                portfolio,
                current_holdings,
                security_config,
            ),
            requested_start=date(2021, 7, 10),
            requested_end=portfolio.snapshot_date,
            progress=initial_security_history_progress(current_holdings),
        )
        assert security_created is True
        assert active_security.status == "queued"

        cash_flow_preview = client.post(
            f"/api/portfolios/{portfolio_id}/updates/fidelity-evidence/preview-cash-flows",
            files={"cash_flows_files": ("activity.csv", raw_activity, "text/csv")},
        )
        assert cash_flow_preview.status_code == 200, cash_flow_preview.text
        assert cash_flow_preview.json()["review_candidates"][0]["reused_resolution"] == (
            "withdrawal"
        )

        preview = client.post(
            f"/api/portfolios/{portfolio_id}/updates/fidelity-evidence/preview",
            data={
                "name": "Long-term account",
                "flow_review_complete": "true",
                "balance_history_payload": next_values,
            },
            files=evidence_files(positions_v2),
        )
        assert preview.status_code == 200, preview.text
        changes = preview.json()
        assert changes["current_revision_number"] == 1
        assert changes["next_revision_number"] == 2
        assert changes["added_valuation_dates"] == 1
        assert changes["holdings_added"] == ["BBB"]
        assert changes["holdings_changed"] == ["AAA"]
        assert changes["reused_cash_flow_decisions"] == 1

        applied = client.post(
            f"/api/portfolios/{portfolio_id}/updates/fidelity-evidence",
            data={
                "name": "Long-term account",
                "flow_review_complete": "true",
                "balance_history_payload": next_values,
                "expected_revision_number": changes["current_revision_number"],
                "preview_fingerprint": changes["preview_fingerprint"],
            },
            files=evidence_files(positions_v2),
        )
        assert applied.status_code == 200, applied.text
        updated = applied.json()["dashboard"]
        assert updated["portfolio"]["id"] == portfolio_id
        assert updated["portfolio"]["revision_number"] == 2
        assert {item["symbol"] for item in updated["holdings"]} == {"AAA", "BBB"}
        assert repository.get_factor_compilation(active_factor.id) is None
        assert repository.get_security_history_job(active_security.id) is None
        assert updated["factor_compilation"]["snapshot_fingerprint"] != (
            active_factor.snapshot_fingerprint
        )
        replacement_security = repository.get_latest_security_history_job(portfolio_id)
        assert replacement_security is not None
        assert replacement_security.input_fingerprint != active_security.input_fingerprint

        revisions = client.get(f"/api/portfolios/{portfolio_id}/revisions")
        assert revisions.status_code == 200
        assert [item["revision_number"] for item in revisions.json()] == [2, 1]
        archived = client.get(f"/api/portfolios/{portfolio_id}/revisions/1")
        assert archived.status_code == 200
        assert archived.json()["daily_returns"] == original["daily_returns"]
        assert {item["symbol"] for item in archived.json()["holdings"]} == {"AAA"}

        stale_apply = client.post(
            f"/api/portfolios/{portfolio_id}/updates/fidelity-evidence",
            data={
                "name": "Long-term account",
                "flow_review_complete": "true",
                "balance_history_payload": next_values,
                "expected_revision_number": 1,
                "preview_fingerprint": changes["preview_fingerprint"],
            },
            files=evidence_files(positions_v2),
        )
        assert stale_apply.status_code == 409
        assert (
            client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()["portfolio"][
                "revision_number"
            ]
            == 2
        )
        assert len(client.get("/api/portfolios").json()) == 2
