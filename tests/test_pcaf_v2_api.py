"""PCAF v2 HTTP validation, immutable snapshots and tenant isolation."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from support_identity import register
from support_types import JsonObject
from test_pcaf_v2 import case

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.system.settings import Settings as Settings


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    return create_app(
        Settings(
            db_url=f"sqlite:///{tmp_path}/pcaf.db",
            auth_enabled=True,
            registration_enabled=True,
            require_mfa=False,
            require_verified_email=False,
            cookie_secure=False,
        )
    )


def test_v2_routes_persistence_legacy_and_tenant_isolation(app: FastAPI) -> None:
    a, b = TestClient(app), TestClient(app)
    assert a.get("/api/pcaf/methodology").status_code == 401
    assert a.post("/api/pcaf/calculate", json=case()).status_code == 401
    register(a, "pcaf-a@example.org")
    register(b, "pcaf-b@example.org")
    assert len(a.get("/api/pcaf/templates").json()) == 36
    assert (
        "sub_sovereign_debt" in a.get("/api/pcaf/methodology").json()["unsupported_asset_classes"]
    )
    payload = case()
    r = a.post("/api/pcaf/portfolios", json=payload)
    assert r.status_code == 201, r.text
    snapshot = r.json()
    from openscope.pcaf.schemas.v2 import Portfolio as Portfolio

    assert snapshot["data"] == Portfolio.model_validate(payload).model_dump(mode="json")
    assert snapshot["result"]["total_financed_tco2e"] == 420
    assert snapshot["result"]["schema_version"] == 2
    assert b.get(f"/api/pcaf/portfolios/{snapshot['id']}").status_code == 404
    assert b.get("/api/pcaf/portfolios").json() == []
    assert a.put(f"/api/pcaf/portfolios/{snapshot['id']}", json=payload).status_code == 405
    bad = copy.deepcopy(payload)
    bad["exposures"][0]["valuation"]["currency"] = "ZZZ"
    assert a.post("/api/pcaf/portfolios", json=bad).status_code == 422
    assert len(a.get("/api/pcaf/portfolios").json()) == 1
    assert a.get(f"/api/pcaf/portfolios/{snapshot['id']}").json() == snapshot
    # Legacy writes remain explicitly labeled arithmetic-only; never silently upgraded.
    from test_pcaf import portfolio

    legacy = a.post("/api/pcaf/portfolios", json=portfolio().model_dump(mode="json"))
    assert legacy.status_code == 201
    assert legacy.json()["result"]["schema_version"] == 1
    assert legacy.json()["result"]["calculation_complete"] is False


def frozen() -> JsonObject:
    p = case("mortgages/building_energy_label")
    p["exposures"][0]["valuation"].update(
        basis="latest_property_value_frozen",
        as_of="2023-12-31",
        first_accounting_date="2023-12-31",
        fallback_reason="Origination value unavailable",
    )
    return p


def test_property_fallback_freeze_is_enforced_across_snapshots_and_tenants(app: FastAPI) -> None:
    a, b = TestClient(app), TestClient(app)
    register(a, "freeze-a@example.org")
    register(b, "freeze-b@example.org")
    p = frozen()
    # Dry calculation must not establish a permanent baseline.
    assert a.post("/api/pcaf/calculate", json=p).status_code == 200
    p["exposures"][0]["valuation"]["amount"] = 1100
    assert a.post("/api/pcaf/portfolios", json=p).status_code == 201
    p["exposures"][0]["valuation"]["amount"] = 1200
    assert a.post("/api/pcaf/calculate", json=p).status_code == 409
    assert a.post("/api/pcaf/portfolios", json=p).status_code == 409
    assert len(a.get("/api/pcaf/portfolios").json()) == 1
    assert b.post("/api/pcaf/portfolios", json=p).status_code == 201
    p["exposures"][0]["valuation"]["amount"] = 1100
    assert a.post("/api/pcaf/portfolios", json=p).status_code == 201
    # No mutable ledger endpoint or ORM backdoor through normal application sessions.
    with app.state.database.sessions() as session:
        from sqlalchemy import select

        users = session.scalars(select(db__models.User)).all()
        db__sessions.bind_tenant(
            session, next(u.tenant_id for u in users if u.email == "freeze-a@example.org")
        )
        row = session.scalars(select(db__models.PcafValuationLock)).one()
        row.valuation = {"amount": 999}
        with pytest.raises(ValueError, match="cannot be mutated"):
            session.commit()
