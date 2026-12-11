import json
import sqlite3
from contextlib import closing
from datetime import date

import pytest
from app.repo import PortfolioRepository
from app.stored_payloads import (
    StoredPayloadError,
    decode_stored_payload,
    encode_stored_payload,
)
from portfolio_analyst.types import Holding


def test_stored_payload_envelope_round_trips_and_rejects_contract_drift() -> None:
    encoded = encode_stored_payload("analysis", {"available": True, "points": []})

    assert decode_stored_payload(encoded, "analysis") == {
        "available": True,
        "points": [],
    }
    with pytest.raises(StoredPayloadError, match="type does not match"):
        decode_stored_payload(encoded, "dashboard")

    unsupported = json.dumps(
        {
            "storage_schema_version": 99,
            "payload_type": "analysis",
            "payload": {},
        }
    )
    with pytest.raises(StoredPayloadError, match="Unsupported"):
        decode_stored_payload(unsupported, "analysis")


def test_legacy_bare_stored_payload_is_upcast() -> None:
    legacy = json.dumps({"available": False, "detail": "Legacy document"})

    assert decode_stored_payload(legacy, "analysis") == {
        "available": False,
        "detail": "Legacy document",
    }


def test_legacy_database_without_migration_ledger_upgrades_without_data_loss(tmp_path) -> None:
    path = tmp_path / "legacy.sqlite3"
    repository = PortfolioRepository(path)
    repository.ensure_schema()
    record = repository.create_portfolio(
        "Legacy portfolio",
        "Synthetic",
        date(2026, 7, 10),
        [Holding(symbol="AAA", name="Alpha", quantity=1, market_value=100)],
        [],
        [],
    )
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("DROP TABLE schema_migrations")
        connection.execute("PRAGMA user_version = 0")

    repository.ensure_schema()

    assert repository.get_portfolio(record.id) == record
    with closing(sqlite3.connect(path)) as connection, connection:
        versions = [
            row[0]
            for row in connection.execute("SELECT version FROM schema_migrations ORDER BY version")
        ]
        user_version = connection.execute("PRAGMA user_version").fetchone()[0]
    assert versions == [1, 2, 3, 4, 5, 6]
    assert user_version == 6
