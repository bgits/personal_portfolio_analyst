import pytest
from app import main as api_main
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient


def _client(tmp_path, monkeypatch):
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    repository = PortfolioRepository(tmp_path / "what-if.sqlite3")
    return api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            seed_demo=True,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )


def test_what_if_mix_resimulates_the_demo_without_persisting(tmp_path, monkeypatch) -> None:
    app = _client(tmp_path, monkeypatch)
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        symbols = [holding["symbol"] for holding in dashboard["holdings"]]
        equal = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": [{"symbol": s, "weight": 1 / len(symbols)} for s in symbols]},
        )
        assert equal.status_code == 200, equal.text
        payload = equal.json()
        assert payload["available"] is True
        assert payload["tear_sheet"]["available"] is True
        assert payload["tear_sheet"]["comparison_available"] is True
        assert payload["start_date"] == dashboard["tear_sheet"]["start_date"]
        assert payload["end_date"] == dashboard["tear_sheet"]["end_date"]
        assert payload["observations"] == dashboard["daily_returns"]["return_observations"]
        assert "not saved" in payload["detail"]
        cagr = {m["key"]: m["value"] for m in payload["tear_sheet"]["metrics"]}["cagr"]
        current = {m["key"]: m["value"] for m in dashboard["tear_sheet"]["metrics"]}["cagr"]
        assert cagr != current

        # A single-asset mix reproduces that asset's own path, and nothing was stored.
        single = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": [{"symbol": symbols[0], "weight": 1.0}]},
        )
        assert single.status_code == 200, single.text
        after = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert after["tear_sheet"] == dashboard["tear_sheet"]

        unknown = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": [{"symbol": "ZZZZ", "weight": 1.0}]},
        )
        assert unknown.status_code == 422
        assert "candidate assets" in unknown.json()["detail"]

        levered = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={
                "weights": [{"symbol": symbols[0], "weight": 1.0}],
                "exposure": 2.0,
                "annual_margin_rate": 0.06,
            },
        )
        assert levered.status_code == 200, levered.text
        free = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={
                "weights": [{"symbol": symbols[0], "weight": 1.0}],
                "exposure": 2.0,
                "annual_margin_rate": 0.0,
            },
        )
        levered_body, free_body = levered.json(), free.json()
        assert levered_body["borrowed_share"] == pytest.approx(1.0)
        assert levered_body["effective_weights"] == [{"symbol": symbols[0], "weight": 2.0}]
        levered_end = levered_body["tear_sheet"]["daily_points"][-1]["cumulative_return"]
        free_end = free_body["tear_sheet"]["daily_points"][-1]["cumulative_return"]
        assert levered_end < free_end
        assert levered_body["financing_drag"] == pytest.approx(free_end - levered_end, abs=1e-9)
        assert free_body["financing_drag"] == 0
        assert "Margin calls" in levered_body["detail"]
        assert single.json()["exposure"] == 1.0
        assert single.json()["financing_drag"] == 0

        too_high = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": [{"symbol": symbols[0], "weight": 1.0}], "exposure": 3.5},
        )
        assert too_high.status_code == 422

        off = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": [{"symbol": symbols[0], "weight": 0.6}]},
        )
        assert off.status_code == 422
        assert "sum to 100%" in off.text
