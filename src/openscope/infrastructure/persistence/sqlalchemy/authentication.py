"""Authentication session lookup and projection at the original read-only session boundary."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database


class IdentityState(Protocol):
    """Structural output fields consumed by this adapter; no HTTP dependency is needed."""

    tenant_id: str
    user: dict[str, Any] | None
    mfa_authenticated: bool


def load_session(
    database: Database,
    token: str,
    require_verified_email: Callable[[], bool],
    state: IdentityState,
    *,
    digest: Callable[[str], str],
    clock: Callable[[], float],
    project: Callable[[db.User, Session], dict[str, Any]],
) -> None:
    """Keep digest/read/expiry/user/projection/state order inside the original session scope."""
    with database.sessions() as s:
        login = s.get(db.LoginSession, digest(token))
        if login and login.expires_at > clock():
            user = s.get(db.User, login.user_id)
            if user and user.is_active and (user.email_verified or not require_verified_email()):
                state.user = project(user, s)
                state.tenant_id = user.tenant_id
                state.mfa_authenticated = login.mfa_authenticated
