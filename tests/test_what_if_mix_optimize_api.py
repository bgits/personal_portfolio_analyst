import numpy as np
import pytest
from app import main as api_main
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient
from portfolio_analyst.analysis.optimization import portfolio_volatility


def _dependencies(tmp_path, monkeypatch) -> api_main.ApplicationDependencies:
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    return api_main.ApplicationDependencies(
        repository=PortfolioRepository(tmp_path / "optimize.sqlite3"),
        return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
        seed_demo=True,
        run_startup_sync=False,
        run_background_jobs=False,
    )


def _app(tmp_path, monkeypatch):
    return api_main.create_app(_dependencies(tmp_path, monkeypatch))


def test_optimize_finds_a_mix_and_persists_nothing(tmp_path, monkeypatch) -> None:
    app = _app(tmp_path, monkeypatch)
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        before = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        response = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix/optimize",
            json={"objective": "minimum_ulcer", "weight_cap": 0.6},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["available"] is True
        weights = {item["symbol"]: item["weight"] for item in body["weights"]}
        assert sum(weights.values()) == pytest.approx(1.0, abs=1e-9)
        assert max(weights.values()) <= 0.6 + 1e-9
        assert set(weights) <= set(body["searched_symbols"])
        assert body["evaluations"] > body["starts"] > 0
        assert body["found"]["ulcer_index"] <= body["stored"]["ulcer_index"] + 1e-9
        assert body["mix"]["exposure"] == 1.0
        assert "not saved" in body["detail"]
        assert body["stability"] is not None
        assert body["stability"]["largest_weight_shift"] is not None

        # The what-if route reproduces the found ulcer index from the returned weights.
        replay = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": body["weights"], "exposure": 1.0, "annual_margin_rate": 0.0},
        )
        assert replay.status_code == 200, replay.text
        replay_ulcer = {m["key"]: m["value"] for m in replay.json()["tear_sheet"]["metrics"]}[
            "ulcer_index"
        ]
        assert replay_ulcer == pytest.approx(body["found"]["ulcer_index"], abs=1e-9)

        ratio = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix/optimize",
            json={"objective": "return_per_ulcer", "weight_cap": 1.0},
        )
        assert ratio.status_code == 200, ratio.text
        assert ratio.json()["found"]["return_per_ulcer"] >= body["found"]["return_per_ulcer"] - 1e-9

        after = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert after["tear_sheet"] == before["tear_sheet"]
        assert after["efficient_frontier"] == before["efficient_frontier"]

        infeasible = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix/optimize",
            json={"objective": "minimum_ulcer", "weight_cap": 0.05},
        )
        assert infeasible.status_code == 422
        assert "raise the cap" in infeasible.json()["detail"]


def test_frontier_point_uses_the_frontier_model(tmp_path, monkeypatch) -> None:
    dependencies = _dependencies(tmp_path, monkeypatch)
    app = api_main.create_app(dependencies)
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        frontier = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()[
            "efficient_frontier"
        ]
        assert frontier["available"] is True
        body = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix/optimize",
            json={"objective": "minimum_ulcer", "weight_cap": 0.6},
        ).json()
        point = body["frontier"]
        assert point is not None
        assert set(point["symbols"]) == set(frontier["symbols"])
        assert point["frontier_annual_return_at_volatility"] is not None
        assert point["frontier_ulcer_index_at_volatility"] is not None

        # The same model reproduces the dashboard's minimum-variance preset exactly.
        token = api_main._application_dependencies.set(dependencies)
        try:
            repository = dependencies.repository
            portfolio = repository.get_portfolio(portfolio_id)
            evidence = api_main.load_historical_demo_for_portfolio(repository, portfolio)
            symbols, _expected, covariance = api_main._frontier_model(
                portfolio, evidence, frontier["candidate_symbols"]
            )
        finally:
            api_main._application_dependencies.reset(token)
        preset = next(p for p in frontier["portfolios"] if p["method"] == "minimum_variance")
        by_symbol = {t["symbol"]: t["target_weight"] for t in preset["target_weights"]}
        target = np.array([by_symbol.get(s, 0.0) for s in symbols])
        assert portfolio_volatility(target, covariance) == pytest.approx(
            preset["modeled_volatility"], abs=1e-9
        )
