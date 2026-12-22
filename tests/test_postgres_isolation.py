"""Real PostgreSQL tests with a non-owner, NOBYPASSRLS runtime role (not SQLite mocks).

Set OPENSCOPE_TEST_POSTGRES_OWNER to an isolated test server owner's SQLAlchemy URL.
The fixture creates/drops a random schema and restricted role in that TEST database.
"""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from support_types import ApiResponse, JsonObject, PostgresSetup
from test_pcaf import portfolio

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.persistence.sqlalchemy.rls import TENANT_TABLES as TENANT_TABLES
from openscope.infrastructure.persistence.sqlalchemy.rls import install as install
from openscope.infrastructure.persistence.sqlalchemy.rls import verify_runtime as verify_runtime
from openscope.infrastructure.system.settings import Settings as Settings

OWNER = os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER")
pytestmark = pytest.mark.skipif(not OWNER, reason="Isolated PostgreSQL test server not configured")


@pytest.fixture(scope="module")
def postgres() -> Iterator[PostgresSetup]:
    assert OWNER is not None
    owner = create_engine(OWNER)
    suffix = secrets.token_hex(6)
    schema, role, password = "os_test_" + suffix, "os_app_" + suffix, secrets.token_urlsafe(24)
    with owner.begin() as c:
        c.execute(text(f'CREATE SCHEMA "{schema}"'))
        # Identifiers are generated hex, password generated URL-safe; not user-provided SQL.
        c.execute(text(f"CREATE ROLE {role} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{password}'"))
    owner_url = make_url(OWNER).update_query_dict({"options": f"-csearch_path={schema}"})
    migration = db__database.Database(owner_url.render_as_string(hide_password=False))
    install(migration.engine)
    install(migration.engine)  # idempotent policy migration
    with owner.begin() as c:
        c.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO {role}"))
        c.execute(
            text(f"GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA {schema} TO {role}")
        )
        c.execute(text(f"GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {role}"))
    runtime_url = owner_url.set(username=role, password=password)
    runtime = db__database.Database(
        runtime_url.render_as_string(hide_password=False), initialize=False
    )
    verify_runtime(runtime.engine)
    yield runtime, migration, runtime_url.render_as_string(hide_password=False)
    runtime.engine.dispose()
    migration.engine.dispose()
    with owner.begin() as c:
        c.execute(text(f"DROP SCHEMA {schema} CASCADE"))
        c.execute(text(f"DROP ROLE {role}"))
    owner.dispose()


def insert_inventory(database: db__database.Database, tenant: str, name: str) -> int:
    with database.sessions() as s:
        s.info["tenant_id"] = tenant
        row = db__models.Inventory(
            name=name, source="upload", gwp_set="AR6", reporting_year=2025, summary={}, errors=[]
        )
        s.add(row)
        s.commit()
        return row.id


def test_raw_sql_omitting_tenant_predicate_and_transaction_context_reset(
    postgres: PostgresSetup,
) -> None:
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


def test_raw_sql_write_policy_and_cross_tenant_parent_foreign_key(postgres: PostgresSetup) -> None:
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


def test_runtime_cannot_disable_rls_and_bypass_roles_are_rejected(postgres: PostgresSetup) -> None:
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


def test_http_identity_and_supplier_capability_use_rls_scoping(postgres: PostgresSetup) -> None:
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


def test_permissive_policy_cannot_override_restrictive_tenant_boundary(
    postgres: PostgresSetup,
) -> None:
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


def test_pcaf_frozen_valuation_concurrency_and_rls(postgres: PostgresSetup) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from support_identity import register
    from test_pcaf_v2_api import frozen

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

    def save(amount: int) -> int:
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


