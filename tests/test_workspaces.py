from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from support_assertions import json_object, required_element, required_text
from support_types import JsonObject
from test_pcaf import portfolio

from openscope.api import db
from openscope.api.app import create_app
from openscope.api.auth import COOKIE, digest
from openscope.api.settings import Settings
from openscope.xbrl import CONCEPTS, NS

EX = Path(__file__).parent.parent / "examples"


@pytest.fixture
def app(tmp_path: Path) -> FastAPI:
    settings = Settings(
        db_url=f"sqlite:///{tmp_path / 'auth.db'}",
        auth_enabled=True,
        registration_enabled=True,
        require_mfa=False,
        require_verified_email=False,
        cookie_secure=False,
        demo_dir=EX,
    )
    settings.add_demo_defaults()
    return create_app(settings)


def register(client: TestClient, email: str = "one@example.com") -> JsonObject:
    r = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "long safe password 123",
            "workspace": email.split("@")[0],
        },
    )
    assert r.status_code == 201, r.text
    return json_object(r)


def test_auth_sessions_and_roles(app: FastAPI) -> None:
    a = TestClient(app)
    assert a.get("/api/inventories").status_code == 401
    user = register(a)
    cookie = a.cookies[COOKIE]
    assert a.get("/api/auth/me").json()["user"]["id"] == user["id"]
    assert (
        a.post(
            "/api/auth/members",
            json={
                "email": "viewer@example.com",
                "password": "viewer password 123",
                "role": "viewer",
            },
        ).status_code
        == 201
    )
    v = TestClient(app)
    assert (
        v.post(
            "/api/auth/login",
            json={"email": "viewer@example.com", "password": "viewer password 123"},
        ).status_code
        == 200
    )
    assert v.get("/api/inventories").status_code == 200
    assert v.post("/api/demo").status_code == 403
    assert v.get("/api/auth/members").status_code == 403
    assert a.post("/api/demo", headers={"Origin": "https://evil.example"}).status_code == 403
    assert a.post("/api/auth/logout").status_code == 204
    a.cookies.set(COOKIE, cookie, domain="testserver.local", path="/")
    assert a.get("/api/inventories").status_code == 401
    assert (
        a.post(
            "/api/auth/login", json={"email": "one@example.com", "password": "wrong password 123"}
        ).status_code
        == 401
    )
    assert (
        a.post(
            "/api/auth/login",
            json={"email": "one@example.com", "password": "long safe password 123"},
        ).status_code
        == 200
    )
    token = a.cookies[COOKIE]
    with app.state.database.sessions() as s:
        row = s.get(db.LoginSession, digest(token))
        row.expires_at = time.time() - 10
        s.commit()
    assert a.get("/api/inventories").status_code == 401


def test_tenant_isolation_existing_and_new_routes(app: FastAPI) -> None:
    a, b = TestClient(app), TestClient(app)
    ua, ub = register(a), register(b, "two@example.com")
    demo_a = a.post("/api/demo").json()
    demo_b = b.post("/api/demo").json()
    ia, ra = demo_a["inventory_id"], demo_a["run_id"]
    ib = demo_b["inventory_id"]
    assert ia != ib
    for path in [
        f"/inventories/{ia}",
        f"/inventories/{ia}/lines",
        f"/inventories/{ia}/disclosure",
        f"/classification-runs/{ra}",
        f"/classification-runs/{ra}/lines",
        f"/classification-runs/{ra}/audit",
    ]:
        assert b.get("/api" + path).status_code == 404, path
    assert b.delete(f"/api/inventories/{ia}").status_code == 404
    assert b.get(f"/api/inventories/{ib}/disclosure?prior_id={ia}").status_code == 404
    assert (
        b.get(
            f"/api/inventories/{ib}/disclosure/xbrl",
            params={
                "prior_id": ia,
                "entity_identifier": "abc",
                "entity_scheme": "https://example.org",
            },
        ).status_code
        == 404
    )
    assert len(a.get("/api/inventories").json()) == 2
    p = a.post("/api/pcaf/portfolios", json=portfolio().model_dump(mode="json"))
    assert p.status_code == 201, p.text
    assert b.get("/api/pcaf/portfolios").json() == []
    assert b.get(f"/api/pcaf/portfolios/{p.json()['id']}").status_code == 404
    # Supplier classification memory cannot collide for the same key in two workspaces.
    for user in (ua, ub):
        with app.state.database.sessions() as s:
            s.info["tenant_id"] = user["workspace_id"]
            s.add(db.SupplierMemoryRow(key="same supplier", data={"owner": user["email"]}))
            s.commit()
    for user in (ua, ub):
        with app.state.database.sessions() as s:
            s.info["tenant_id"] = user["workspace_id"]
            rows = s.scalars(select(db.SupplierMemoryRow)).all()
            assert len(rows) == 1 and rows[0].data["owner"] == user["email"]


