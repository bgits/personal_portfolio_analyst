from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

if __package__:
    from .crap_metrics import (
        CrapEntry,
        analyze_python_project,
        filter_entries,
        sort_entries,
    )
else:
    from crap_metrics import (
        CrapEntry,
        analyze_python_project,
        filter_entries,
        sort_entries,
    )

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = ROOT / ".crap"
PYTHON_COVERAGE = ARTIFACT_DIR / "python-coverage.json"
WEB_COVERAGE = ROOT / "apps/web/coverage/coverage-final.json"
WEB_ANALYZER = ROOT / "apps/web/scripts/crap-analyzer.mjs"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Find complex, under-tested Python and TypeScript/JavaScript functions."
    )
    parser.add_argument(
        "filters",
        nargs="*",
        help="Optional path, function, or language fragments. Matches use OR semantics.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Maximum rows printed; use 0 for every matching function (default: 30).",
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="Reuse existing coverage reports instead of running both test suites.",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=ARTIFACT_DIR / "crap-report.json",
        help="Machine-readable report destination (default: .crap/crap-report.json).",
    )
    return parser.parse_args()


def run_checked(
    command: list[str], *, cwd: Path = ROOT, environment: dict[str, str] | None = None
) -> None:
    print(f"$ {shlex.join(command)}", flush=True)
    subprocess.run(command, cwd=cwd, check=True, env=environment)


def collect_coverage() -> None:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    python_environment = {**os.environ, "COVERAGE_FILE": str(ARTIFACT_DIR / ".coverage")}
    run_checked(
        [
            sys.executable,
            "-m",
            "pytest",
            "--cov=packages/analytics/portfolio_analyst",
            "--cov=services/api/app",
            "--cov-branch",
            f"--cov-report=json:{PYTHON_COVERAGE}",
        ],
        environment=python_environment,
    )
    run_checked(["pnpm", "--dir", "apps/web", "test:coverage"])


def analyze_web() -> list[CrapEntry]:
    result = subprocess.run(
        ["node", str(WEB_ANALYZER), "--coverage", str(WEB_COVERAGE)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    return [
        CrapEntry(
            language=str(entry["language"]),
            path=str(entry["path"]),
            function=str(entry["function"]),
            line=int(entry["line"]),
            complexity=int(entry["complexity"]),
            coverage=float(entry["coverage"]),
            score=float(entry["score"]),
            risk=str(entry["risk"]),
        )
        for entry in payload
    ]


def validate_reports_exist() -> None:
    missing = [path for path in (PYTHON_COVERAGE, WEB_COVERAGE) if not path.is_file()]
    if missing:
        joined = ", ".join(str(path.relative_to(ROOT)) for path in missing)
        raise SystemExit(f"Coverage report missing: {joined}. Run without --skip-tests first.")


def render_report(entries: list[CrapEntry], *, limit: int) -> str:
    shown = entries if limit <= 0 else entries[:limit]
    lines = [
        "CRAP Hotspots",
        "=============",
        "Risk      CRAP    CC    Cov%  Lang        Function                         Location",
        "-----------------------------------------------------------------------------------------------",
    ]
    for entry in shown:
        function = entry.function if len(entry.function) <= 32 else f"…{entry.function[-31:]}"
        location = f"{entry.path}:{entry.line}"
        lines.append(
            f"{entry.risk.upper():<9} {entry.score:>6.1f} {entry.complexity:>5} "
            f"{entry.coverage:>7.1f}  {entry.language:<10}  {function:<32} {location}"
        )

    high = sum(entry.risk == "high" for entry in entries)
    moderate = sum(entry.risk == "moderate" for entry in entries)
    low = sum(entry.risk == "low" for entry in entries)
    lines.extend(
        [
            "",
            f"Functions: {len(entries)} · High (>=30): {high} · "
            f"Moderate (>5 and <30): {moderate} · Low (<=5): {low}",
        ]
    )
    if len(shown) < len(entries):
        lines.append(
            f"Showing {len(shown)} of {len(entries)} matching functions. "
            "Use --limit 0 for all rows."
        )
    return "\n".join(lines)


def report_payload(entries: list[CrapEntry], filters: list[str]) -> dict[str, Any]:
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "formula": "CC^2 * (1 - coverage)^3 + CC",
        "coverage_basis": {
            "python": "executable lines and branch outcomes owned by each function",
            "javascript/typescript": "statements and branch outcomes owned by each function",
        },
        "risk_thresholds": {"low": "<=5", "moderate": ">5 and <30", "high": ">=30"},
        "filters": filters,
        "entries": [entry.as_json() for entry in entries],
    }


def main() -> None:
    args = parse_args()
    if args.limit < 0:
        raise SystemExit("--limit must be zero or greater")
    if not args.skip_tests:
        collect_coverage()
    validate_reports_exist()

    python_entries = analyze_python_project(
        ROOT,
        PYTHON_COVERAGE,
        (
            ROOT / "packages/analytics/portfolio_analyst",
            ROOT / "services/api/app",
        ),
    )
    entries = sort_entries(filter_entries([*python_entries, *analyze_web()], args.filters))
    print(render_report(entries, limit=args.limit))

    output_path = args.json_output if args.json_output.is_absolute() else ROOT / args.json_output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report_payload(entries, args.filters), indent=2) + "\n")
    try:
        displayed_output = output_path.relative_to(ROOT)
    except ValueError:
        displayed_output = output_path
    print(f"JSON report: {displayed_output}")


if __name__ == "__main__":
    main()
