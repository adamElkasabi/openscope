from __future__ import annotations

import secrets
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy.rls import (
    install,
    verify_runtime,
)
from tests.support.builders.postgres_isolation.constants import OWNER
from tests.support.contracts.types import PostgresSetup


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
