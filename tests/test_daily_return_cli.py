import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build_daily_return_history.py"


def test_cli_writes_private_daily_return_output(tmp_path: Path) -> None:
    values = tmp_path / "synthetic_values.csv"
    flows = tmp_path / "synthetic_flows.csv"
    output = tmp_path / "synthetic_returns.csv"
    values.write_text("date,account_value\n2026-01-02,100\n2026-01-03,110\n")
    flows.write_text("date,flow_amount,direction,status\n")

    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(values),
            str(flows),
            "--output",
            str(output),
            "--confirm-flow-review-complete",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    diagnostics = json.loads(completed.stdout)
    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert completed.returncode == 0
    assert diagnostics["status"] == "ready"
    assert diagnostics["output_written"] is True
    assert output.stat().st_mode & 0o777 == 0o600
    assert len(rows) == 2
    assert rows[1]["daily_return"] == "0.1"


def test_cli_does_not_write_when_flow_review_is_unresolved(tmp_path: Path) -> None:
    values = tmp_path / "synthetic_values.csv"
    flows = tmp_path / "synthetic_flows.csv"
    output = tmp_path / "synthetic_returns.csv"
    values.write_text("date,account_value\n2026-01-02,100\n2026-01-03,120\n")
    flows.write_text("date,flow_amount,direction,status\n2026-01-03,20,unknown,needs_review\n")

    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(values),
            str(flows),
            "--output",
            str(output),
            "--confirm-flow-review-complete",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    diagnostics = json.loads(completed.stdout)
    assert completed.returncode == 2
    assert diagnostics["status"] == "blocked"
    assert diagnostics["issue_counts"] == {"unresolved_cash_flow": 1}
    assert output.exists() is False


def test_cli_rejects_output_inside_repository(tmp_path: Path) -> None:
    values = tmp_path / "synthetic_values.csv"
    flows = tmp_path / "synthetic_flows.csv"
    output = ROOT / "unsafe-private-output.csv"
    values.write_text("date,account_value\n2026-01-02,100\n2026-01-03,110\n")
    flows.write_text("date,flow_amount,direction,status\n")

    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(values),
            str(flows),
            "--output",
            str(output),
            "--confirm-flow-review-complete",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 2
    assert json.loads(completed.stdout) == {
        "error": "daily_return_output_must_be_outside_repository_or_under_private",
        "status": "error",
    }
    assert output.exists() is False
