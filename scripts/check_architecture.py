import ast
import re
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

        relative = path.relative_to(analytics_root / "portfolio_analyst")
        if relative.parts[0] == "types.py":
            forbidden_layers = ("portfolio_analyst.ingest", "portfolio_analyst.analysis")
        elif relative.parts[0] == "ingest":
            forbidden_layers = ("portfolio_analyst.analysis",)
        elif relative.parts[0] == "analysis":
            forbidden_layers = ("portfolio_analyst.ingest",)
        else:
            forbidden_layers = ()
        for module in imported_modules(path):
            if module.startswith(forbidden_layers):
                violations.append(
                    f"{path.relative_to(ROOT)} reverses analytics layer direction via {module}"
                )

    for path in (ROOT / "services/api").rglob("*.py"):
        for module in imported_modules(path):
            if module.startswith("apps"):
                violations.append(f"{path.relative_to(ROOT)} imports UI module {module}")

    web_root = ROOT / "apps/web/src"
    import_pattern = re.compile(r"from\s+[\"']([^\"']+)[\"']")
    for path in [*web_root.rglob("*.ts"), *web_root.rglob("*.tsx")]:
        relative = path.relative_to(web_root)
        imports = import_pattern.findall(path.read_text(encoding="utf-8"))
        if relative.parts[0] in {"components", "lib"} and any(
            "/pages/" in f"/{module}/" for module in imports
        ):
            violations.append(f"{relative} imports a page instead of a feature-neutral module")
        if relative.name in {"api.ts", "types.ts"} and any(
            segment in f"/{module}/"
            for module in imports
            for segment in ("/pages/", "/components/")
        ):
            violations.append(f"{relative} imports a React presentation module")

    if violations:
        raise SystemExit("Architecture violations:\n" + "\n".join(violations))
    print("Architecture dependency direction is valid.")


if __name__ == "__main__":
    main()
