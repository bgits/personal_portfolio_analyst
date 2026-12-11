"""Analysis results are remembered per input fingerprint and rebuilt when inputs change."""

from __future__ import annotations

import pytest
from app import main as api_main
from app.analysis_cache import FingerprintCache, input_fingerprint
from app.repo import PortfolioRepository
from app.return_view_handoffs import ReturnViewHandoffStore
from fastapi.testclient import TestClient


def _app(tmp_path, monkeypatch):
    monkeypatch.delenv("TIINGO_API_KEY", raising=False)
    return api_main.create_app(
        api_main.ApplicationDependencies(
            repository=PortfolioRepository(tmp_path / "cache.sqlite3"),
            return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
            seed_demo=True,
            run_startup_sync=False,
            run_background_jobs=False,
        )
    )


def _count_calls(monkeypatch, name: str) -> list[int]:
    calls = [0]
    original = getattr(api_main, name)

    def counted(*args, **kwargs):
        calls[0] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(api_main, name, counted)
    return calls


def test_fingerprint_is_stable_and_sensitive() -> None:
    assert input_fingerprint({"b": 1, "a": [2, 3]}) == input_fingerprint({"a": [2, 3], "b": 1})
    assert input_fingerprint({"a": 1}) != input_fingerprint({"a": 2})
    assert input_fingerprint(None, True) != input_fingerprint(None, False)


def test_cache_evicts_least_recently_used() -> None:
    cache: FingerprintCache[int] = FingerprintCache("test", capacity=2)
    assert cache.get_or_build("a", lambda: 1) == 1
    assert cache.get_or_build("b", lambda: 2) == 2
    assert cache.get_or_build("a", lambda: 99) == 1
    cache.get_or_build("c", lambda: 3)
    assert cache.peek("b") is None
    assert cache.peek("a") == 1
    assert (cache.hits, cache.misses) == (1, 3)


def test_dashboard_build_is_memoized_until_inputs_change(tmp_path, monkeypatch) -> None:
    app = _app(tmp_path, monkeypatch)
    builds = _count_calls(monkeypatch, "build_dashboard")
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        first = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        second = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        assert builds[0] == 1
        assert first["generated_at"] == second["generated_at"]
        assert first["tear_sheet"] == second["tear_sheet"]

        # A sibling analysis request reuses the same build instead of repeating it.
        response = client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix",
            json={"weights": [], "exposure": 1.0, "annual_margin_rate": 0.0},
        )
        assert response.status_code in {200, 422}
        assert builds[0] == 1

        # Changing an input (the candidate universe) produces a fresh build.
        changed = client.put(
            f"/api/portfolios/{portfolio_id}/frontier-candidates",
            json={"symbols": ["ZZZ"]},
        )
        assert changed.status_code == 200, changed.text
        assert builds[0] >= 2
        after = builds[0]
        client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        assert builds[0] == after


def test_optimize_is_memoized_per_objective_and_cap(tmp_path, monkeypatch) -> None:
    app = _app(tmp_path, monkeypatch)
    searches = _count_calls(monkeypatch, "optimize_ulcer_mix")
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        url = f"/api/portfolios/{portfolio_id}/what-if-mix/optimize"
        ulcer = client.post(url, json={"objective": "minimum_ulcer", "weight_cap": 0.6})
        assert ulcer.status_code == 200, ulcer.text
        per_search = searches[0]
        assert per_search >= 1

        ratio = client.post(url, json={"objective": "return_per_ulcer", "weight_cap": 0.6})
        assert ratio.status_code == 200
        assert searches[0] == per_search * 2

        # Switching back returns the remembered answer without another search.
        again = client.post(url, json={"objective": "minimum_ulcer", "weight_cap": 0.6})
        assert again.json() == ulcer.json()
        assert searches[0] == per_search * 2

        # A different cap is a different search.
        capped = client.post(url, json={"objective": "minimum_ulcer", "weight_cap": 0.5})
        assert capped.status_code == 200
        assert searches[0] == per_search * 3