def test_supplier_roundtrip_expiry_and_revoke(app: FastAPI) -> None:
    a, b, supplier = TestClient(app), TestClient(app), TestClient(app)
    register(a)
    register(b, "two@example.com")
    r = a.post(
        "/api/supplier-requests",
        json={"supplier": "Steel Ltd", "email": "supplier@example.com", "reporting_year": 2025},
    )
    assert r.status_code == 201, r.text
    invite = r.json()
    token = invite["portal_path"].split("token=")[1]
    headers = {"Authorization": "Bearer " + token}
    rid = invite["id"]
    assert b.get("/api/supplier-requests").json() == []
    assert b.post(f"/api/supplier-requests/{rid}/revoke").status_code == 404
    assert supplier.get("/api/supplier-portal/request").status_code == 401
    assert (
        supplier.get(
            "/api/supplier-portal/request", headers={"Authorization": "Bearer invalid"}
        ).status_code
        == 404
    )
    data = supplier.get("/api/supplier-portal/request", headers=headers).json()
    assert data["supplier"] == "Steel Ltd" and "email" not in data
    submission = {
        "scope1_tco2e": 100,
        "scope2_location_tco2e": 20,
        "contact_name": "Supplier",
        "methodology": "GHG Protocol corporate inventory",
    }
    assert (
        supplier.post(
            "/api/supplier-portal/request", json={**submission, "scope1_tco2e": -1}, headers=headers
        ).status_code
        == 422
    )
    assert (
        supplier.post("/api/supplier-portal/request", json=submission, headers=headers).status_code
        == 200
    )
    assert (
        supplier.post("/api/supplier-portal/request", json=submission, headers=headers).status_code
        == 409
    )
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/review",
            json={"decision": "changes_requested", "note": "Please add Scope 3"},
        ).status_code
        == 200
    )
    assert (
        supplier.get("/api/supplier-portal/request", headers=headers).json()["feedback"]
        == "Please add Scope 3"
    )
    assert (
        supplier.post(
            "/api/supplier-portal/request",
            json={**submission, "scope3_tco2e": 500},
            headers=headers,
        ).status_code
        == 200
    )
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/review",
            json={"decision": "accepted", "note": "Evidence reviewed"},
        ).status_code
        == 200
    )
    assert (
        supplier.post("/api/supplier-portal/request", json=submission, headers=headers).status_code
        == 409
    )
    assert a.post(f"/api/supplier-requests/{rid}/revoke").status_code == 200
    assert supplier.get("/api/supplier-portal/request", headers=headers).status_code == 404
    assert token not in str(a.get("/api/supplier-requests").json())
    # Expired invitations fail closed independently of status.
    r = a.post(
        "/api/supplier-requests",
        json={"supplier": "Expired", "email": "expired@example.com", "reporting_year": 2025},
    ).json()
    with Session_for(app) as s:
        row = s.get(db.SupplierRequest, r["id"])
        assert row is not None
        row.expires_at = time.time() - 1
        s.commit()
    assert (
        supplier.get(
            "/api/supplier-portal/request",
            headers={"Authorization": "Bearer " + r["portal_path"].split("token=")[1]},
        ).status_code
        == 404
    )


def Session_for(app: FastAPI) -> Session:
    # Test-only maintenance access.
    from sqlalchemy.orm import Session

    return Session(app.state.database.engine)


