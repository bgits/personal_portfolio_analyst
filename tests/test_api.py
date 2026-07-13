from pathlib import Path

from app import main as api_main
from app.repo import PortfolioRepository
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]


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
                    "positions_file": ("positions.csv", positions, "text/csv"),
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
        assert payload["concentration"]["total_value"] == 380_000
        assert payload["performance"]["available"] is True
        assert payload["performance"]["methodology"] == "Modified Dietz estimate"

        export = client.get(f"/api/portfolios/{payload['portfolio']['id']}/holdings.csv")
        assert export.status_code == 200
        assert "SEZL" in export.text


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
