import json
from pathlib import Path

from scripts.check_licensing import AGPL_SHA256, licensing_errors

ROOT = Path(__file__).resolve().parents[1]


def test_repository_licensing_boundary_is_consistent() -> None:
    assert licensing_errors(ROOT) == []


def test_licensing_check_reports_metadata_drift_without_legal_text(tmp_path: Path) -> None:
    (tmp_path / ".gitattributes").write_text("LICENSE text eol=lf\n", encoding="utf-8")
    (tmp_path / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())
    (tmp_path / "LICENSE-SCOPE.md").write_text(
        "services/api/app/data/demo_market_returns.csv\n"
        "services/api/app/data/demo_factor_returns.csv\n"
        "grants no trademark rights\n",
        encoding="utf-8",
    )
    (tmp_path / "NOTICE.md").write_text(
        "Data sourced by [Tiingo]\nKenneth R. French Data Library\n",
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "test"\nlicense = "MIT"\n'
        'license-files = ["LICENSE", "LICENSE-SCOPE.md", "NOTICE.md"]\n',
        encoding="utf-8",
    )
    web = tmp_path / "apps/web"
    shell = web / "src/components"
    shell.mkdir(parents=True)
    (web / "package.json").write_text(
        json.dumps({"license": "AGPL-3.0-only"}),
        encoding="utf-8",
    )
    (shell / "Shell.tsx").write_text(
        "https://github.com/bgits/personal_portfolio_analyst AGPL-3.0-only",
        encoding="utf-8",
    )

    assert AGPL_SHA256 == "0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0"
    assert licensing_errors(tmp_path) == ["pyproject.toml must declare AGPL-3.0-only"]
