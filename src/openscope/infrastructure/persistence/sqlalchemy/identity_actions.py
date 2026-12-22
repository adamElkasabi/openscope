"""Identity action/outbox effects over the caller transaction; no HTTP or automatic commits."""

from __future__ import annotations

import secrets
import time
from typing import cast

from sqlalchemy.orm import Session

from openscope.identity.domain.policies import action_expiry, action_mail
from openscope.identity.domain.policies import digest as digest
from openscope.infrastructure.persistence.sqlalchemy import identity_security as persistence
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.security.identity_effects import encrypt, mail_ready
from openscope.infrastructure.system.settings import Settings


def throttle(database: Database, key: str, *, limit: int, window: int = 600) -> bool:
    """Delegate the original atomic bucket with the live compatibility clock."""
    return persistence.throttle(database, key, limit=limit, window=window, clock=time)


def queue_action(session: Session, user: db.User, purpose: str, settings: Settings) -> None:
    """Invalidate prior actions then stage a replacement and encrypted outbox row."""
    mail_ready(settings)
    token = secrets.token_urlsafe(32)
    expires = action_expiry(purpose, clock=time)
    # Invalidate previous actions of this kind before issuing another one.
    for old in persistence.unused_actions(session, user.id, purpose):
        old.used_at = time.time()
    persistence.add_action(
        session, token_hash=digest(token), user_id=user.id, purpose=purpose, expires_at=expires
    )
    message = action_mail(cast(str, settings.public_url), purpose, token)
    persistence.add_mail(
        session,
        recipient=user.email,
        subject=message.subject,
        ciphertext=encrypt(settings, message.body),
        expires_at=expires,
    )


def action(session: Session, token: str, purpose: str) -> tuple[db.ActionToken, db.User]:
    """Resolve a locked eligible action/user with native failure and unchanged clock."""
    return persistence.action(session, token, purpose, clock=time)
