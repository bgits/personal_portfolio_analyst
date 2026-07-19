import re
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
    "docs/references/harness-engineering.md",
]
OPEN_PLAN_SECTIONS = [
    "## Outcome",
    "## Non-goals",
    "## Evidence and constraints",
    "## Milestones",
    "## Acceptance criteria",
    "## Progress log",
    "## Decision log",
    "## Validation commands",
    "## Remaining external inputs",
]
UNCHECKED_ITEM = re.compile(r"^- \[ \] ", re.MULTILINE)
COMPLETED_DATE = re.compile(r"^Completed: \d{4}-\d{2}-\d{2}$", re.MULTILINE)
INACTIVATED_DATE = re.compile(r"^Inactivated: \d{4}-\d{2}-\d{2}$", re.MULTILINE)
PLAN_REFERENCE = re.compile(
    r"(?P<path>(?:docs/)?exec-plans/(?:active|inactive|completed)/"
    r"[a-z0-9][a-z0-9.-]*\.md)"
)


def _metadata_value(text: str, key: str) -> str | None:
    prefix = f"{key}:"
    for line in text.splitlines():
        if line.startswith(prefix):
            return line.removeprefix(prefix).strip()
    return None


def execution_plan_errors(root: Path) -> list[str]:
    errors: list[str] = []
    active_dir = root / "docs/exec-plans/active"
    inactive_dir = root / "docs/exec-plans/inactive"
    completed_dir = root / "docs/exec-plans/completed"

    for path in sorted(active_dir.glob("*.md")):
        relative = path.relative_to(root)
        text = path.read_text()
        status = _metadata_value(text, "Status")
        if status is None or not status.startswith("Active"):
            errors.append(
                f"{relative}: active plan must use 'Status: Active — <remaining gate>'; "
                "terminal plans belong in docs/exec-plans/completed/"
            )

        missing_sections = [section for section in OPEN_PLAN_SECTIONS if section not in text]
        if missing_sections:
            errors.append(f"{relative}: active plan lacks sections: {', '.join(missing_sections)}")

        if not UNCHECKED_ITEM.search(text):
            errors.append(
                f"{relative}: active plan has no unchecked checklist items; if its "
                "acceptance criteria are met, set Status: Completed, add "
                "Completed: YYYY-MM-DD, move it to docs/exec-plans/completed/, and "
                "update references"
            )
        if COMPLETED_DATE.search(text):
            errors.append(
                f"{relative}: active plan declares a completion date; move it to "
                "docs/exec-plans/completed/ or remove the premature date"
            )

    for path in sorted(inactive_dir.glob("*.md")):
        relative = path.relative_to(root)
        text = path.read_text()
        status = _metadata_value(text, "Status")
        if status is None or not status.startswith("Inactive"):
            errors.append(
                f"{relative}: inactive plan must use 'Status: Inactive — <deferred gate>'"
            )

        missing_sections = [section for section in OPEN_PLAN_SECTIONS if section not in text]
        if missing_sections:
            errors.append(
                f"{relative}: inactive plan lacks sections: {', '.join(missing_sections)}"
            )

        if not UNCHECKED_ITEM.search(text):
            errors.append(
                f"{relative}: inactive plan has no unchecked checklist items; "
                "complete and move it to docs/exec-plans/completed/"
            )
        if not INACTIVATED_DATE.search(text):
            errors.append(f"{relative}: inactive plan must include Inactivated: YYYY-MM-DD")
        if COMPLETED_DATE.search(text):
            errors.append(
                f"{relative}: inactive plan declares a completion date; move it to "
                "docs/exec-plans/completed/ or remove the premature date"
            )

    for path in sorted(completed_dir.glob("*.md")):
        relative = path.relative_to(root)
        text = path.read_text()
        status = _metadata_value(text, "Status")
        if status is None or not status.startswith("Completed"):
            errors.append(f"{relative}: completed plan must use 'Status: Completed'")
        if not COMPLETED_DATE.search(text):
            errors.append(f"{relative}: completed plan must include Completed: YYYY-MM-DD")
        if UNCHECKED_ITEM.search(text):
            errors.append(
                f"{relative}: completed plan still has unchecked checklist items; "
                "finish them or return the plan to active/ or inactive/"
            )

    return errors


def execution_plan_reference_errors(root: Path) -> list[str]:
    errors: list[str] = []
    markdown_files = sorted(root.glob("*.md"))
    markdown_files.extend(sorted((root / "docs").rglob("*.md")))

    for source in markdown_files:
        text = source.read_text()
        for match in PLAN_REFERENCE.finditer(text):
            reference = Path(match.group("path"))
            target = root / reference
            if reference.parts[0] == "exec-plans":
                target = root / "docs" / reference
            if not target.is_file():
                errors.append(
                    f"{source.relative_to(root)}: stale execution-plan reference {reference}"
                )

    return errors


def main() -> None:
    missing = [path for path in REQUIRED if not (ROOT / path).is_file()]
    if missing:
        raise SystemExit(f"Missing repository knowledge files: {', '.join(missing)}")

    agents_lines = (ROOT / "AGENTS.md").read_text().splitlines()
    if len(agents_lines) > 120:
        raise SystemExit("AGENTS.md must remain a compact map (120 lines maximum)")

    errors = execution_plan_errors(ROOT)
    errors.extend(execution_plan_reference_errors(ROOT))
    if errors:
        raise SystemExit("Documentation harness failed:\n- " + "\n- ".join(errors))

    print("Documentation harness is complete and execution-plan lifecycle is valid.")


if __name__ == "__main__":
    main()