def test_supplier_evidence_history_and_concurrent_incorporation(
    postgres: PostgresSetup, tmp_path: Path
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from support_suppliers import accepted, allocation, build_setup, inventory

    runtime, _, url = postgres
    setup = build_setup(tmp_path, url, prefix="pgsupplier")
    settings, app, a, b, portal, ua, ub = setup
    invitation, h, file, row = accepted(setup)
    rid, fid = row["id"], file["id"]
    assert portal.get(f"/api/supplier-portal/evidence/{fid}/download", headers=h).status_code == 200
    assert b.get(f"/api/supplier-requests/{rid}/history").status_code == 404
    inv = inventory(a)
    body = allocation(inv["id"], row["current_submission_id"])
    preview = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body)
    assert preview.status_code == 200, preview.text
    payload = {**body, "preview_token": preview.json()["preview_token"]}
    barrier = Barrier(2)

    def apply(_: int) -> ApiResponse:
        client = TestClient(app)
        client.cookies.update(a.cookies)
        barrier.wait()
        return client.post(f"/api/supplier-requests/{rid}/incorporation", json=payload)

    with ThreadPoolExecutor(2) as workers:
        results = list(workers.map(apply, range(2)))
    assert sorted(r.status_code for r in results) == [201, 409]
    result = next(r.json() for r in results if r.status_code == 201)
    assert a.get(f"/api/inventories/{result['inventory_id']}").json()["total_tco2e"] == 12
    # Even correctly tenant-labelled children cannot reference another tenant's request.
    with (
        pytest.raises(DBAPIError, match="supplier_events_request_id_tenant"),
        runtime.engine.begin() as c,
    ):
        c.execute(
            text("SELECT set_config('openscope.tenant_id', :t, true)"),
            {"t": ub["workspace_id"]},
        )
        c.execute(
            text(
                "INSERT INTO supplier_events "
                "(tenant_id,request_id,kind,actor,occurred_at,data) "
                "VALUES (:t,:r,'forged','attacker',CURRENT_TIMESTAMP,'{}')"
            ),
            {"t": ub["workspace_id"], "r": rid},
        )
    events = a.get(f"/api/supplier-requests/{rid}/history").json()
    assert sum(e["kind"] == "inventory.incorporated" for e in events) == 1
    with runtime.engine.begin() as c:
        c.execute(
            text("SELECT set_config('openscope.tenant_id', :t, true)"), {"t": ua["workspace_id"]}
        )
        assert c.execute(text("UPDATE supplier_events SET data='{}'")).rowcount == 0
        assert c.execute(text("DELETE FROM supplier_events")).rowcount == 0
        assert c.execute(text("DELETE FROM supplier_inventory_links")).rowcount == 0
        for table in (
            "supplier_evidence",
            "supplier_events",
            "supplier_inventory_links",
            "supplier_inventory_states",
            "supplier_quotas",
        ):
            assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() > 0
        c.execute(
            text("SELECT set_config('openscope.tenant_id', :t, true)"), {"t": ub["workspace_id"]}
        )
        for table in (
            "supplier_evidence",
            "supplier_events",
            "supplier_inventory_links",
            "supplier_inventory_states",
            "supplier_quotas",
        ):
            assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0


def test_supplier_concurrent_cross_request_upload_quota_is_atomic(
    postgres: PostgresSetup, tmp_path: Path
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from sqlalchemy import event
    from support_suppliers import build_setup, headers, invite, upload

    _, _, url = postgres
    settings, app, a, b, portal, ua, ub = build_setup(tmp_path, url, prefix="pgquota")
    one, two = invite(a), invite(a)
    # Initialize the shared quota and then force both transactions to read the same version.
    assert upload(portal, headers(one), b"initial quota").status_code == 201
    barrier = Barrier(2)

    def synchronize(session: Session, *args: object) -> None:
        if any(isinstance(obj, db__models.SupplierEvidence) for obj in session.new):
            barrier.wait(timeout=15)

    event.listen(db__sessions.TenantSession, "before_flush", synchronize)
    try:

        def send(invitation: JsonObject) -> int:
            return upload(TestClient(app), headers(invitation), b"concurrent document").status_code

        with ThreadPoolExecutor(2) as workers:
            results = list(workers.map(send, (one, two)))
    finally:
        event.remove(db__sessions.TenantSession, "before_flush", synchronize)
    assert sorted(results) == [201, 409]
    with app.state.database.sessions() as s:
        db__sessions.bind_tenant(s, ua["workspace_id"])
        from sqlalchemy import func, select

        assert s.scalar(select(func.count()).select_from(db__models.SupplierEvidence)) == 2
        assert s.get(db__models.SupplierQuota, ua["workspace_id"]).size_bytes == len(
            b"initial quota"
        ) + len(b"concurrent document")


@pytest.mark.parametrize("failure", ["calculation", "commit", "close"])
def test_pcaf_failed_first_save_rolls_back_reservation(
    postgres: PostgresSetup,
    failure: str,
) -> None:
    from sqlalchemy import event
    from test_pcaf_v2_api import frozen

    from openscope.infrastructure.persistence.pcaf_snapshots import SqlAlchemySnapshotStore
    from openscope.pcaf.dispatch import calculate
    from openscope.pcaf.schemas import v2

    runtime, _, _ = postgres
    tenant = "failed-pcaf-save-" + failure
    body = v2.Portfolio.model_validate(frozen())
    with runtime.sessions() as session:
        db__sessions.bind_tenant(session, tenant)
        SqlAlchemySnapshotStore(session).check_frozen_valuations(body, reserve=True)
        assert session.execute(text("SELECT count(*) FROM pcaf_valuation_locks")).scalar_one() == 1
        if failure == "calculation":
            session.rollback()
        elif failure == "commit":
            session.add(
                db__models.PortfolioRow(data=body.model_dump(mode="json"), result=calculate(body))
            )

            def fail_commit(value: Session) -> None:
                raise RuntimeError("Synthetic outer commit failure")

            event.listen(session, "before_commit", fail_commit)
            with pytest.raises(RuntimeError, match="Synthetic outer commit failure"):
                session.commit()
            event.remove(session, "before_commit", fail_commit)
            session.rollback()
    with runtime.sessions() as session:
        db__sessions.bind_tenant(session, tenant)
        assert session.execute(text("SELECT count(*) FROM pcaf_portfolios")).scalar_one() == 0
        assert session.execute(text("SELECT count(*) FROM pcaf_valuation_locks")).scalar_one() == 0
