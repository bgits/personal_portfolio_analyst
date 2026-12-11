from datetime import date, timedelta

import numpy as np
from app import main as api_main
from app.historical_demo import HISTORICAL_DEMO_END, HISTORICAL_DEMO_START
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient
from portfolio_analyst.types import BenchmarkPricePoint


class WindowProvider:
    """Weekday closes; one symbol starts late and one carries an extra holiday record."""

    provider_name = "tiingo"

    def __init__(self) -> None:
        self.calls: list[tuple[str, date, date]] = []

    def fetch_adjusted_closes(self, symbol: str, start_date: date, end_date: date):
        self.calls.append((symbol, start_date, end_date))
        random = np.random.default_rng(sum(map(ord, symbol)))
        first = max(start_date, date(2021, 3, 1)) if symbol == "CLS" else start_date
        value = 100.0
        points = []
        current = first
        while current <= end_date:
            if current.weekday() < 5 or (symbol == "MSFT" and current == date(2022, 6, 18)):
                value *= 1 + 0.0003 + random.normal(0, 0.009)
                points.append(BenchmarkPricePoint(price_date=current, adjusted_close=value))
            current += timedelta(days=1)
        return points


def _client(tmp_path, provider):
    repository = PortfolioRepository(tmp_path / "window.sqlite3")
    app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            security_history_provider=provider,
            seed_demo=True,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )
    return app, repository


def test_demo_window_is_fetched_trimmed_persisted_and_resettable(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    provider = WindowProvider()
    app, repository = _client(tmp_path, provider)
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        base = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        window = base["history_window"]
        assert window["adjustable"] is True
        assert window["is_default"] is True
        assert window["start_date"] == HISTORICAL_DEMO_START.isoformat()
        assert window["observations"] == 758

        changed = client.put(
            f"/api/portfolios/{portfolio_id}/history-window",
            json={"start_date": "2021-01-01", "end_date": "2026-07-10"},
        )
        assert changed.status_code == 200, changed.text
        payload = changed.json()
        window = payload["history_window"]
        assert window["is_default"] is False
        assert window["requested_start_date"] == "2021-01-01"
        assert window["start_date"] == "2021-03-01"
        assert window["end_date"] == "2026-07-10"
        assert "trimmed" in window["detail"]
        assert "1 price records" in window["detail"]
        assert payload["portfolio"]["snapshot_date"] == "2026-07-10"
        assert payload["tear_sheet"]["start_date"] == "2021-03-01"
        assert payload["benchmark"]["provider"] == "tiingo_demo_window"
        assert "analysis window was set to 2021-03-01" in next(
            issue["message"]
            for issue in payload["validation_issues"]
            if issue["code"] == "illustrative_data"
        )
        symbols = sorted({call[0] for call in provider.calls})
        assert "SPY" in symbols and "CLS" in symbols
        assert all(call[1] == date(2021, 1, 1) for call in provider.calls)
        stored = repository.get_demo_history_window(portfolio_id)
        assert stored is not None and stored.start_date == date(2021, 3, 1)

        # Reads stay cache-only.
        calls_before = len(provider.calls)
        again = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert again["history_window"]["start_date"] == "2021-03-01"
        assert len(provider.calls) == calls_before

        short = client.put(
            f"/api/portfolios/{portfolio_id}/history-window",
            json={"start_date": "2026-07-01", "end_date": "2026-07-10"},
        )
        assert short.status_code == 422
        assert "fewer than 30 trading days" in short.json()["detail"]
        kept = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert kept["history_window"]["start_date"] == "2021-03-01"

        inverted = client.put(
            f"/api/portfolios/{portfolio_id}/history-window",
            json={"start_date": "2024-01-01", "end_date": "2023-01-01"},
        )
        assert inverted.status_code == 422

        reset = client.delete(f"/api/portfolios/{portfolio_id}/history-window")
        assert reset.status_code == 200, reset.text
        restored = reset.json()
        assert restored["history_window"]["is_default"] is True
        assert restored["portfolio"]["snapshot_date"] == HISTORICAL_DEMO_END.isoformat()
        assert restored["tear_sheet"] == base["tear_sheet"]
        assert restored["risk"] == base["risk"]
        assert repository.get_demo_history_window(portfolio_id) is None


def test_window_is_not_adjustable_without_a_market_data_source(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    app, _ = _client(tmp_path, None)
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert dashboard["history_window"]["adjustable"] is False
        refused = client.put(
            f"/api/portfolios/{portfolio_id}/history-window",
            json={"start_date": "2021-01-01", "end_date": "2026-07-10"},
        )
        assert refused.status_code == 422
        assert "market-data key" in refused.json()["detail"]
