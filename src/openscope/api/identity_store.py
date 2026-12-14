"""Temporary API-local identity persistence bridge; canonical persistence moves in Step 11.

Queries, tenant binding, locks and commit ownership retain their existing behavior.
This bridge implements consumed application ports, not a second identity policy.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api import identity_security as security
from openscope.api.identity_errors import identity_errors_from_security
from openscope.api.settings import Settings
from openscope.identity.application.models import IdentityConflict
from openscope.identity.application.ports import Action, Enrollment, Login, Store, User


def identity(user: db.User, session: Session) -> dict[str, Any]:
    """Project the unchanged identity payload, including its workspace lookup."""
    workspace = session.get(db.Workspace, user.tenant_id)
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "workspace_id": user.tenant_id,
        "workspace": workspace.name if workspace else "",
        "email_verified": user.email_verified,
        "mfa_enrolled": bool(user.mfa_ciphertext),
    }


class IdentityStore:
    """Delegate an existing SQLAlchemy session without implicit flush/commit changes."""

    def __init__(self, session: Session, settings: Settings) -> None:
        """Retain the live settings and transaction, including optimistic version guards."""
        self.session = session
        self.settings = settings

    def user(self, user_id: str) -> User | None:
        """Find a user by primary key."""
        return self.session.get(db.User, user_id)

    def user_by_email(self, email: str, *, lock: bool = False) -> User | None:
        """Use the original email selection and optional SELECT FOR UPDATE."""
        query = select(db.User).where(db.User.email == email)
        if lock:
            query = query.with_for_update()
        return self.session.scalar(query)

    def member(self, user_id: str, tenant_id: str) -> User | None:
        """Keep the explicit tenant predicate even when database RLS is available."""
        return self.session.scalar(
            select(db.User).where(db.User.id == user_id, db.User.tenant_id == tenant_id)
        )

    def members(self, tenant_id: str) -> list[User]:
        """List members in the existing query order."""
        return list(self.session.scalars(select(db.User).where(db.User.tenant_id == tenant_id)))

    def add_workspace(self, workspace_id: str, name: str) -> None:
        """Stage the original workspace entity."""
        self.session.add(db.Workspace(id=workspace_id, name=name))

    def add_user(
        self,
        *,
        id: str,
        email: str,
        password_hash: str,
        tenant_id: str,
        role: str,
        email_verified: bool,
        is_active: bool,
    ) -> User:
        """Stage a user with unchanged field/default interpretation."""
        user = db.User(
            id=id,
            email=email,
            password_hash=password_hash,
            tenant_id=tenant_id,
            role=role,
            email_verified=email_verified,
            is_active=is_active,
        )
        self.session.add(user)
        return user

    def identity(self, user: User) -> dict[str, Any]:
        """Project at the original point, including post-commit refresh behavior."""
        return identity(cast(db.User, user), self.session)

    def bind_tenant(self, tenant_id: str) -> None:
        """Retain transaction-local tenant isolation."""
        db.bind_tenant(self.session, tenant_id)

    def login(self, token_hash: str) -> Login | None:
        """Find an opaque hashed session."""
        return self.session.get(db.LoginSession, token_hash)

    def add_login(
        self, token_hash: str, user_id: str, expires_at: float, mfa_authenticated: bool
    ) -> None:
        """Stage the original session entity."""
        self.session.add(
            db.LoginSession(
                token_hash=token_hash,
                user_id=user_id,
                expires_at=expires_at,
                mfa_authenticated=mfa_authenticated,
            )
        )

    def delete_login(self, login: Login) -> None:
        """Stage removal without adding a commit."""
        self.session.delete(cast(db.LoginSession, login))

    def logins(self, user_id: str, now: float) -> list[Login]:
        """Use the original strict expiry comparison and query order."""
        return list(
            self.session.scalars(
                select(db.LoginSession).where(
                    db.LoginSession.user_id == user_id, db.LoginSession.expires_at > now
                )
            )
        )

    def revoke_sessions(self, user_id: str) -> None:
        """Stage all existing user session deletions."""
        security.revoke_sessions(self.session, user_id)

    def enrollment(self, user_id: str) -> Enrollment | None:
        """Find a pending enrollment."""
        return self.session.get(db.MFAEnrollment, user_id)

    def add_enrollment(self, user_id: str, ciphertext: str, expires_at: float) -> None:
        """Stage the original pending enrollment entity."""
        self.session.add(
            db.MFAEnrollment(user_id=user_id, ciphertext=ciphertext, expires_at=expires_at)
        )

    def delete_enrollment(self, enrollment: Enrollment) -> None:
        """Stage removal, allowing the caller to retain its explicit flush."""
        self.session.delete(cast(db.MFAEnrollment, enrollment))

    def action(self, token: str, purpose: str) -> tuple[Action, User]:
        """Retain row locking and existing eligibility/error precedence."""
        with identity_errors_from_security():
            return security.action(self.session, token, purpose)

    def queue_action(self, user: User, purpose: str) -> None:
        """Keep encrypted outbox insertion in this same transaction."""
        with identity_errors_from_security():
            security.queue_action(self.session, cast(db.User, user), purpose, self.settings)

    def audit(self, user: User, event: str, **details: str | bool) -> None:
        """Keep tenant binding and security event insertion unchanged."""
        security.audit(self.session, cast(db.User, user), event, **details)

    def events(self) -> list[dict[str, Any]]:
        """Preserve event projection, descending order and 200-row limit."""
        return [
            {
                "actor_id": row.actor_id,
                "event": row.event,
                "occurred_at": row.occurred_at.isoformat(),
                "details": row.details,
            }
            for row in self.session.scalars(
                select(db.SecurityEvent).order_by(db.SecurityEvent.id.desc()).limit(200)
            )
        ]

    def flush(self) -> None:
        """Flush the existing transaction."""
        self.session.flush()

    def commit(self) -> None:
        """Commit the existing transaction."""
        self.session.commit()

    def rollback(self) -> None:
        """Roll back the existing transaction."""
        self.session.rollback()

    @contextmanager
    def conflicts(self) -> Iterator[None]:
        """Translate uniqueness failures only where the original workflow caught them."""
        try:
            yield
        except IntegrityError:
            raise IdentityConflict() from None


class IdentityStores:
    """Open the original session scopes with no additional automatic commit."""

    def __init__(self, database: db.Database, settings: Settings) -> None:
        """Retain the existing session factory and live settings."""
        self.database = database
        self.settings = settings

    @contextmanager
    def open(self) -> Iterator[Store]:
        """Close/roll back uncommitted effects through the existing Session context."""
        with self.database.sessions() as session:
            yield IdentityStore(session, self.settings)
