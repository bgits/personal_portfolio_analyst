#!/usr/bin/env python3
"""Validate the repository's declared open-source licensing boundary."""

from __future__ import annotations

import hashlib
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENSE_EXPRESSION = "AGPL-3.0-only"
AGPL_SHA256 = "0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0"
REQUIRED_FILES = (
    ".gitattributes",
    "LICENSE",
    "LICENSE-SCOPE.md",
    "NOTICE.md",
    "pyproject.toml",
    "apps/web/package.json",
)
DATA_EXCLUSIONS = (
    "services/api/app/data/demo_market_returns.csv",
    "services/api/app/data/demo_factor_returns.csv",
)
SOURCE_URL = "https://github.com/bgits/personal_portfolio_analyst"


def licensing_errors(root: Path) -> list[str]:
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        if not (root / relative).is_file():
            errors.append(f"missing required licensing file: {relative}")
    if errors:
        return errors

    license_digest = hashlib.sha256((root / "LICENSE").read_bytes()).hexdigest()
    if license_digest != AGPL_SHA256:
        errors.append("LICENSE must contain the unmodified canonical AGPL version 3 text")
    attributes = (root / ".gitattributes").read_text(encoding="utf-8").splitlines()
    if "LICENSE text eol=lf" not in attributes:
        errors.append(".gitattributes must preserve canonical LICENSE line endings")

    with (root / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle).get("project", {})
    if project.get("license") != LICENSE_EXPRESSION:
        errors.append(f"pyproject.toml must declare {LICENSE_EXPRESSION}")
    if project.get("license-files") != ["LICENSE", "LICENSE-SCOPE.md", "NOTICE.md"]:
        errors.append("pyproject.toml must package the license, scope, and data notices")

    web_package = json.loads((root / "apps/web/package.json").read_text(encoding="utf-8"))
    if web_package.get("license") != LICENSE_EXPRESSION:
        errors.append(f"apps/web/package.json must declare {LICENSE_EXPRESSION}")

    scope = (root / "LICENSE-SCOPE.md").read_text(encoding="utf-8")
    notice = (root / "NOTICE.md").read_text(encoding="utf-8")
    for data_path in DATA_EXCLUSIONS:
        if data_path not in scope:
            errors.append(f"LICENSE-SCOPE.md must exclude {data_path}")
    if "grants no trademark rights" not in scope:
        errors.append("LICENSE-SCOPE.md must retain the trademark exclusion")
    if "Data sourced by [Tiingo]" not in notice:
        errors.append("NOTICE.md must retain Tiingo attribution")
    if "Kenneth R. French Data Library" not in notice:
        errors.append("NOTICE.md must retain the factor-data attribution")

    shell = (root / "apps/web/src/components/Shell.tsx").read_text(encoding="utf-8")
    if SOURCE_URL not in shell or "AGPL-3.0-only" not in shell:
        errors.append("the interactive application must expose its source and license")
    return errors


def main() -> None:
    errors = licensing_errors(ROOT)
    if errors:
        raise SystemExit("Licensing check failed:\n- " + "\n- ".join(errors))
    print("Licensing check passed.")


if __name__ == "__main__":
    main()
