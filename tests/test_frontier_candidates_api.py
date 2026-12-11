from datetime import date, timedelta
from math import sin

import numpy as np
from app import main as api_main
from app.historical_demo import HISTORICAL_DEMO_END, HISTORICAL_DEMO_START
from app.market_data.tiingo import MarketDataProviderError
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient
from portfolio_analyst.types import BenchmarkPricePoint, Holding

SNAPSHOT = date(2026, 7, 13)


def _points(phase: float, *, start: date, end: date) -> list[BenchmarkPricePoint]:
    random = np.random.default_rng(int(phase * 100) + 3)
    dates = [SNAPSHOT - timedelta(days=799 - index) for index in range(800)]
    value = 100.0
    points = []
    for index, price_date in enumerate(dates):
        value *= 1 + 0.0004 + 0.002 * sin(index / 9 + phase) + random.normal(0, 0.006)
        if start <= price_date <= end:
            points.append(BenchmarkPricePoint(price_date=price_date, adjusted_close=value))
    return points


class StubProvider:
    provider_name = "tiingo"

    def __init__(self) -> None:
        self.calls: list[tuple[str, date, date]] = []

    def fetch_adjusted_closes(self, symbol: str, start_date: date, end_date: date):
        self.calls.append((symbol, start_date, end_date))
        if symbol == "BAD":
            raise MarketDataProviderError("symbol_not_found", "Synthetic unknown symbol")
        return _points({"NEW": 3.1, "ALT": 0.4}.get(symbol, 2.2), start=start_date, end=end_date)


