"""Shared throttles, encrypted MFA and single-use identity actions. No network on login."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage
from typing import Any, cast
from urllib.parse import urlparse

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import Table, delete, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.settings import Settings


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def cipher(settings: Settings) -> Fernet:
    if not settings.security_key:
        raise HTTPException(503, "Identity encryption key is not configured")
    try:
        return Fernet(settings.security_key.encode())
    except (ValueError, TypeError):
        raise HTTPException(503, "Identity encryption key is invalid") from None


def encrypt(settings: Settings, value: str) -> str:
    return cipher(settings).encrypt(value.encode()).decode()


def decrypt(settings: Settings, value: str) -> str:
    try:
        return cipher(settings).decrypt(value.encode()).decode()
    except InvalidToken:
        raise HTTPException(503, "Identity secret cannot be decrypted") from None


def throttle(database: db.Database, key: str, *, limit: int, window: int = 600) -> bool:
    """Atomic DB fixed-window counter, shared by processes/instances using the same DB.

    Two independent buckets (IP and account) are applied to authentication. Caller fails
    closed on DB failure. No raw IP or email is stored. Gateway limits still required.
    """
    now = time.time()
    bucket = digest(f"{key}:{int(now // window)}")
    table = cast(Table, db.RateBucket.__table__)
    insert = pg_insert if database.engine.dialect.name == "postgresql" else sqlite_insert
    statement: Any = insert(table).values(key=bucket, count=1, expires_at=now + window * 2)
    statement = statement.on_conflict_do_update(
        index_elements=[table.c.key], set_={"count": table.c.count + 1}
    ).returning(table.c.count)
    with database.engine.begin() as connection:
        count = connection.execute(statement).scalar_one()
        if int(now) % 17 == 0:
            connection.execute(delete(table).where(table.c.expires_at < now))
    return bool(count <= limit)


def audit(session: Session, user: db.User, event: str, **details: Any) -> None:
    db.bind_tenant(session, user.tenant_id)
    session.add(
        db.SecurityEvent(tenant_id=user.tenant_id, actor_id=user.id, event=event, details=details)
    )


def second_factor(user: db.User, code: str | None, settings: Settings) -> bool:
    """Consume one TOTP time step or one recovery code. User version guards races."""
    if not user.mfa_ciphertext or not code:
        return False
    code = code.strip().replace(" ", "")
    secret = decrypt(settings, user.mfa_ciphertext)
    if len(code) == 6 and code.isdigit():
        totp = pyotp.TOTP(secret)
        now_step = int(time.time() // 30)
        for step in (now_step - 1, now_step, now_step + 1):
            if step > user.mfa_last_step and hmac.compare_digest(totp.at(step * 30), code):
                user.mfa_last_step = step
                return True
    hashed = digest(f"recovery:{user.id}:{code.lower()}")
    for stored in user.recovery_hashes:
        if hmac.compare_digest(hashed, stored):
            user.recovery_hashes = [x for x in user.recovery_hashes if x != stored]
            return True
    return False


def mail_ready(settings: Settings) -> None:
    cipher(settings)
    url = urlparse(settings.public_url or "")
    if url.scheme != "https" or not url.netloc or url.username or url.password:
        raise HTTPException(503, "An HTTPS OPENSCOPE_PUBLIC_URL is required for identity email")
    if not settings.smtp_host or not settings.mail_from:
        raise HTTPException(503, "Identity email delivery is not configured")


def queue_action(session: Session, user: db.User, purpose: str, settings: Settings) -> None:
    mail_ready(settings)
    token = secrets.token_urlsafe(32)
    expires = time.time() + (86400 if purpose in {"verify", "activate"} else 900)
    # Invalidate previous actions of this kind before issuing another one.
    for old in session.scalars(
        select(db.ActionToken).where(
            db.ActionToken.user_id == user.id,
            db.ActionToken.purpose == purpose,
            db.ActionToken.used_at.is_(None),
        )
    ):
        old.used_at = time.time()
    session.add(
        db.ActionToken(
            token_hash=digest(token),
            user_id=user.id,
            purpose=purpose,
            expires_at=expires,
            used_at=None,
        )
    )
    link = f"{settings.public_url.rstrip('/')}/recover#action={purpose}&token={token}"  # type: ignore[union-attr]
    subject = {
        "verify": "Verify your OpenScope email",
        "reset": "Reset your OpenScope password",
        "activate": "Activate your OpenScope workspace account",
    }[purpose]
    body = (
        f"{subject}\n\n{link}\n\nThis single-use link expires. If you did not request "
        "this action, ignore this message. Never share the link."
    )
    session.add(
        db.MailOutbox(
            recipient=user.email,
            subject=subject,
            ciphertext=encrypt(settings, body),
            expires_at=expires,
            claimed_until=0,
            attempts=0,
            delivered_at=None,
        )
    )


def action(session: Session, token: str, purpose: str) -> tuple[db.ActionToken, db.User]:
    row = session.scalar(
        select(db.ActionToken).where(db.ActionToken.token_hash == digest(token)).with_for_update()
    )
    if not row or row.purpose != purpose or row.used_at or row.expires_at <= time.time():
        raise HTTPException(400, "Action link expired or unavailable")
    user = session.get(db.User, row.user_id)
    if not user or not user.is_active:
        raise HTTPException(400, "Action link expired or unavailable")
    return row, user


def revoke_sessions(session: Session, user_id: str) -> None:
    for row in session.scalars(select(db.LoginSession).where(db.LoginSession.user_id == user_id)):
        session.delete(row)


def supplier_mail_event(conn: Connection, row: Any, kind: str) -> None:
    if not row["supplier_tenant_id"] or row["supplier_request_id"] is None:
        return
    if conn.dialect.name == "postgresql":
        conn.execute(
            text("SELECT set_config('openscope.tenant_id', :tenant, true)"),
            {"tenant": row["supplier_tenant_id"]},
        )
    conn.execute(
        cast(Table, db.SupplierEvent.__table__)
        .insert()
        .values(
            tenant_id=row["supplier_tenant_id"],
            request_id=row["supplier_request_id"],
            kind=kind,
            actor="mail-worker",
            data={"mail_id": row["id"], "attempt": row["attempts"]},
        )
    )


def deliver_mail(database: db.Database, settings: Settings, *, maximum: int = 50) -> dict[str, int]:
    """Outbox worker; CAS leases avoid parallel delivery. SMTP may be at-least-once.

    Never logs recipient, password, secret, body or token. On success erase the body.
    Stale/expired mail is not delivered. Failures release for a later explicit retry.
    """
    mail_ready(settings)
    sent = failed = 0
    table = cast(Table, db.MailOutbox.__table__)
    with database.engine.begin() as conn:
        ids = list(
            conn.execute(
                select(table.c.id)
                .where(
                    table.c.delivered_at.is_(None),
                    table.c.expires_at > time.time(),
                    table.c.claimed_until < time.time(),
                    table.c.attempts < 5,
                )
                .order_by(table.c.id)
                .limit(maximum)
            ).scalars()
        )
    for row_id in ids:
        with database.engine.begin() as conn:
            claimed = conn.execute(
                update(table)
                .where(
                    table.c.id == row_id,
                    table.c.claimed_until < time.time(),
                    table.c.delivered_at.is_(None),
                    table.c.expires_at > time.time(),
                    table.c.attempts < 5,
                )
                .values(claimed_until=time.time() + 120, attempts=table.c.attempts + 1)
            ).rowcount
            row = conn.execute(select(table).where(table.c.id == row_id)).mappings().one()
        if not claimed:
            continue
        try:
            message = EmailMessage()
            message["From"], message["To"], message["Subject"] = (
                settings.mail_from,
                row["recipient"],
                row["subject"],
            )
            message.set_content(decrypt(settings, row["ciphertext"]))
            with smtplib.SMTP(settings.smtp_host or "", settings.smtp_port, timeout=30) as smtp:
                if settings.smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password or "")
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException, HTTPException):
            failed += 1
            with database.engine.begin() as conn:
                conn.execute(
                    update(table).where(table.c.id == row_id).values(claimed_until=time.time() + 60)
                )
                supplier_mail_event(conn, row, "invitation.delivery_failed")
        else:
            sent += 1
            with database.engine.begin() as conn:
                conn.execute(
                    update(table)
                    .where(table.c.id == row_id)
                    .values(delivered_at=time.time(), ciphertext="", claimed_until=0)
                )
                supplier_mail_event(conn, row, "invitation.delivered")
    with database.engine.begin() as conn:
        conn.execute(update(table).where(table.c.expires_at <= time.time()).values(ciphertext=""))
    return {"sent": sent, "failed": failed}
