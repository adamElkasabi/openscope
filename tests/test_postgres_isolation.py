"""Real PostgreSQL tests with a non-owner, NOBYPASSRLS runtime role (not SQLite mocks).

Set OPENSCOPE_TEST_POSTGRES_OWNER to an isolated test server owner's SQLAlchemy URL.
The fixture creates/drops a random schema and restricted role in that TEST database.
"""

import os
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from test_pcaf import portfolio

from openscope.api import db
from openscope.api.app import create_app
from openscope.api.rls import TENANT_TABLES, install, verify_runtime
from openscope.api.settings import Settings

OWNER = os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER")
pytestmark = pytest.mark.skipif(not OWNER, reason="Isolated PostgreSQL test server not configured")


@pytest.fixture(scope="module")
def postgres():
    owner = create_engine(OWNER)
    suffix = secrets.token_hex(6)
    schema, role, password = "os_test_" + suffix, "os_app_" + suffix, secrets.token_urlsafe(24)
    with owner.begin() as c:
        c.execute(text(f'CREATE SCHEMA "{schema}"'))
        # Identifiers are generated hex, password generated URL-safe; not user-provided SQL.
        c.execute(text(f"CREATE ROLE {role} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{password}'"))
    owner_url = make_url(OWNER).update_query_dict({"options": f"-csearch_path={schema}"})
    migration = db.Database(owner_url.render_as_string(hide_password=False))
    install(migration.engine)
    install(migration.engine)  # idempotent policy migration
    with owner.begin() as c:
        c.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO {role}"))
        c.execute(
            text(f"GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA {schema} TO {role}")
        )
        c.execute(text(f"GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {role}"))
    runtime_url = owner_url.set(username=role, password=password)
    runtime = db.Database(runtime_url.render_as_string(hide_password=False), initialize=False)
    verify_runtime(runtime.engine)
    yield runtime, migration, runtime_url.render_as_string(hide_password=False)
    runtime.engine.dispose()
    migration.engine.dispose()
    with owner.begin() as c:
        c.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        c.execute(text(f"DROP ROLE {role}"))
    owner.dispose()


def insert_inventory(database, tenant, name):
    with database.sessions() as s:
        s.info["tenant_id"] = tenant
        row = db.Inventory(
            name=name, source="upload", gwp_set="AR6", reporting_year=2025, summary={}, errors=[]
        )
        s.add(row)
        s.commit()
        return row.id


def test_raw_sql_omitting_tenant_predicate_and_transaction_context_reset(postgres):
    runtime, _, _ = postgres
    a = insert_inventory(runtime, "tenant-a", "Private A")
    b = insert_inventory(runtime, "tenant-b", "Private B")
    for tenant, expected in [("tenant-a", a), ("tenant-b", b)]:
        with runtime.sessions() as s:
            s.info["tenant_id"] = tenant
            # Deliberately bypass the ORM loader-criteria filter.
            rows = s.execute(text("SELECT id FROM inventories")).scalars().all()
            assert rows == [expected]
    with runtime.engine.connect() as c:
        # A connection checked out without a scoped transaction sees nothing.
        assert c.execute(text("SELECT id FROM inventories")).all() == []
    with runtime.engine.begin() as c:
        c.execute(text("SELECT set_config('openscope.tenant_id', 'tenant-a', true)"))
        assert c.execute(text("SELECT id FROM inventories")).scalars().all() == [a]
    with runtime.engine.begin() as c:
        assert c.execute(text("SELECT current_setting('openscope.tenant_id', true)")).scalar() in (
            "",
            None,
        )
        assert c.execute(text("SELECT id FROM inventories")).all() == []


def test_raw_sql_write_policy_and_cross_tenant_parent_foreign_key(postgres):
    runtime, _, _ = postgres
    b = insert_inventory(runtime, "parent-b", "B parent")
    with pytest.raises(DBAPIError), runtime.engine.begin() as c:
        c.execute(text("SELECT set_config('openscope.tenant_id', 'parent-a', true)"))
        c.execute(
            text(
                "INSERT INTO inventories (tenant_id,name,created_at,source,gwp_set,summary,errors) "
                "VALUES ('parent-b','forged',CURRENT_TIMESTAMP,'upload','AR6','{}','[]')"
            )
        )
    with pytest.raises(DBAPIError, match="tenant_parent"), runtime.engine.begin() as c:
        c.execute(text("SELECT set_config('openscope.tenant_id', 'parent-a', true)"))
        c.execute(
            text(
                "INSERT INTO result_lines "
                "(tenant_id,inventory_id,activity_id,scope,co2e_kg,activity,result) "
                "VALUES ('parent-a',:parent,'forged',1,1,'{}','{}')"
            ),
            {"parent": b},
        )
    with runtime.engine.begin() as c:
        c.execute(text("SELECT set_config('openscope.tenant_id', 'tenant-a', true)"))
        assert (
            c.execute(
                text("UPDATE inventories SET name='changed' WHERE tenant_id='tenant-b'")
            ).rowcount
            == 0
        )
        assert c.execute(text("DELETE FROM inventories WHERE tenant_id='tenant-b'")).rowcount == 0


