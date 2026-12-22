"""Original additive SQLite migration/backfill assertions, moved without rewrites."""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import select
from support_resources import release_application_test_resources

from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models


@pytest.fixture(autouse=True)
def release_resources() -> Iterator[None]:
    yield
    release_application_test_resources()


def test_additive_migration(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE inventories (id INTEGER PRIMARY KEY, name TEXT)")
    c.execute("INSERT INTO inventories VALUES (1, 'old inventory')")
    c.execute("CREATE TABLE supplier_memory (key TEXT PRIMARY KEY, data JSON)")
    c.execute("INSERT INTO supplier_memory VALUES (?, ?)", ("supplier", '{"old": true}'))
    c.commit()
    c.close()
    db__database.Database(f"sqlite:///{path}")
    db__database.Database(f"sqlite:///{path}")  # idempotent
    c = sqlite3.connect(path)
    assert c.execute("SELECT tenant_id FROM inventories").fetchone()[0] == "legacy"
    assert c.execute("SELECT tenant_id, key FROM tenant_supplier_memory").fetchall() == [
        ("legacy", "supplier")
    ]


def test_legacy_history_backfill_is_additive_honest_and_idempotent(tmp_path: Path) -> None:
    import sqlite3

    path = tmp_path / "legacy-supplier.db"
    with sqlite3.connect(path) as c:
        c.execute(
            "CREATE TABLE supplier_requests (id INTEGER PRIMARY KEY, tenant_id"
            " VARCHAR(64), supplier VARCHAR(200), email VARCHAR(254), reportin"
            "g_year INTEGER, token_hash VARCHAR(64), expires_at FLOAT, status "
            "VARCHAR(20), submission JSON, review JSON)"
        )
        c.execute(
            "INSERT INTO supplier_requests VALUES (1,?,?,?,?,?,?,?,?,?)",
            (
                "legacy",
                "Legacy supplier",
                "legacy@example.org",
                2025,
                "legacyhash",
                time.time() + 3600,
                "accepted",
                json.dumps({"scope1_tco2e": 100, "submitted_at": "2025-12-31T12:00:00Z"}),
                json.dumps({"note": "Legacy review", "reviewer": "prior@example.org"}),
            ),
        )
    database = db__database.Database(f"sqlite:///{path}")
    database.backfill_supplier_history()
    with database.sessions() as s:
        rows = s.scalars(
            select(db__models.SupplierEvent).order_by(db__models.SupplierEvent.id)
        ).all()
        assert len(rows) == 2 and all(r.actor == "legacy-import" for r in rows)
        assert rows[0].data["history_import"] == "Only the surviving legacy snapshot was available"
        assert rows[0].data["submitted_at"] == "2025-12-31T12:00:00Z"
        request = s.get(db__models.SupplierRequest, 1)
        assert request is not None
        assert request.current_submission_id == rows[0].id
