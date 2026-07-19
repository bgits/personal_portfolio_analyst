import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_fidelity_access_compliance",
    ROOT / "scripts/check_fidelity_access_compliance.py",
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Could not load Fidelity access compliance checker")
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


def _write(root: Path, relative: str, content: str) -> str:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return relative


def test_active_repository_fidelity_browser_skill_is_rejected(tmp_path: Path) -> None:
    relative = _write(
        tmp_path,
        ".agents/skills/fidelity-positions-export/SKILL.md",
        "# Retired workflow\n",
    )

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"FID001"}


def test_current_surface_browser_capture_instruction_is_rejected(tmp_path: Path) -> None:
    relative = _write(
        tmp_path,
        "docs/fidelity-import.md",
        "Open developer tools to capture the account response.\n",
    )

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"FID003"}


def test_historical_plan_can_record_retired_implementation(tmp_path: Path) -> None:
    relative = _write(
        tmp_path,
        "docs/exec-plans/completed/historical.md",
        "The old plan used $fidelity-positions-export and developer tools.\n",
    )

    assert checker.scan_path(tmp_path, relative) == []


def test_repository_has_no_active_authenticated_fidelity_automation() -> None:
    assert checker.scan_repository(ROOT) == []
