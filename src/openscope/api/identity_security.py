"""Shared throttles, encrypted MFA and single-use identity actions. No network on login."""

from __future__ import annotations

import secrets
import smtplib as smtplib  # Temporary worker patch seam; delete with legacy entry in Step 13.
import time
from functools import partial
from typing import Any, cast

from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.identity_errors import identity_errors
from openscope.identity.domain.policies import (
    IdentityConfigurationError,
    action_expiry,
    action_mail,
    require_mail_configuration,
)
from openscope.identity.domain.policies import digest as digest
from openscope.infrastructure.mail import smtp
from openscope.infrastructure.persistence.sqlalchemy import identity_security as persistence
from openscope.infrastructure.persistence.sqlalchemy import outbox
from openscope.infrastructure.security import identity_secrets, totp
from openscope.infrastructure.system.settings import Settings


def cipher(settings: Settings) -> Fernet:
    """Temporary HTTP compatibility boundary for the concrete cipher adapter."""
    with identity_errors():
        return identity_secrets.cipher(settings)


def encrypt(settings: Settings, value: str) -> str:
    """Temporary HTTP compatibility boundary for the concrete encrypt adapter."""
    with identity_errors():
        return identity_secrets.encrypt(settings, value, cipher_factory=lambda _: cipher(settings))


def decrypt(settings: Settings, value: str) -> str:
    """Temporary HTTP compatibility boundary for the concrete decrypt adapter."""
    with identity_errors():
        return identity_secrets.decrypt(settings, value, cipher_factory=lambda _: cipher(settings))


def throttle(database: db.Database, key: str, *, limit: int, window: int = 600) -> bool:
    """Delegate the original atomic bucket with the live compatibility clock."""
    return persistence.throttle(database, key, limit=limit, window=window, clock=time)


def audit(session: Session, user: db.User, event: str, **details: Any) -> None:
    """Delegate tenant binding and audit insertion without committing."""
    persistence.audit(session, user, event, **details)


def second_factor(user: db.User, code: str | None, settings: Settings) -> bool:
    """Retain the transaction's mutable user and the legacy decrypt/clock seams."""
    return totp.second_factor(
        user, code, decrypt_secret=lambda value: decrypt(settings, value), clock=time
    )


def mail_ready(settings: Settings) -> None:
    cipher(settings)
    try:
        require_mail_configuration(settings)
    except IdentityConfigurationError as error:
        raise HTTPException(503, str(error)) from None


def queue_action(session: Session, user: db.User, purpose: str, settings: Settings) -> None:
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
    """Map native eligibility failures at the historical HTTP boundary."""
    with identity_errors():
        return persistence.action(session, token, purpose, clock=time)


def revoke_sessions(session: Session, user_id: str) -> None:
    """Stage native deletions without a new flush or commit."""
    persistence.revoke_sessions(session, user_id)


def supplier_mail_event(conn: Connection, row: Any, kind: str) -> None:
    """Keep the historical live worker audit seam until Step 13."""
    outbox.supplier_mail_event(conn, row, kind)


def deliver_mail(database: db.Database, settings: Settings, *, maximum: int = 50) -> dict[str, int]:
    """Compose the native worker with live historical crypto/SMTP/audit seams."""
    return outbox.deliver_mail(
        database,
        ready=lambda: mail_ready(settings),
        send=lambda row: smtp.send(
            settings,
            row["recipient"],
            row["subject"],
            body=partial(decrypt, settings, row["ciphertext"]),
        ),
        clock=time,
        handled_errors=(OSError, smtplib.SMTPException, HTTPException),
        event=lambda conn, row, kind: supplier_mail_event(conn, row, kind),
        maximum=maximum,
    )
