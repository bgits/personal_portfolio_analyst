from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = [
    "AGENTS.md",
    "ARCHITECTURE.md",
    "docs/index.md",
    "docs/DESIGN.md",
    "docs/PLANS.md",
    "docs/QUALITY_SCORE.md",
    "docs/RELIABILITY.md",
    "docs/SECURITY.md",
    "docs/product-specs/v1-dashboard.md",
    "docs/design-docs/core-beliefs.md",
    "docs/exec-plans/active/v1-mvp.md",
    "docs/references/harness-engineering.md",
]


def main() -> None:
    missing = [path for path in REQUIRED if not (ROOT / path).is_file()]
    if missing:
        raise SystemExit(f"Missing repository knowledge files: {', '.join(missing)}")

    agents_lines = (ROOT / "AGENTS.md").read_text().splitlines()
    if len(agents_lines) > 120:
        raise SystemExit("AGENTS.md must remain a compact map (120 lines maximum)")

    plan = (ROOT / "docs/exec-plans/active/v1-mvp.md").read_text()
    required_sections = ["## Outcome", "## Acceptance criteria", "## Decision log"]
    absent = [section for section in required_sections if section not in plan]
    if absent:
        raise SystemExit(f"Active execution plan lacks sections: {', '.join(absent)}")

    print("Documentation harness is complete and navigable.")


if __name__ == "__main__":
    main()
