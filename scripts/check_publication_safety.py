#!/usr/bin/env python3
"""Fail when tracked content crosses the repository publication boundary."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REMOVED_PRIVATE_ARTIFACTS = {
    "notebooks/fidelity_export_feasibility.ipynb",
    "docs/generated/fidelity-daily-return-feasibility/artifact.json",
    "docs/generated/fidelity-daily-return-feasibility/report.html",
}
CONTENT_SCAN_EXCLUSIONS = {
    "scripts/check_publication_safety.py",
    "tests/test_publication_safety.py",
}
TEXT_SUFFIXES = {
    ".css",
    ".csv",
    ".html",
    ".js",
    ".json",
    ".jsonc",
    ".md",
    ".mjs",
    ".py",
    ".svg",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".yaml",
    ".yml",
}
PRIVATE_FILENAME = re.compile(
    r"(?i)(?:fidelity.*positions|balance[_-]?history|cash[_-]?flow.*candidate|"
    r"daily[_-]?return.*history|activity.*orders).*\.(?:csv|json|har|html|sqlite3?)$"
)
PERSONAL_PATHS = (
    re.compile(r"/Users/[^/\s]+/"),
    re.compile(r"(?i)[A-Z]:\\Users\\[^\\\s]+\\"),
)
SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)
ACCOUNT_NUMBER = re.compile(r"(?i)\baccount(?:[_\s-]*(?:number|id))?\s*[:=]\s*[\"']?\d{6,17}\b")
SOURCE_FINGERPRINT = re.compile(
    r"(?is)\b(?:sha256|source[_\s-]*hash|input_sha256)\b.{0,80}\b[a-f0-9]{64}\b"
)
LIVE_DATA_PHRASES = (
    "live `joint`",
    "local `joint`",
    "locally imported joint portfolio",
    "imported joint portfolio",
    "real fidelity activity export",
)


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


def _scan_notebook(path: str, content: str) -> list[Finding]:
    try:
        notebook = json.loads(content)
    except json.JSONDecodeError:
        return [Finding(path, "PUB004", "tracked notebook is not valid JSON")]

    for cell in notebook.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        if cell.get("execution_count") is not None or cell.get("outputs"):
            return [
                Finding(
                    path,
                    "PUB004",
                    "tracked notebooks must have empty outputs and execution counts",
                )
            ]
    return []


def scan_path(root: Path, relative_path: str) -> list[Finding]:
    findings: list[Finding] = []
    normalized = relative_path.replace("\\", "/")
    candidate = root / normalized
    if normalized in REMOVED_PRIVATE_ARTIFACTS:
        findings.append(
            Finding(
                normalized,
                "PUB001",
                "private feasibility artifacts must not be tracked",
            )
        )
    if not candidate.exists():
        return findings
    if PRIVATE_FILENAME.search(normalized) and not normalized.startswith("fixtures/"):
        findings.append(
            Finding(
                normalized,
                "PUB002",
                "private brokerage-style artifacts belong under .private or outside Git",
            )
        )
    if Path(normalized).suffix.lower() in {".har", ".sqlite", ".sqlite3"}:
        findings.append(
            Finding(
                normalized,
                "PUB003",
                "captured sessions and databases must not be tracked",
            )
        )

    suffix = candidate.suffix.lower()
    if normalized in CONTENT_SCAN_EXCLUSIONS or suffix not in TEXT_SUFFIXES | {".ipynb"}:
        return findings
    try:
        content = candidate.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return findings

    if suffix == ".ipynb":
        findings.extend(_scan_notebook(normalized, content))
    for pattern in PERSONAL_PATHS:
        if pattern.search(content):
            findings.append(
                Finding(
                    normalized,
                    "PUB005",
                    "tracked text must not contain a personal home-directory path",
                )
            )
            break
    if any(pattern.search(content) for pattern in SECRET_PATTERNS):
        findings.append(
            Finding(
                normalized,
                "PUB006",
                "tracked text matches a high-confidence secret format",
            )
        )
    if ACCOUNT_NUMBER.search(content):
        findings.append(
            Finding(
                normalized,
                "PUB007",
                "tracked text contains an account-number-like value",
            )
        )
    if SOURCE_FINGERPRINT.search(content):
        findings.append(
            Finding(
                normalized,
                "PUB008",
                "tracked text contains a source-file fingerprint",
            )
        )
    lowered = content.lower()
    if any(phrase in lowered for phrase in LIVE_DATA_PHRASES):
        findings.append(
            Finding(
                normalized,
                "PUB009",
                "tracked documentation contains a known live-account validation phrase",
            )
        )
    return findings


def scan_repository(root: Path = ROOT, files: list[str] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    for relative_path in files if files is not None else tracked_files(root):
        findings.extend(scan_path(root, relative_path))
    return findings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        findings = scan_repository(args.root.resolve())
    except (OSError, subprocess.CalledProcessError):
        print("publication safety check could not inspect tracked files", file=sys.stderr)
        return 2

    if not findings:
        print("Publication safety check passed.")
        return 0

    print("Publication safety check failed:", file=sys.stderr)
    for finding in findings:
        print(
            f"- {finding.path} [{finding.rule_id}]: {finding.message}",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
