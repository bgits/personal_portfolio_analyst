import sys

import pytest

from scripts import export_bundled_demo_data


def test_demo_export_requires_documented_third_party_rights(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "argv", ["export_bundled_demo_data.py", "cache.sqlite3"])

    with pytest.raises(SystemExit, match="documenting redistribution permission for both"):
        export_bundled_demo_data.main()


def test_demo_export_accepts_explicit_rights_confirmation() -> None:
    args = export_bundled_demo_data.build_parser().parse_args(
        ["cache.sqlite3", "--confirm-third-party-redistribution-rights"]
    )

    assert args.confirm_third_party_redistribution_rights is True
