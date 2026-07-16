import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_publication_safety",
    ROOT / "scripts/check_publication_safety.py",
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Could not load publication safety checker")
checker = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = checker
SPEC.loader.exec_module(checker)


def _write(root: Path, relative: str, content: str) -> str:
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return relative


def test_removed_private_artifact_is_rejected(tmp_path: Path) -> None:
    relative = _write(
        tmp_path,
        "docs/generated/fidelity-daily-return-feasibility/artifact.json",
        "{}",
    )

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"PUB001"}


def test_removed_private_artifact_is_rejected_when_worktree_file_is_missing(
    tmp_path: Path,
) -> None:
    relative = "notebooks/fidelity_export_feasibility.ipynb"

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"PUB001"}


def test_personal_path_is_reported_without_value(tmp_path: Path) -> None:
    relative = _write(tmp_path, "docs/example.md", "Source: /Users/example/Downloads/input.csv")

    findings = checker.scan_path(tmp_path, relative)

    assert [(item.rule_id, item.message) for item in findings] == [
        ("PUB005", "tracked text must not contain a personal home-directory path")
    ]
    assert "example" not in findings[0].message


def test_executed_notebook_is_rejected(tmp_path: Path) -> None:
    notebook = {
        "cells": [
            {
                "cell_type": "code",
                "execution_count": 1,
                "outputs": [{"output_type": "stream", "text": ["private"]}],
                "source": ["print('private')"],
            }
        ]
    }
    relative = _write(tmp_path, "notebooks/example.ipynb", json.dumps(notebook))

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"PUB004"}


def test_private_brokerage_filename_is_rejected(tmp_path: Path) -> None:
    relative = _write(tmp_path, "balance_history.csv", "date,value\n")

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"PUB002"}


def test_high_confidence_secret_is_rejected(tmp_path: Path) -> None:
    relative = _write(tmp_path, "docs/example.md", "token=ghp_abcdefghijklmnopqrstuvwxyz123456")

    assert {item.rule_id for item in checker.scan_path(tmp_path, relative)} == {"PUB006"}


def test_synthetic_fixture_and_empty_notebook_are_allowed(tmp_path: Path) -> None:
    fixture = _write(tmp_path, "fixtures/fidelity_positions_sample.csv", "Symbol,Current Value\n")
    notebook = _write(
        tmp_path,
        "notebooks/synthetic.ipynb",
        json.dumps(
            {
                "cells": [
                    {
                        "cell_type": "code",
                        "execution_count": None,
                        "outputs": [],
                        "source": ["print('synthetic')"],
                    }
                ]
            }
        ),
    )

    assert checker.scan_path(tmp_path, fixture) == []
    assert checker.scan_path(tmp_path, notebook) == []