def _app(tmp_path, provider: StubProvider | None):
    repository = PortfolioRepository(tmp_path / "candidates.sqlite3")
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Candidate fixture",
        "Synthetic fixture",
        SNAPSHOT,
        [
            Holding(symbol="ONE", name="One", quantity=1, market_value=70),
            Holding(symbol="TWO", name="Two", quantity=1, market_value=30),
        ],
        [],
        [],
    )
    for symbol, phase in (("ONE", 0.0), ("TWO", 1.7)):
        repository.upsert_security_prices(
            symbol,
            symbol,
            "tiingo",
            _points(phase, start=SNAPSHOT - timedelta(days=799), end=SNAPSHOT),
        )
    app = api_main.create_app(
        api_main.ApplicationDependencies(
            repository=repository,
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            security_history_provider=provider,
            seed_demo=False,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )
    return app, record, repository


def test_candidates_widen_the_frontier_and_are_removable(tmp_path) -> None:
    provider = StubProvider()
    app, record, repository = _app(tmp_path, provider)
    with TestClient(app) as client:
        base = client.get(f"/api/portfolios/{record.id}/dashboard").json()
        replaced = client.put(
            f"/api/portfolios/{record.id}/frontier-candidates",
            json={"symbols": ["new", "ALT", "BAD"]},
        )
        assert replaced.status_code == 200, replaced.text
        payload = replaced.json()
        frontier = payload["efficient_frontier"]
        assert frontier["available"] is True
        assert frontier["symbols"] == ["ONE", "TWO", "ALT", "NEW"]
        assert frontier["candidate_symbols"] == ["ALT", "NEW"]
        assert [item["symbol"] for item in frontier["candidate_exclusions"]] == ["BAD"]
        assert "symbol_not_found" in frontier["candidate_exclusions"][0]["reason"]
        assert frontier["current_weights"][2:] == [0.0, 0.0]
        assert payload["risk"] == base["risk"]
        assert [call[0] for call in provider.calls] == ["NEW", "ALT", "BAD"]
        assert all(call[2] == SNAPSHOT for call in provider.calls)

        # Dashboard reads use the cache and never call the provider again.
        again = client.get(f"/api/portfolios/{record.id}/dashboard").json()
        assert again["efficient_frontier"]["candidate_symbols"] == ["ALT", "NEW"]
        assert len(provider.calls) == 3

        views = client.post(
            f"/api/portfolios/{record.id}/black-litterman",
            json={"views": [{"symbol": "NEW", "expected_return": 0.2, "confidence": 0.8}]},
        )
        assert views.status_code == 200, views.text
        assert views.json()["frontier"]["candidate_symbols"] == ["ALT", "NEW"]

        held = client.put(
            f"/api/portfolios/{record.id}/frontier-candidates",
            json={"symbols": ["ONE"]},
        )
        assert held.status_code == 422
        assert "already be holdings" in held.json()["detail"]
        assert repository.list_frontier_candidates(record.id) == ["ALT", "BAD", "NEW"]

        cleared = client.put(
            f"/api/portfolios/{record.id}/frontier-candidates",
            json={"symbols": []},
        )
        assert cleared.status_code == 200
        restored = cleared.json()["efficient_frontier"]
        assert restored["candidate_symbols"] == []
        assert restored["symbols"] == ["ONE", "TWO"]
        assert restored["points"] == base["efficient_frontier"]["points"]


def test_candidates_without_a_market_data_source_are_shown_as_unfetched(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    app, record, _ = _app(tmp_path, None)
    with TestClient(app) as client:
        replaced = client.put(
            f"/api/portfolios/{record.id}/frontier-candidates",
            json={"symbols": ["NEW"]},
        )
        assert replaced.status_code == 200
        frontier = replaced.json()["efficient_frontier"]
        assert frontier["candidate_symbols"] == []
        assert frontier["symbols"] == ["ONE", "TWO"]
        assert frontier["candidate_exclusions"][0]["symbol"] == "NEW"
        assert "not been fetched" in frontier["candidate_exclusions"][0]["reason"]

        invalid = client.put(
            f"/api/portfolios/{record.id}/frontier-candidates",
            json={"symbols": ["bad symbol!"]},
        )
        assert invalid.status_code == 422


class DemoWindowProvider(StubProvider):
    def fetch_adjusted_closes(self, symbol: str, start_date: date, end_date: date):
        self.calls.append((symbol, start_date, end_date))
        random = np.random.default_rng(len(symbol) + 11)
        value = 100.0
        points = []
        current = start_date
        while current <= end_date:
            value *= 1 + 0.0003 + random.normal(0, 0.008)
            points.append(BenchmarkPricePoint(price_date=current, adjusted_close=value))
            current += timedelta(days=1)
        return points


def test_demo_portfolio_admits_candidates_over_the_demo_window(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    provider = DemoWindowProvider()
    repository = PortfolioRepository(tmp_path / "demo-candidates.sqlite3")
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
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        base = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert base["efficient_frontier"]["available"] is True

        replaced = client.put(
            f"/api/portfolios/{portfolio_id}/frontier-candidates",
            json={"symbols": ["NEWX"]},
        )
        assert replaced.status_code == 200, replaced.text
        payload = replaced.json()
        frontier = payload["efficient_frontier"]
        assert frontier["candidate_symbols"] == ["NEWX"], frontier["candidate_exclusions"]
        assert frontier["symbols"][-1] == "NEWX"
        assert payload["risk"] == base["risk"]
        assert provider.calls == [("NEWX", HISTORICAL_DEMO_START, HISTORICAL_DEMO_END)]

        posterior = client.post(
            f"/api/portfolios/{portfolio_id}/black-litterman",
            json={"views": [{"symbol": "NEWX", "expected_return": 0.15, "confidence": 0.7}]},
        )
        assert posterior.status_code == 200, posterior.text
        assert posterior.json()["frontier"]["symbols"] == frontier["symbols"]

        cleared = client.put(
            f"/api/portfolios/{portfolio_id}/frontier-candidates",
            json={"symbols": []},
        ).json()
        assert cleared["efficient_frontier"]["points"] == base["efficient_frontier"]["points"]
        assert len(provider.calls) == 1