def test_xbrl_export_and_tagging(app: FastAPI) -> None:
    a = TestClient(app)
    register(a)
    a.post("/api/demo")
    inventories = a.get("/api/inventories").json()
    current, prior = inventories
    inv_id = current["id"]
    tagged = a.get(f"/api/inventories/{inv_id}/disclosure/tagging")
    assert tagged.status_code == 200, tagged.text
    assert len(tagged.json()["mapped"]) == 26
    assert "energy_total" in {m["key"] for m in tagged.json()["mapped"]}
    assert "energy_intensity" in tagged.json()["unmapped"]
    r = a.get(
        f"/api/inventories/{inv_id}/disclosure/xbrl",
        params={
            "entity_identifier": "Example & Sons",
            "entity_scheme": "https://example.org/entities",
            "prior_id": prior["id"],
            "base_id": prior["id"],
        },
    )
    assert r.status_code == 200, r.text
    xml = ET.fromstring(r.text)
    assert required_text(required_element(xml, ".//xbrli:identifier", NS)) == "Example & Sons"
    facts = [x for x in xml if x.tag.startswith("{" + NS["esrs"] + "}")]
    coverage = a.get(
        f"/api/inventories/{inv_id}/disclosure/tagging",
        params={"prior_id": prior["id"], "base_id": prior["id"]},
    ).json()
    assert len(facts) == sum(len(m["populated_periods"]) for m in coverage["mapped"])
    assert xml.findall(
        ".//{http://xbrl.org/2006/xbrldi}explicitMember"
    )  # baseline/category dimensions
    disclosure = a.get(f"/api/inventories/{inv_id}/disclosure").json()
    expected = {row["key"]: row["current"] for row in disclosure["rows"]}
    for key in ("scope1", "scope2_location", "scope2_market", "scope3"):
        concept = CONCEPTS[key]
        fact = required_element(xml, f'esrs:{concept}[@contextRef="current"]', NS)
        assert float(required_text(fact)) == pytest.approx(expected[key], abs=0.0005)
        assert fact.get("unitRef") == "tCO2e"


def test_additive_migration(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE inventories (id INTEGER PRIMARY KEY, name TEXT)")
    c.execute("INSERT INTO inventories VALUES (1, 'old inventory')")
    c.execute("CREATE TABLE supplier_memory (key TEXT PRIMARY KEY, data JSON)")
    c.execute("INSERT INTO supplier_memory VALUES (?, ?)", ("supplier", '{"old": true}'))
    c.commit()
    c.close()
    db.Database(f"sqlite:///{path}")
    db.Database(f"sqlite:///{path}")  # idempotent
    c = sqlite3.connect(path)
    assert c.execute("SELECT tenant_id FROM inventories").fetchone()[0] == "legacy"
    assert c.execute("SELECT tenant_id, key FROM tenant_supplier_memory").fetchall() == [
        ("legacy", "supplier")
    ]


def test_secure_defaults_closed_registration_and_demo_conflict(tmp_path: Path) -> None:
    settings = Settings(
        db_url=f"sqlite:///{tmp_path / 'secure.db'}",
        auth_enabled=True,
        datasets=[],
        registration_enabled=True,
        require_mfa=False,
        require_verified_email=False,
    )
    c = TestClient(create_app(settings), base_url="https://testserver")
    r = c.post(
        "/api/auth/register",
        json={
            "email": "secure@example.com",
            "password": "secure password 123",
            "workspace": "Secure",
        },
    )
    assert r.status_code == 201
    cookie = r.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=strict" in cookie
    assert c.get("/api/health").headers["x-frame-options"] == "DENY"
    settings.registration_enabled = False
    assert (
        c.post(
            "/api/auth/register",
            json={
                "email": "closed@example.com",
                "password": "secure password 123",
                "workspace": "Closed",
            },
        ).status_code
        == 403
    )
    with pytest.raises(ValueError, match="mutually exclusive"):
        create_app(Settings(auth_enabled=True, public_demo=True))


def test_authenticated_reviewer_identity_cannot_be_spoofed(app: FastAPI) -> None:
    c = TestClient(app)
    user = register(c)
    demo = c.post("/api/demo").json()
    rid = demo["run_id"]
    lines = c.get(f"/api/classification-runs/{rid}/lines?status=needs_review").json()
    line = lines[0]["line_id"]
    r = c.post(
        f"/api/classification-runs/{rid}/lines/{line}/review",
        json={
            "reviewer": "spoofed@other-company.example",
            "action": "exclude",
            "note": "Not in boundary",
        },
    )
    assert r.status_code == 200, r.text
    assert c.get(f"/api/classification-runs/{rid}/audit").json()[0]["reviewer"] == user["email"]


def test_configurable_embedding_is_explicit_opt_in(tmp_path: Path) -> None:
    c = TestClient(
        create_app(
            Settings(
                auth_enabled=False,
                db_url=f"sqlite:///{tmp_path / 'embed.db'}",
                datasets=[],
                frame_ancestors="https://trusted.example",
            )
        )
    )
    response = c.get("/api/health")
    assert "x-frame-options" not in response.headers
    assert "frame-ancestors https://trusted.example" in response.headers["content-security-policy"]
