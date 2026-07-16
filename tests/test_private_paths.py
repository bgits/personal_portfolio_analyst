from pathlib import Path

import pytest
from app.repo import PortfolioRepository
from portfolio_analyst.private_paths import (
    REPOSITORY_ROOT,
    PrivatePathError,
    secure_file_mode,
    validate_private_path,
)


def test_private_path_accepts_external_and_private_root(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    external = tmp_path / "external.csv"
    private = repository / ".private" / "output.csv"

    assert validate_private_path(external, label="input", repository_root=repository) == external
    assert validate_private_path(private, label="output", repository_root=repository) == private


def test_private_path_rejects_other_repository_destinations(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()

    with pytest.raises(
        PrivatePathError,
        match="output_must_be_outside_repository_or_under_private",
    ):
        validate_private_path(
            repository / "output.csv",
            label="output",
            repository_root=repository,
        )


def test_private_path_allows_documented_sqlite_suffix(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    database = repository / "data" / "app.sqlite3"

    assert (
        validate_private_path(
            database,
            label="database",
            repository_root=repository,
            allow_ignored_sqlite=True,
        )
        == database
    )


def test_secure_file_mode_uses_owner_only_permissions(tmp_path: Path) -> None:
    target = tmp_path / "private.csv"
    target.write_text("synthetic", encoding="utf-8")
    target.chmod(0o644)

    secure_file_mode(target)

    assert target.stat().st_mode & 0o777 == 0o600


def test_repository_rejects_unignored_database_inside_repository() -> None:
    with pytest.raises(
        ValueError,
        match="portfolio_database_must_be_outside_repository_or_under_private",
    ):
        PortfolioRepository(REPOSITORY_ROOT / "unsafe-database.db")


def test_repository_creates_owner_only_database_files(tmp_path: Path) -> None:
    database = tmp_path / "private.sqlite3"
    repository = PortfolioRepository(database)

    repository.ensure_schema()

    assert database.stat().st_mode & 0o777 == 0o600
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{database}{suffix}")
        if sidecar.exists():
            assert sidecar.stat().st_mode & 0o777 == 0o600
