"""Session-scoped identity stores over the consumed native repository.

Queries, tenant binding, locks and commit ownership retain their existing behavior.
These adapters implement consumed application ports, not a second identity policy.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import cast

from sqlalchemy.orm import Session

import openscope.infrastructure.persistence.sqlalchemy.database as db__database
import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope.identity.application.ports import Action, Store, User
from openscope.infrastructure.persistence.sqlalchemy import identity_actions as actions
from openscope.infrastructure.persistence.sqlalchemy import identity_security as security
from openscope.infrastructure.persistence.sqlalchemy.identity import IdentityRepository
from openscope.infrastructure.persistence.sqlalchemy.identity import identity as identity
from openscope.infrastructure.system.settings import Settings


class IdentityStore(IdentityRepository):
    """Delegate an existing SQLAlchemy session without implicit flush/commit changes."""

    def __init__(self, session: Session, settings: Settings) -> None:
        """Retain the live settings and transaction, including optimistic version guards."""
        super().__init__(session)
        self.settings = settings

    def revoke_sessions(self, user_id: str) -> None:
        """Stage all existing user session deletions."""
        security.revoke_sessions(self.session, user_id)

    def action(self, token: str, purpose: str) -> tuple[Action, User]:
        """Retain row locking and existing eligibility/error precedence."""
        return actions.action(self.session, token, purpose)

    def queue_action(self, user: User, purpose: str) -> None:
        """Keep encrypted outbox insertion in this same transaction."""
        actions.queue_action(self.session, cast(db__models.User, user), purpose, self.settings)

    def audit(self, user: User, event: str, **details: str | bool) -> None:
        """Keep tenant binding and security event insertion unchanged."""
        security.audit(self.session, cast(db__models.User, user), event, **details)


class IdentityStores:
    """Open the original session scopes with no additional automatic commit."""

    def __init__(self, database: db__database.Database, settings: Settings) -> None:
        """Retain the existing session factory and live settings."""
        self.database = database
        self.settings = settings

    @contextmanager
    def open(self) -> Iterator[Store]:
        """Close/roll back uncommitted effects through the existing Session context."""
        with self.database.sessions() as session:
            yield IdentityStore(session, self.settings)
