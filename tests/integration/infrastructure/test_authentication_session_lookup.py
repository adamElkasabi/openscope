"""Real SQLite authentication lookup preserves read-only, unbound session behavior."""

from dataclasses import dataclass
from typing import Any

import pytest
from sqlalchemy import event

from openscope.infrastructure.persistence.sqlalchemy import models
from openscope.infrastructure.persistence.sqlalchemy.authentication import load_session
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.identity import identity


@dataclass
class State:
    tenant_id: str = "legacy"
    user: dict[str, Any] | None = None
    mfa_authenticated: bool = False


@pytest.mark.parametrize(
    "mode",
    ["valid", "expired", "equality", "inactive", "unverified", "allow-unverified", "missing"],
)
def test_native_session_lookup_preserves_reads_and_callback_short_circuits(mode: str) -> None:
    database = Database("sqlite://")
    try:
        with database.sessions() as session:
            session.add(models.Workspace(id="native", name="Native workspace"))
            session.flush()
            session.add(
                models.User(
                    id="native-user",
                    tenant_id="native",
                    email="synthetic@example.test",
                    password_hash="synthetic",
                    role="member",
                    email_verified=mode not in {"unverified", "allow-unverified"},
                    is_active=mode != "inactive",
                )
            )
            session.flush()
            if mode != "missing":
                session.add(
                    models.LoginSession(
                        token_hash="synthetic-hash",
                        user_id="native-user",
                        expires_at=1000
                        if mode == "equality"
                        else 999
                        if mode == "expired"
                        else 1001,
                        mfa_authenticated=True,
                    )
                )
            session.commit()
        statements: list[str] = []
        events: list[str] = []
        event.listen(
            database.engine,
            "before_cursor_execute",
            lambda c, cu, sql, p, ctx, many: statements.append(sql),
        )
        event.listen(database.engine, "commit", lambda c: events.append("commit"))

        def digest(token: str) -> str:
            events.append("digest")
            return "synthetic-hash"

        def clock() -> float:
            events.append("clock")
            return 1000

        def verified() -> bool:
            events.append("verified")
            return mode != "allow-unverified"

        def project(user: models.User, session: Any) -> dict[str, Any]:
            events.append("project")
            return identity(user, session)

        state = State()
        load_session(
            database,
            "synthetic-token",
            verified,
            state,
            digest=digest,
            clock=clock,
            project=project,
        )
        success = mode in {"valid", "allow-unverified"}
        assert (state.user is not None) is success
        assert state.tenant_id == ("native" if success else "legacy")
        assert state.mfa_authenticated is success
        assert "commit" not in events
        assert events[:1] == ["digest"]
        assert ("clock" in events) is (mode != "missing")
        assert ("verified" in events) is (mode in {"unverified", "allow-unverified"})
        assert ("project" in events) is success
        assert len(statements) == (
            3 if success else 1 if mode in {"missing", "expired", "equality"} else 2
        )
        assert all(s.lstrip().startswith("SELECT") for s in statements)
    finally:
        database.engine.dispose()
