from __future__ import annotations

import os
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
PRIVATE_DIRECTORY_NAME = ".private"


class PrivatePathError(ValueError):
    """A private-data path would cross the repository publication boundary."""


def _is_within(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def validate_private_path(
    path: str | Path,
    *,
    label: str,
    repository_root: str | Path = REPOSITORY_ROOT,
    allow_ignored_sqlite: bool = False,
) -> Path:
    resolved = Path(path).expanduser().resolve(strict=False)
    root = Path(repository_root).expanduser().resolve(strict=False)
    if not _is_within(resolved, root):
        return resolved

    private_root = root / PRIVATE_DIRECTORY_NAME
    if _is_within(resolved, private_root):
        return resolved
    if allow_ignored_sqlite and resolved.suffix.lower() == ".sqlite3":
        return resolved

    raise PrivatePathError(f"{label}_must_be_outside_repository_or_under_private")


def secure_file_mode(path: str | Path) -> None:
    candidate = Path(path)
    if candidate.exists():
        os.chmod(candidate, 0o600)
