import csv
import io
import json
from decimal import Decimal
from pathlib import Path

import pytest
from app import main as api_main
from app.demo import demo_factor_model
from app.repo import PortfolioRepository
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]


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


def test_seeded_demo_exposes_visibly_synthetic_tear_sheet(tmp_path, monkeypatch) -> None:
    repository = PortfolioRepository(tmp_path / "test.sqlite3")
    monkeypatch.setattr(api_main, "repository", repository)

    with TestClient(api_main.app) as client:
        portfolios = client.get("/api/portfolios").json()
        dashboard = client.get(f"/api/portfolios/{portfolios[0]['id']}/dashboard")

    assert dashboard.status_code == 200
    payload = dashboard.json()
    assert payload["portfolio"]["is_demo"] is True
    assert payload["tear_sheet"]["available"] is True
    assert payload["tear_sheet"]["observations"] > 750
    assert "Synthetic illustrative history" in payload["tear_sheet"]["detail"]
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
