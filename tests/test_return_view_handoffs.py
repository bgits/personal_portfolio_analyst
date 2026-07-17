import csv
import io
import json
import os
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from app.return_view_handoffs import (
    HandoffAuthorizationError,
    HandoffConflictError,
    HandoffExpiredError,
    ReturnViewHandoffStore,
    build_return_view_csv,
    parse_return_view_csv,
    validate_loopback_origin,
)
from portfolio_analyst.types import BlackLittermanView


class Clock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def __call__(self) -> datetime:
        return self.value


def test_return_view_csv_round_trips_sparse_views_and_guards_spreadsheet_text() -> None:
    content = build_return_view_csv(
        symbols=["AAA", "BBB"],
        names={"AAA": "=Untrusted name", "BBB": "Balanced ETF"},
        current_weights=[0.625, 0.375],
        views=[
            BlackLittermanView(
                symbol="AAA",
                expected_return=0.1875,
                confidence=0.8,
            )
        ],
    )
    rows = list(csv.DictReader(io.StringIO(content)))

    assert rows[0] == {
        "symbol": "AAA",
        "name": "'=Untrusted name",
        "current_weight_pct": "62.5",
        "expected_return_pct": "18.75",
        "confidence_pct": "80",
        "rationale": "",
        "source_url": "",
        "as_of_date": "",
    }
    assert rows[1]["expected_return_pct"] == ""
    parsed = parse_return_view_csv(content, allowed_symbols=["AAA", "BBB"])
    assert parsed.row_count == 2
    assert parsed.view_count == 1
    assert parsed.views[0].model_dump() == {
        "symbol": "AAA",
        "expected_return": 0.1875,
        "confidence": 0.8,
    }


def test_return_view_csv_rejects_partial_or_unsafe_symbol_sets() -> None:
    with pytest.raises(ValueError, match="missing required columns"):
        parse_return_view_csv(
            "symbol,expected_return_pct\nAAA,12\n",
            allowed_symbols=["AAA"],
        )
    with pytest.raises(ValueError, match="duplicates symbol AAA"):
        parse_return_view_csv(
            ("symbol,expected_return_pct,confidence_pct\nAAA,12,60\naaa,13,70\n"),
            allowed_symbols=["AAA"],
        )
    with pytest.raises(ValueError, match="not in the modeled universe"):
        parse_return_view_csv(
            "symbol,expected_return_pct,confidence_pct\nUNKNOWN,12,60\n",
            allowed_symbols=["AAA"],
        )
    with pytest.raises(ValueError, match="between -100% and 300%"):
        parse_return_view_csv(
            "symbol,expected_return_pct,confidence_pct\nAAA,301,60\n",
            allowed_symbols=["AAA"],
        )


def test_return_view_csv_defaults_confidence_and_warns_on_unused_confidence() -> None:
    parsed = parse_return_view_csv(
        ("symbol,expected_return_pct,confidence_pct\nAAA,15,\nBBB,,80\n"),
        allowed_symbols=["AAA", "BBB"],
    )

    assert parsed.view_count == 1
    assert parsed.views[0].confidence == 0.6
    assert parsed.warnings == ["BBB: confidence was ignored because expected return is blank"]


def test_loopback_origin_validation_rejects_remote_or_decorated_urls() -> None:
    assert validate_loopback_origin("http://127.0.0.1:5173/") == "http://127.0.0.1:5173"
    assert validate_loopback_origin("http://localhost:8000") == "http://localhost:8000"
    for value in (
        "https://localhost:5173",
        "http://example.com",
        "http://localhost:5173/rebalance",
        "http://user@localhost:5173",
        "http://localhost:5173?next=remote",
    ):
        with pytest.raises(ValueError):
            validate_loopback_origin(value)


