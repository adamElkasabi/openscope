"""Existing identity rules without HTTP, ORM, concrete crypto, settings or network I/O.

Callers retain transaction boundaries and mutation. Time and TOTP are supplied via
consumer-owned ports; SHA-256 token identities and constant-time comparisons retain
the original standard-library operations. Password KDFs are not implemented here.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence
from urllib.parse import urlparse

from openscope.identity.domain.models import ActionMail, RateWindow
from openscope.identity.domain.ports import Clock, MailConfiguration, TotpCodes


class IdentityConfigurationError(ValueError):
    """An existing identity-mail configuration requirement was not satisfied."""


def digest(value: str) -> str:
    """Hash opaque token/rate/recovery identities with the existing UTF-8 SHA-256 rule."""
    return hashlib.sha256(value.encode()).hexdigest()


def normalize_email(value: str) -> str:
    """Retain current normalization and syntax checks; transport owns length bounds."""
    value = value.strip().lower()
    if "@" not in value or "." not in value.rsplit("@", 1)[-1] or any(c.isspace() for c in value):
        raise ValueError("A valid email address is required")
    return value


def rate_window(key: str, *, now: float, window: int = 600) -> RateWindow:
    """Prepare the original bucket, retention and opportunistic cleanup decision."""
    return RateWindow(
        key=digest(f"{key}:{int(now // window)}"),
        expires_at=now + window * 2,
        cleanup_due=int(now) % 17 == 0,
    )


def matching_totp_step(code: str, last_step: int, *, clock: Clock, totp: TotpCodes) -> int | None:
    """Choose the first unused matching step in the existing previous/current/next order.

    The caller normalizes the supplied code and constructs/decrypts the authenticator
    only for a six-digit candidate. This policy does not consume or persist a step.
    """
    now_step = int(clock.time() // 30)
    for step in (now_step - 1, now_step, now_step + 1):
        if step > last_step and hmac.compare_digest(totp.at(step * 30), code):
            return step
    return None


def consume_recovery_code(user_id: str, code: str, hashes: Sequence[str]) -> list[str] | None:
    """Return remaining hashes on a match, removing duplicates exactly as before.

    None means no match; an empty list is a successful final-code consumption. The
    caller must distinguish them and persist the returned list in its transaction.
    """
    hashed = digest(f"recovery:{user_id}:{code.lower()}")
    for stored in hashes:
        if hmac.compare_digest(hashed, stored):
            return [value for value in hashes if value != stored]
    return None


def action_expiry(purpose: str, *, clock: Clock) -> float:
    """Keep verification/activation at one day and all other action purposes at 15 minutes."""
    return clock.time() + (86400 if purpose in {"verify", "activate"} else 900)


def action_unavailable(
    stored_purpose: str,
    requested_purpose: str,
    used_at: float | None,
    expires_at: float,
    *,
    clock: Clock,
) -> bool:
    """Retain purpose/use/expiry order, truthiness of used_at and inclusive expiry."""
    return stored_purpose != requested_purpose or bool(used_at) or expires_at <= clock.time()


def require_mail_configuration(configuration: MailConfiguration) -> None:
    """Enforce existing public URL and sender/host checks, after caller's key check."""
    url = urlparse(configuration.public_url or "")
    if url.scheme != "https" or not url.netloc or url.username or url.password:
        raise IdentityConfigurationError(
            "An HTTPS OPENSCOPE_PUBLIC_URL is required for identity email"
        )
    if not configuration.smtp_host or not configuration.mail_from:
        raise IdentityConfigurationError("Identity email delivery is not configured")


def action_mail(public_url: str, purpose: str, token: str) -> ActionMail:
    """Build existing subject/body and fragment-token link; do not deliver or encrypt it."""
    link = f"{public_url.rstrip('/')}/recover#action={purpose}&token={token}"
    subject = {
        "verify": "Verify your OpenScope email",
        "reset": "Reset your OpenScope password",
        "activate": "Activate your OpenScope workspace account",
    }[purpose]
    body = (
        f"{subject}\n\n{link}\n\nThis single-use link expires. If you did not request "
        "this action, ignore this message. Never share the link."
    )
    return ActionMail(subject, body)
