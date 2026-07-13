import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def main() -> None:
    violations: list[str] = []
    analytics_root = ROOT / "packages/analytics"
    forbidden_analytics = ("fastapi", "app", "sqlite3", "uvicorn")
    for path in analytics_root.rglob("*.py"):
        for module in imported_modules(path):
            if module in forbidden_analytics or module.startswith(
                tuple(f"{name}." for name in forbidden_analytics)
            ):
                violations.append(f"{path.relative_to(ROOT)} imports forbidden {module}")

    for path in (ROOT / "services/api").rglob("*.py"):
        for module in imported_modules(path):
            if module.startswith("apps"):
                violations.append(f"{path.relative_to(ROOT)} imports UI module {module}")

    if violations:
        raise SystemExit("Architecture violations:\n" + "\n".join(violations))
    print("Architecture dependency direction is valid.")


if __name__ == "__main__":
    main()