def test_what_if_run_is_memoized_per_request(tmp_path, monkeypatch) -> None:
    app = _app(tmp_path, monkeypatch)
    simulations = _count_calls(monkeypatch, "_simulate_what_if")
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        dashboard = client.get(f"/api/portfolios/{portfolio_id}/dashboard").json()
        symbols = [holding["symbol"] for holding in dashboard["holdings"]]
        if not symbols:
            pytest.skip("Demo has no holdings to re-weight")
        weights = [{"symbol": symbols[0], "weight": 1.0}]
        body = {"weights": weights, "exposure": 1.2, "annual_margin_rate": 0.05}
        url = f"/api/portfolios/{portfolio_id}/what-if-mix"
        first = client.post(url, json=body)
        assert first.status_code == 200, first.text
        assert simulations[0] == 1
        second = client.post(url, json=body)
        assert second.json() == first.json()
        assert simulations[0] == 1
        other = client.post(url, json={**body, "exposure": 1.0})
        assert other.status_code == 200
        assert simulations[0] == 2


def test_price_cache_stamp_changes_when_prices_are_added_or_refreshed(tmp_path) -> None:
    from datetime import date

    from portfolio_analyst.types import BenchmarkPricePoint

    repository = PortfolioRepository(tmp_path / "stamp.sqlite3")
    repository.ensure_schema()
    first = repository.price_cache_stamp()
    assert first == repository.price_cache_stamp()
    point = BenchmarkPricePoint(price_date=date(2024, 1, 2), adjusted_close=100.0)
    repository.upsert_market_prices("ZZZ", "test", [point])
    second = repository.price_cache_stamp()
    assert second != first
    # A refresh of the same row (same key, new fetch time) is also visible.
    repository.upsert_market_prices("ZZZ", "test", [point])
    assert repository.price_cache_stamp() != second


def test_loaded_demo_inputs_are_reused_across_reads(tmp_path, monkeypatch) -> None:
    app = _app(tmp_path, monkeypatch)
    loads = _count_calls(monkeypatch, "load_historical_demo")
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        after_first_read = loads[0]
        assert after_first_read >= 1
        client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        client.post(
            f"/api/portfolios/{portfolio_id}/what-if-mix/optimize",
            json={"objective": "minimum_ulcer", "weight_cap": 0.6},
        )
        client.get(f"/api/portfolios/{portfolio_id}/risk-matrix")
        assert loads[0] == after_first_read


def test_dashboard_responses_are_gzipped_when_accepted(tmp_path, monkeypatch) -> None:
    app = _app(tmp_path, monkeypatch)
    with TestClient(app) as client:
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        response = client.get(
            f"/api/portfolios/{portfolio_id}/dashboard", headers={"Accept-Encoding": "gzip"}
        )
        assert response.status_code == 200
        assert response.headers.get("content-encoding") == "gzip"
        assert response.json()["portfolio"]["id"] == portfolio_id


def test_startup_warming_builds_demo_dashboards_once(tmp_path, monkeypatch) -> None:
    dependencies = api_main.ApplicationDependencies(
        repository=PortfolioRepository(tmp_path / "warm.sqlite3"),
        return_view_handoff_store=ReturnViewHandoffStore(tmp_path / "handoffs"),
        seed_demo=True,
        run_startup_sync=False,
        run_background_jobs=False,
    )
    app = api_main.create_app(dependencies)
    builds = _count_calls(monkeypatch, "build_dashboard")
    with TestClient(app) as client:
        token = api_main._application_dependencies.set(dependencies)
        try:
            api_main._warm_demo_dashboards()
        finally:
            api_main._application_dependencies.reset(token)
        demo_count = sum(1 for p in dependencies.repository.list_portfolios() if p.is_demo)
        assert demo_count >= 1
        assert builds[0] == demo_count
        portfolio_id = client.get("/api/portfolios").json()[0]["id"]
        client.get(f"/api/portfolios/{portfolio_id}/dashboard")
        assert builds[0] == demo_count
