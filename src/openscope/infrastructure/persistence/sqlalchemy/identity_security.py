"""Atomic identity persistence with explicit clocks, never HTTP/configuration."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, cast

from sqlalchemy import Table, delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from openscope.identity.application.models import FailureKind, IdentityFailure
from openscope.identity.domain.policies import action_unavailable, digest, rate_window
from openscope.identity.domain.ports import Clock
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant


def throttle(database: Database, key: str, *, limit: int, window: int = 600, clock: Clock) -> bool:
    """Atomic DB fixed-window counter, shared by processes/instances using the same DB.

    Two independent buckets (IP and account) are applied to authentication. Caller fails
    closed on DB failure. No raw IP or email is stored. Gateway limits still required.
    """
    now = clock.time()
    bucket = rate_window(key, now=now, window=window)
    table = cast(Table, db.RateBucket.__table__)
    insert = pg_insert if database.engine.dialect.name == "postgresql" else sqlite_insert
    statement: Any = insert(table).values(key=bucket.key, count=1, expires_at=bucket.expires_at)
    statement = statement.on_conflict_do_update(
        index_elements=[table.c.key], set_={"count": table.c.count + 1}
    ).returning(table.c.count)
    with database.engine.begin() as connection:
        count = connection.execute(statement).scalar_one()
        if bucket.cleanup_due:
            connection.execute(delete(table).where(table.c.expires_at < now))
    return bool(count <= limit)


def audit(session: Session, user: db.User, event: str, **details: Any) -> None:  # noqa: ANN401 - preserve arbitrary JSON audit detail values.
    """Bind the tenant before staging the unchanged audit entity."""
    bind_tenant(session, user.tenant_id)
    session.add(
        db.SecurityEvent(tenant_id=user.tenant_id, actor_id=user.id, event=event, details=details)
    )


def action(
    session: Session, token: str, purpose: str, *, clock: Clock
) -> tuple[db.ActionToken, db.User]:
    """Lock and resolve an eligible action/user with the original error precedence."""
    row = session.scalar(
        select(db.ActionToken).where(db.ActionToken.token_hash == digest(token)).with_for_update()
    )
    if not row or action_unavailable(
        row.purpose, purpose, row.used_at, row.expires_at, clock=clock
    ):
        raise IdentityFailure(FailureKind.INVALID, "Action link expired or unavailable")
    user = session.get(db.User, row.user_id)
    if not user or not user.is_active:
        raise IdentityFailure(FailureKind.INVALID, "Action link expired or unavailable")
    return row, user


def revoke_sessions(session: Session, user_id: str) -> None:
    """Stage all user session deletions without implicit commit."""
    for row in session.scalars(select(db.LoginSession).where(db.LoginSession.user_id == user_id)):
        session.delete(row)


def unused_actions(session: Session, user_id: str, purpose: str) -> Iterable[db.ActionToken]:
    """Read unconsumed actions before replacement, with no flush/commit added."""
    return session.scalars(
        select(db.ActionToken).where(
            db.ActionToken.user_id == user_id,
            db.ActionToken.purpose == purpose,
            db.ActionToken.used_at.is_(None),
        )
    )


def add_action(
    session: Session, *, token_hash: str, user_id: str, purpose: str, expires_at: float
) -> None:
    """Stage the existing action row at the caller's original insertion point."""
    session.add(
        db.ActionToken(
            token_hash=token_hash,
            user_id=user_id,
            purpose=purpose,
            expires_at=expires_at,
            used_at=None,
        )
    )


def add_mail(
    session: Session, *, recipient: str, subject: str, ciphertext: str, expires_at: float
) -> None:
    """Stage encrypted action mail in the same uncommitted transaction."""
    session.add(
        db.MailOutbox(
            recipient=recipient,
            subject=subject,
            ciphertext=ciphertext,
            expires_at=expires_at,
            claimed_until=0,
            attempts=0,
            delivered_at=None,
        )
    )
