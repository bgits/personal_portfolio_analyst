#!/usr/bin/env python3
"""Reject active authenticated-Fidelity automation and assistant workflows."""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED_SKILLS = {
    "fidelity-balance-history",
    "fidelity-cash-flow-history",
    "fidelity-positions-export",
}
SCAN_EXCLUSIONS = {
    "scripts/check_fidelity_access_compliance.py",
    "tests/test_fidelity_access_compliance.py",
}
ACTIVE_WORKFLOW_MARKERS = (
    "$fidelity-balance-history",
    "$fidelity-cash-flow-history",
    "$fidelity-positions-export",
    "/api/portfolios/import/codex",
    "make codex-import",
    "import_codex_fidelity_account",
    "Guided import (AI assistant)",
    "Guided Fidelity import",
)
AUTHENTICATED_ACCESS_PATTERNS = (
    re.compile(r"(?i)\bchrome control\b"),
    re.compile(r"(?i)\bcomputer use\b"),
    re.compile(r"(?i)\bdevtools\b|\bdeveloper tools\b"),
    re.compile(r"(?i)\bhar capture\b|\bsanitized har\b"),
    re.compile(r"(?i)/ftgw/digital/portfolio/api/"),
)
TEXT_SUFFIXES = {".md", ".py", ".ts", ".tsx", ".yaml", ".yml"}


@dataclass(frozen=True)
class Finding:
    path: str
    rule_id: str
    message: str


def tracked_files(root: Path) -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    return sorted(item.decode() for item in completed.stdout.split(b"\0") if item)


def _is_current_surface(relative_path: str) -> bool:
    if relative_path in {"README.md", "AGENTS.md", "ARCHITECTURE.md"}:
        return True
    if relative_path.startswith("apps/web/src/"):
        return True
    if relative_path.startswith("services/api/app/"):
        return True
    return relative_path.startswith("docs/") and not relative_path.startswith("docs/exec-plans/")


def scan_path(root: Path, relative_path: str) -> list[Finding]:
    normalized = relative_path.replace("\\", "/")
    findings: list[Finding] = []
    candidate = root / normalized
    parts = Path(normalized).parts
    if (
        candidate.is_file()
        and len(parts) >= 3
        and parts[:2] == (".agents", "skills")
        and parts[2] in RETIRED_SKILLS
    ):
        findings.append(
            Finding(
                normalized,
                "FID001",
                "retired authenticated-Fidelity skill must not be active under .agents/skills",
            )
        )

    if (
        normalized in SCAN_EXCLUSIONS
        or normalized.startswith("docs/exec-plans/")
        or candidate.suffix.lower() not in TEXT_SUFFIXES
        or not candidate.is_file()
    ):
        return findings

    try:
        content = candidate.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return findings

    if any(marker in content for marker in ACTIVE_WORKFLOW_MARKERS):
        findings.append(
            Finding(
                normalized,
                "FID002",
                "active content references a retired Fidelity assistant workflow",
            )
        )

    if _is_current_surface(normalized) and any(
        pattern.search(content) for pattern in AUTHENTICATED_ACCESS_PATTERNS
    ):
        findings.append(
            Finding(
                normalized,
                "FID003",
                "current surface references authenticated Fidelity browser capture or automation",
            )
        )
    return findings


def scan_repository(root: Path = ROOT, files: list[str] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    for relative_path in files if files is not None else tracked_files(root):
        findings.extend(scan_path(root, relative_path))

    boundary = root / "docs/fidelity-import.md"
    if boundary.is_file():
        content = boundary.read_text(encoding="utf-8")
        if "written authorization" not in content or "Fidelity Access integration" not in content:
            findings.append(
                Finding(
                    "docs/fidelity-import.md",
                    "FID004",
                    "compliance boundary must require written authorization or Fidelity Access",
                )
            )
    return findings


def main() -> int:
    try:
        findings = scan_repository()
    except (OSError, subprocess.CalledProcessError):
        print("Fidelity access compliance check could not inspect tracked files", file=sys.stderr)
        return 2
    if not findings:
        print("Fidelity access compliance check passed.")
        return 0
    print("Fidelity access compliance check failed:", file=sys.stderr)
    for finding in findings:
        print(f"- {finding.path} [{finding.rule_id}]: {finding.message}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
