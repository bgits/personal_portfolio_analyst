import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

import httpx

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "import_codex_fidelity_account", ROOT / "scripts/import_codex_fidelity_account.py"
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Could not load Codex import CLI")
cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cli)


def _private_csv(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)
    return path


def test_cli_blocks_before_network_without_review_confirmation(tmp_path, capsys) -> None:
    positions = _private_csv(tmp_path / "positions.csv", "Symbol,Current Value\nAAA,100\n")
    values = _private_csv(
        tmp_path / "values.csv", "date,account_value\n2026-07-09,100\n2026-07-10,101\n"
    )
    flows = _private_csv(tmp_path / "flows.csv", "date,flow_amount,direction,status\n")

    with patch.object(cli.httpx, "post") as post:
        result = cli.main([str(positions), str(values), str(flows), "--name", "Fixture"])

    assert result == 2
    assert post.called is False
    assert json.loads(capsys.readouterr().out) == {
        "error": "flow_review_not_confirmed",
        "status": "blocked",
    }


def test_cli_rejects_private_input_inside_repository(capsys) -> None:
    with patch.object(cli.httpx, "post") as post:
        result = cli.main(
            [
                str(ROOT / "positions.csv"),
                str(ROOT / "values.csv"),
                str(ROOT / "flows.csv"),
                "--name",
                "Fixture",
            ]
        )

    assert result == 2
    assert post.called is False
    assert json.loads(capsys.readouterr().out) == {
        "error": "positions_input_must_be_outside_repository_or_under_private",
        "status": "error",
    }


def test_cli_success_diagnostics_exclude_customer_values(tmp_path, capsys) -> None:
    positions = _private_csv(tmp_path / "positions.csv", "Symbol,Current Value\nAAA,987654\n")
    values = _private_csv(
        tmp_path / "values.csv",
        "date,account_value\n2026-07-09,987654\n2026-07-10,987655\n",
    )
    flows = _private_csv(tmp_path / "flows.csv", "date,flow_amount,direction,status\n")
    response = httpx.Response(
        200,
        json={
            "portfolio": {"id": "synthetic-id"},
            "daily_returns": {
                "evidence_status": "cash_flow_reviewed",
                "methodology": "Cash-flow-reviewed daily valuation returns",
                "observations": 2,
                "return_observations": 1,
                "external_flow_dates": 0,
                "start_date": "2026-07-09",
                "end_date": "2026-07-10",
            },
        },
    )

    with patch.object(cli.httpx, "post", return_value=response):
        result = cli.main(
            [
                str(positions),
                str(values),
                str(flows),
                "--name",
                "Fixture",
                "--confirm-flow-review-complete",
            ]
        )

    output = capsys.readouterr().out
    assert result == 0
    assert "987654" not in output
    assert json.loads(output)["portfolio_id"] == "synthetic-id"
