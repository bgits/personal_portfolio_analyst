from pathlib import Path

from scripts.check_docs import execution_plan_errors, execution_plan_reference_errors

ACTIVE_SECTIONS = """
## Outcome
## Non-goals
## Evidence and constraints
## Milestones
## Acceptance criteria
## Progress log
## Decision log
## Validation commands
## Remaining external inputs
"""


def _write_plan(root: Path, directory: str, name: str, metadata: str, task: str) -> None:
    destination = root / "docs/exec-plans" / directory
    destination.mkdir(parents=True, exist_ok=True)
    (destination / name).write_text(f"# Test plan\n\n{metadata}\n{ACTIVE_SECTIONS}\n{task}\n")


def test_execution_plan_lifecycle_accepts_all_three_plan_states(
    tmp_path: Path,
) -> None:
    _write_plan(
        tmp_path,
        "inactive",
        "deferred.md",
        "Status: Inactive — provider approval deferred\n"
        "Started: 2026-07-18\nInactivated: 2026-07-19",
        "- [ ] Obtain provider approval",
    )
    _write_plan(
        tmp_path,
        "active",
        "open.md",
        "Status: Active — provider approval pending\nStarted: 2026-07-19",
        "- [ ] Obtain provider approval",
    )
    _write_plan(
        tmp_path,
        "completed",
        "done.md",
        "Status: Completed\nStarted: 2026-07-18\nCompleted: 2026-07-19",
        "- [x] Finish implementation",
    )

    assert execution_plan_errors(tmp_path) == []


def test_execution_plan_lifecycle_rejects_complete_work_in_active(
    tmp_path: Path,
) -> None:
    _write_plan(
        tmp_path,
        "active",
        "done.md",
        "Status: Completed\nStarted: 2026-07-18\nCompleted: 2026-07-19",
        "- [x] Finish implementation",
    )

    errors = execution_plan_errors(tmp_path)

    assert any("must use 'Status: Active" in error for error in errors)
    assert any("has no unchecked checklist items" in error for error in errors)
    assert any("declares a completion date" in error for error in errors)


def test_execution_plan_lifecycle_rejects_unfinished_work_in_completed(
    tmp_path: Path,
) -> None:
    _write_plan(
        tmp_path,
        "completed",
        "unfinished.md",
        "Status: Completed\nStarted: 2026-07-18\nCompleted: 2026-07-19",
        "- [ ] Finish implementation",
    )

    errors = execution_plan_errors(tmp_path)

    assert any("still has unchecked checklist items" in error for error in errors)


def test_execution_plan_lifecycle_rejects_inactive_plan_without_date(
    tmp_path: Path,
) -> None:
    _write_plan(
        tmp_path,
        "inactive",
        "deferred.md",
        "Status: Inactive — provider approval deferred\nStarted: 2026-07-18",
        "- [ ] Obtain provider approval",
    )

    errors = execution_plan_errors(tmp_path)

    assert any("must include Inactivated: YYYY-MM-DD" in error for error in errors)


def test_execution_plan_references_must_resolve(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "index.md").write_text("See `exec-plans/inactive/missing.md` for the deferred plan.\n")

    assert execution_plan_reference_errors(tmp_path) == [
        "docs/index.md: stale execution-plan reference exec-plans/inactive/missing.md"
    ]
