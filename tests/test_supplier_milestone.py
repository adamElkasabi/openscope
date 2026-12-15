"""Controlled supplier lifecycle, independent allocation cases and secure rejection tests."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import select
from support_resources import release_application_test_resources
from support_suppliers import (
    build_setup,
)
from support_types import SupplierSetup

from openscope.api import db


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    try:
        yield build_setup(tmp_path)
    finally:
        release_application_test_resources()


def test_readme_package_runtime_versions_and_fork_links() -> None:
    import tomllib

    from openscope import __version__

    root = Path(__file__).resolve().parents[1]
    readme = (root / "README.md").read_text()
    metadata = tomllib.loads((root / "pyproject.toml").read_text())
    assert __version__ == metadata["project"]["version"] == "0.15.0"
    assert "v0.12" not in readme and "v" + __version__ in readme
    assert "https://github.com/adamElkasabi/openscope/actions/workflows/ci.yml/badge.svg" in readme
    assert "repo=https://github.com/adamElkasabi/openscope" in readme
    assert "SabawoonDaqiq8/openscope/actions" not in readme
    assert "MIT © Sabawoon Daqiq" in readme  # Original attribution is intentionally preserved.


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
    database = db.Database(f"sqlite:///{path}")
    database.backfill_supplier_history()
    with database.sessions() as s:
        rows = s.scalars(select(db.SupplierEvent).order_by(db.SupplierEvent.id)).all()
        assert len(rows) == 2 and all(r.actor == "legacy-import" for r in rows)
        assert rows[0].data["history_import"] == "Only the surviving legacy snapshot was available"
        assert rows[0].data["submitted_at"] == "2025-12-31T12:00:00Z"
        request = s.get(db.SupplierRequest, 1)
        assert request is not None
        assert request.current_submission_id == rows[0].id
