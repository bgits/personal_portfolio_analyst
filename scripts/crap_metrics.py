from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CrapEntry:
    language: str
    path: str
    function: str
    line: int
    complexity: int
    coverage: float
    score: float
    risk: str

    def as_json(self) -> dict[str, str | int | float]:
        entry = asdict(self)
        entry["coverage"] = round(self.coverage, 2)
        entry["score"] = round(self.score, 2)
        return entry


def crap_score(complexity: int, coverage_percent: float) -> float:
    coverage = min(100.0, max(0.0, coverage_percent)) / 100.0
    return complexity**2 * (1.0 - coverage) ** 3 + complexity


def risk_for_score(score: float) -> str:
    if score <= 5.0:
        return "low"
    if score < 30.0:
        return "moderate"
    return "high"


class _ComplexityVisitor(ast.NodeVisitor):
    def __init__(self) -> None:
        self.complexity = 1

    def visit_If(self, node: ast.If) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.complexity += max(0, len(node.values) - 1)
        self.generic_visit(node)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        self.complexity += 1 + len(node.ifs)
        self.generic_visit(node)

    def visit_Match(self, node: ast.Match) -> None:
        self.complexity += max(0, len(node.cases) - 1)
        self.generic_visit(node)

    def visit_match_case(self, node: ast.match_case) -> None:
        if node.guard is not None:
            self.complexity += 1
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        return None

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return None

    def visit_Lambda(self, node: ast.Lambda) -> None:
        return None


def python_complexity(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda) -> int:
    visitor = _ComplexityVisitor()
    if isinstance(node, ast.Lambda):
        visitor.visit(node.body)
    else:
        for statement in node.body:
            visitor.visit(statement)
    return visitor.complexity


class _FunctionCollector(ast.NodeVisitor):
    def __init__(self) -> None:
        self.scope: list[str] = []
        self.functions: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda]] = []

    def _visit_named_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualified_name = ".".join([*self.scope, node.name])
        self.functions.append((qualified_name, node))
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_named_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_named_function(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_Lambda(self, node: ast.Lambda) -> None:
        name = f"<lambda@{node.lineno}>"
        qualified_name = ".".join([*self.scope, name])
        self.functions.append((qualified_name, node))
        self.scope.append(name)
        self.generic_visit(node)
        self.scope.pop()


def _nested_function_ranges(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda,
) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    for child in ast.walk(node):
        if child is node or not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        ranges.append((child.lineno, child.end_lineno or child.lineno))
    return ranges


def _line_is_owned(line: int, start: int, end: int, nested: list[tuple[int, int]]) -> bool:
    return start <= line <= end and not any(
        child_start <= line <= child_end for child_start, child_end in nested
    )


def _coverage_for_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda,
    coverage: dict[str, Any],
) -> float:
    if isinstance(node, ast.Lambda):
        start = node.lineno
    else:
        start = min((statement.lineno for statement in node.body), default=node.lineno)
    end = node.end_lineno or node.lineno
    nested = _nested_function_ranges(node)

    executed_lines = {
        int(line)
        for line in coverage.get("executed_lines", [])
        if _line_is_owned(int(line), start, end, nested)
    }
    missing_lines = {
        int(line)
        for line in coverage.get("missing_lines", [])
        if _line_is_owned(int(line), start, end, nested)
    }

    def owned_branches(key: str) -> set[tuple[int, int]]:
        return {
            (int(branch[0]), int(branch[1]))
            for branch in coverage.get(key, [])
            if len(branch) == 2 and _line_is_owned(int(branch[0]), start, end, nested)
        }

    executed_branches = owned_branches("executed_branches")
    missing_branches = owned_branches("missing_branches")
    covered_items = len(executed_lines) + len(executed_branches)
    total_items = covered_items + len(missing_lines) + len(missing_branches)
    return 100.0 * covered_items / total_items if total_items else 0.0


def _normalize_coverage_paths(root: Path, raw_files: dict[str, Any]) -> dict[str, dict[str, Any]]:
    normalized: dict[str, dict[str, Any]] = {}
    for raw_path, coverage in raw_files.items():
        path = Path(raw_path)
        if path.is_absolute():
            try:
                path = path.resolve().relative_to(root)
            except ValueError:
                continue
        normalized[path.as_posix().removeprefix("./")] = coverage
    return normalized


def analyze_python_project(
    root: Path,
    coverage_path: Path,
    source_roots: tuple[Path, ...],
) -> list[CrapEntry]:
    root = root.resolve()
    coverage_payload = json.loads(coverage_path.read_text())
    coverage_files = _normalize_coverage_paths(root, coverage_payload.get("files", {}))
    entries: list[CrapEntry] = []

    source_files = sorted(
        path for source_root in source_roots for path in source_root.rglob("*.py")
    )
    for source_path in source_files:
        relative_path = source_path.resolve().relative_to(root).as_posix()
        tree = ast.parse(source_path.read_text(), filename=relative_path)
        collector = _FunctionCollector()
        collector.visit(tree)
        file_coverage = coverage_files.get(relative_path, {})
        for function_name, node in collector.functions:
            complexity = python_complexity(node)
            coverage_percent = _coverage_for_function(node, file_coverage)
            score = crap_score(complexity, coverage_percent)
            entries.append(
                CrapEntry(
                    language="python",
                    path=relative_path,
                    function=function_name,
                    line=node.lineno,
                    complexity=complexity,
                    coverage=coverage_percent,
                    score=score,
                    risk=risk_for_score(score),
                )
            )
    return entries


def sort_entries(entries: list[CrapEntry]) -> list[CrapEntry]:
    return sorted(
        entries,
        key=lambda entry: (-entry.score, -entry.complexity, entry.path, entry.line, entry.function),
    )


def filter_entries(entries: list[CrapEntry], filters: list[str]) -> list[CrapEntry]:
    needles = [value.casefold() for value in filters if value]
    if not needles:
        return entries
    return [
        entry
        for entry in entries
        if any(
            needle in f"{entry.path} {entry.function} {entry.language}".casefold()
            for needle in needles
        )
    ]
