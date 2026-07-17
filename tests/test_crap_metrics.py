import ast
import json
from pathlib import Path

import pytest

from scripts.crap_metrics import (
    CrapEntry,
    analyze_python_project,
    crap_score,
    filter_entries,
    python_complexity,
    risk_for_score,
    sort_entries,
)
from scripts.crap_report import render_report


def test_crap_formula_and_risk_thresholds() -> None:
    assert crap_score(12, 45) == pytest.approx(35.958)
    assert crap_score(12, 100) == 12
    assert risk_for_score(5) == "low"
    assert risk_for_score(5.01) == "moderate"
    assert risk_for_score(30) == "high"


def test_python_complexity_excludes_nested_functions() -> None:
    tree = ast.parse(
        """
def classify(value):
    if value and (value > 1 or value < -1):
        for item in range(value):
            if item % 2:
                return item

    def nested(flag):
        return 1 if flag else 0

    return 0
"""
    )
    classify = tree.body[0]
    nested = classify.body[1]
    assert isinstance(classify, ast.FunctionDef)
    assert isinstance(nested, ast.FunctionDef)
    assert python_complexity(classify) == 6
    assert python_complexity(nested) == 2


def test_python_project_maps_owned_line_and_branch_coverage(tmp_path: Path) -> None:
    source_root = tmp_path / "src"
    source_root.mkdir()
    source_path = source_root / "sample.py"
    source_path.write_text(
        """def outer(value):
    if value and value > 1:
        return value
    def inner(flag):
        return 1 if flag else 0
    return 0

class Box:
    async def choose(self, value):
        return value or 0
"""
    )
    coverage_path = tmp_path / "coverage.json"
    coverage_path.write_text(
        json.dumps(
            {
                "files": {
                    "src/sample.py": {
                        "executed_lines": [1, 2, 4, 6, 8, 9],
                        "missing_lines": [3, 5, 10],
                        "executed_branches": [[2, 3]],
                        "missing_branches": [[2, 6]],
                    }
                }
            }
        )
    )

    entries = analyze_python_project(tmp_path, coverage_path, (source_root,))
    by_name = {entry.function: entry for entry in entries}

    assert set(by_name) == {"outer", "outer.inner", "Box.choose"}
    assert by_name["outer"].complexity == 3
    assert by_name["outer"].coverage == pytest.approx(60)
    assert by_name["outer.inner"].coverage == 0
    assert by_name["Box.choose"].complexity == 2


def test_report_sort_filter_and_limit() -> None:
    entries = [
        CrapEntry("python", "services/api/app/main.py", "main", 10, 8, 0, 72, "high"),
        CrapEntry("typescript", "apps/web/src/App.tsx", "App", 20, 3, 100, 3, "low"),
    ]

    sorted_entries = sort_entries(entries)
    assert sorted_entries[0].function == "main"
    assert filter_entries(sorted_entries, ["app.tsx"]) == [entries[1]]
    assert filter_entries(sorted_entries, ["python"]) == [entries[0]]
    report = render_report(sorted_entries, limit=1)
    assert "services/api/app/main.py:10" in report
    assert "Showing 1 of 2" in report
