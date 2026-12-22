"""Concrete session lookup/throttle effects consumed by native authentication middleware."""

import time

from sqlalchemy.exc import SQLAlchemyError

from openscope.identity.domain.policies import digest
from openscope.infrastructure.persistence.sqlalchemy import (
    authentication as authentication_repository,
)
from openscope.infrastructure.persistence.sqlalchemy import identity_actions as actions
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.identity import identity
from openscope.interfaces.api.middleware.authentication import AuthenticationBindings


def middleware_bindings(database: Database) -> AuthenticationBindings:
    """Assemble the native lookup and throttle effects as late-bound callbacks."""
    return AuthenticationBindings(
        throttle=lambda key: actions.throttle(database, key, limit=30),
        load_session=lambda token, verified, state: authentication_repository.load_session(
            database,
            token,
            verified,
            state,
            digest=lambda value: digest(value),
            clock=lambda: time.time(),
            project=lambda user, session: identity(user, session),
        ),
        unavailable_errors=(SQLAlchemyError,),
    )