def test_codex_handoff_is_private_scoped_reviewable_and_expiring(tmp_path: Path) -> None:
    clock = Clock(datetime(2026, 7, 16, 14, 0, tzinfo=UTC))
    store = ReturnViewHandoffStore(tmp_path / "handoffs", clock=clock)
    created = store.create(
        portfolio_id="portfolio-1",
        browser_origin="http://127.0.0.1:5173",
        symbols=["AAA", "BBB"],
        names={"AAA": "Alpha", "BBB": "Beta"},
        current_weights=[0.6, 0.4],
        views=[BlackLittermanView(symbol="AAA", expected_return=0.15, confidence=0.7)],
    )
    query = parse_qs(urlsplit(created.codex_url).query)
    handoff_dir = Path(query["path"][0])
    prompt = query["prompt"][0]
    token_match = re.search(
        r"X-Return-View-Handoff-Token: ([A-Za-z0-9_-]+)",
        prompt,
    )

    assert created.status == "pending"
    assert created.row_count == 2
    assert handoff_dir.stat().st_mode & 0o777 == 0o700
    assert (handoff_dir / "return-views.csv").stat().st_mode & 0o777 == 0o600
    assert token_match is not None
    token = token_match.group(1)
    metadata = json.loads((handoff_dir / "metadata.json").read_text())
    assert token not in metadata["token_digest"]
    assert "Do not invent expected returns" in prompt
    assert "Do not click Apply" in prompt
    assert "http://127.0.0.1:5173/api/portfolios/portfolio-1" in prompt
    assert (
        store.status(
            portfolio_id="portfolio-1",
            handoff_id=created.handoff_id,
        ).status
        == "pending"
    )

    completed_csv = (
        "symbol,name,current_weight_pct,expected_return_pct,confidence_pct,"
        "rationale,source_url,as_of_date\n"
        "AAA,Alpha,60,18,80,Approved view,,2026-07-16\n"
        "BBB,Beta,40,,,,,\n"
    )
    with pytest.raises(HandoffAuthorizationError):
        store.complete(
            portfolio_id="portfolio-1",
            handoff_id=created.handoff_id,
            token="wrong-token-with-enough-length",
            content=completed_csv,
        )
    completed = store.complete(
        portfolio_id="portfolio-1",
        handoff_id=created.handoff_id,
        token=token,
        content=completed_csv,
    )
    assert completed.status == "completed"
    assert completed.view_count == 1
    assert completed.views[0].expected_return == 0.18
    with pytest.raises(HandoffConflictError):
        store.complete(
            portfolio_id="portfolio-1",
            handoff_id=created.handoff_id,
            token=token,
            content=completed_csv,
        )

    clock.value += timedelta(hours=2, seconds=1)
    with pytest.raises(HandoffExpiredError):
        store.status(portfolio_id="portfolio-1", handoff_id=created.handoff_id)
    assert not handoff_dir.exists()


def test_handoff_creation_does_not_publish_partial_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = ReturnViewHandoffStore(tmp_path / "handoffs")

    def fail_metadata(_handoff_dir: Path, _metadata: dict) -> None:
        raise OSError("synthetic write failure")

    monkeypatch.setattr(store, "_write_metadata", fail_metadata)
    with pytest.raises(OSError, match="synthetic write failure"):
        store.create(
            portfolio_id="portfolio-1",
            browser_origin="http://localhost:5173",
            symbols=["AAA"],
            names={"AAA": "Alpha"},
            current_weights=[1.0],
            views=[],
        )

    assert list(store.root.iterdir()) == []


def test_periodic_cleanup_fails_closed_for_malformed_and_abandoned_artifacts(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 7, 16, 14, 0, tzinfo=UTC)
    store = ReturnViewHandoffStore(tmp_path / "handoffs", clock=Clock(now))
    store.root.mkdir(parents=True)
    malformed = store.root / "00000000-0000-0000-0000-000000000001"
    malformed.mkdir()
    (malformed / "metadata.json").write_text("{not-json", encoding="utf-8")
    abandoned = store.root / ".tmp-00000000-0000-0000-0000-000000000002"
    abandoned.mkdir()
    old_timestamp = (now - timedelta(hours=3)).timestamp()
    os.utime(abandoned, (old_timestamp, old_timestamp))
    unrelated = store.root / "operator-notes"
    unrelated.mkdir()

    store.cleanup_expired()

    assert not malformed.exists()
    assert not abandoned.exists()
    assert unrelated.exists()