def test_runtime_cannot_disable_rls_and_bypass_roles_are_rejected(postgres):
    runtime, migration, _ = postgres
    with pytest.raises(DBAPIError), runtime.engine.begin() as c:
        c.execute(text("ALTER TABLE inventories DISABLE ROW LEVEL SECURITY"))
    with pytest.raises(ValueError, match="superuser|BYPASSRLS"):
        verify_runtime(migration.engine)
    with runtime.engine.connect() as c:
        rows = c.execute(
            text(
                "SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class "
                "WHERE relnamespace=current_schema()::regnamespace"
            )
        ).all()
        enabled = {row.relname for row in rows if row.relrowsecurity and row.relforcerowsecurity}
        assert set(TENANT_TABLES) <= enabled


def test_http_identity_and_supplier_capability_use_rls_scoping(postgres):
    _, _, url = postgres
    settings = Settings(
        db_url=url,
        datasets=[],
        cookie_secure=False,
        registration_enabled=True,
        require_mfa=False,
        require_verified_email=False,
    )
    app = create_app(settings)
    a, b, external = TestClient(app), TestClient(app), TestClient(app)
    for client, email in [(a, "pg-a@example.test"), (b, "pg-b@example.test")]:
        r = client.post(
            "/api/auth/register",
            json={"email": email, "password": "postgres test password", "workspace": email},
        )
        assert r.status_code == 201, r.text
    r = a.post("/api/pcaf/portfolios", json=portfolio().model_dump(mode="json"))
    assert r.status_code == 201, r.text
    assert b.get("/api/pcaf/portfolios").json() == []
    assert b.get(f"/api/pcaf/portfolios/{r.json()['id']}").status_code == 404
    invite = a.post(
        "/api/supplier-requests",
        json={"supplier": "PG supplier", "email": "s@example.test", "reporting_year": 2025},
    )
    assert invite.status_code == 201, invite.text
    token = invite.json()["portal_path"].split("token=")[1]
    assert b.get("/api/supplier-requests").json() == []
    headers = {"Authorization": "Bearer " + token}
    assert external.get("/api/supplier-portal/request", headers=headers).status_code == 200
    assert (
        external.post(
            "/api/supplier-portal/request",
            headers=headers,
            json={
                "scope1_tco2e": 10,
                "scope2_location_tco2e": 2,
                "methodology": "Independent PG test",
                "contact_name": "Supplier",
            },
        ).status_code
        == 200
    )
    request_id = invite.json()["id"]
    assert (
        a.post(
            f"/api/supplier-requests/{request_id}/review",
            json={"decision": "accepted", "note": "PG evidence verified"},
        ).status_code
        == 200
    )
    assert a.post(f"/api/supplier-requests/{request_id}/revoke").status_code == 200
    assert external.get("/api/supplier-portal/request", headers=headers).status_code == 404


def test_permissive_policy_cannot_override_restrictive_tenant_boundary(postgres):
    runtime, migration, _ = postgres
    with migration.engine.begin() as c:
        c.execute(
            text("CREATE POLICY accidental_permissive ON inventories FOR SELECT USING (true)")
        )
    try:
        with runtime.engine.begin() as c:
            c.execute(text("SELECT set_config('openscope.tenant_id', 'nobody', true)"))
            assert c.execute(text("SELECT id FROM inventories")).all() == []
    finally:
        with migration.engine.begin() as c:
            c.execute(text("DROP POLICY accidental_permissive ON inventories"))


def test_pcaf_frozen_valuation_concurrency_and_rls(postgres):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from test_pcaf_v2_api import frozen
    from test_workspaces import register

    runtime, _, url = postgres
    app = create_app(
        Settings(
            db_url=url,
            registration_enabled=True,
            require_mfa=False,
            require_verified_email=False,
            cookie_secure=False,
        )
    )
    a, b = TestClient(app), TestClient(app)
    user_a = register(a, "pcaf-freeze-a@example.org")
    user_b = register(b, "pcaf-freeze-b@example.org")
    barrier = Barrier(2)

    def save(amount):
        # Separate clients/connections, same authenticated tenant, competing first valuations.
        client = TestClient(app)
        client.cookies.update(a.cookies)
        payload = frozen()
        payload["exposures"][0]["valuation"]["amount"] = amount
        barrier.wait()
        return client.post("/api/pcaf/portfolios", json=payload).status_code

    with ThreadPoolExecutor(2) as workers:
        statuses = list(workers.map(save, (1100, 1200)))
    assert sorted(statuses) == [201, 409]
    assert len(a.get("/api/pcaf/portfolios").json()) == 1
    assert b.post("/api/pcaf/portfolios", json=frozen()).status_code == 201
    with runtime.engine.begin() as c:
        c.execute(
            text("SELECT set_config('openscope.tenant_id', :t, true)"),
            {"t": user_a["workspace_id"]},
        )
        assert len(c.execute(text("SELECT * FROM pcaf_valuation_locks")).all()) == 1
        assert c.execute(text("UPDATE pcaf_valuation_locks SET valuation='{}'")).rowcount == 0
        assert c.execute(text("DELETE FROM pcaf_valuation_locks")).rowcount == 0
        assert (
            c.execute(
                text("SELECT * FROM pcaf_valuation_locks WHERE tenant_id=:t"),
                {"t": user_b["workspace_id"]},
            ).all()
            == []
        )
