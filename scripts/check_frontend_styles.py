"""Keep the global cascade partitioned and retired selector families retired."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLE_ROOT = ROOT / "apps/web/src/styles"
CORE_STYLE = ROOT / "apps/web/src/styles.css"
ENTRYPOINT = ROOT / "apps/web/src/main.tsx"

RETIRED_SELECTOR_PREFIXES = (
    ".bl-",
    ".metric-catalog",
    ".ranked-list",
    ".rank-row",
    ".rank-track",
)
EXPECTED_IMPORTS = [
    'import "./styles/tokens.css";',
    'import "./styles/passive-replica.css";',
    'import "./styles.css";',
    'import "./styles/disclosures.css";',
    'import "./styles/frontier-candidates.css";',
    'import "./styles/history-window.css";',
    'import "./styles/what-if-mix.css";',
    'import "./styles/smoothest-mix.css";',
    'import "./styles/busy-states.css";',
    'import "./styles/responsive.css";',
    'import "./styles/accessibility.css";',
    'import "./styles/print.css";',
]


def main() -> None:
    violations: list[str] = []
    style_paths = [CORE_STYLE, *sorted(STYLE_ROOT.glob("*.css"))]
    for path in style_paths:
        content = path.read_text(encoding="utf-8")
        for selector in RETIRED_SELECTOR_PREFIXES:
            if selector in content:
                violations.append(f"{path.relative_to(ROOT)} restores retired {selector} CSS")
        limit = 9_000 if path == CORE_STYLE else 2_000
        lines = len(content.splitlines())
        if lines > limit:
            violations.append(f"{path.relative_to(ROOT)} has {lines} lines; split above {limit}")

    entrypoint = ENTRYPOINT.read_text(encoding="utf-8")
    positions = [entrypoint.find(item) for item in EXPECTED_IMPORTS]
    if any(position < 0 for position in positions) or positions != sorted(positions):
        violations.append("Frontend cascade imports are missing or out of order")
    if violations:
        raise SystemExit("Frontend style violations:\n" + "\n".join(violations))
    print("Frontend styles are partitioned and retired selectors remain absent.")


if __name__ == "__main__":
    main()
