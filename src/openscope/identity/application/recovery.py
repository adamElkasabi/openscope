"""Existing identity recovery workflows; no HTTP/ORM or concrete security adapters."""

from __future__ import annotations

from openscope.identity.application import commands
from openscope.identity.application.common import require_auth
from openscope.identity.application.models import (
    FailureKind,
    IdentityContext,
    IdentityFailure,
)


def recovery_request(deps: IdentityContext, body: commands.Email) -> dict[str, str]:
    """Run the existing recovery request workflow in its original effect order."""
    require_auth(deps)
    deps.security.mail_ready()
    with deps.stores.open() as s:
        user = s.user_by_email(body.email)
        if user and user.email_verified and user.is_active:
            s.queue_action(user, "reset")
            s.audit(user, "password.recovery_requested")
            s.commit()
    return {"status": "If the account is eligible, an email will be sent"}


def verification_request(deps: IdentityContext, body: commands.Email) -> dict[str, str]:
    """Run the existing verification request workflow in its original effect order."""
    require_auth(deps)
    deps.security.mail_ready()
    with deps.stores.open() as s:
        user = s.user_by_email(body.email)
        if user and (not user.email_verified) and user.is_active:
            s.queue_action(user, "verify")
            s.commit()
    return {"status": "If the account is eligible, an email will be sent"}


def verification_complete(deps: IdentityContext, body: commands.Token) -> dict[str, str]:
    """Run the existing verification complete workflow in its original effect order."""
    require_auth(deps)
    with deps.stores.open() as s:
        row, user = s.action(body.token, "verify")
        user.email_verified, row.used_at = (True, deps.clock.time())
        s.audit(user, "email.verified")
        s.commit()
        return {"status": "Email verified. Sign in to continue."}


def set_password_with_token(
    deps: IdentityContext, body: commands.Reset, purpose: str
) -> dict[str, str]:
    """Run the existing set password with token workflow in its original effect order."""
    require_auth(deps)
    with deps.stores.open() as s:
        row, user = s.action(body.token, purpose)
        if user.mfa_ciphertext and (not deps.security.second_factor(user, body.totp_code)):
            raise IdentityFailure(
                FailureKind.UNAUTHENTICATED, "A valid authenticator or recovery code is required"
            )
        user.password_hash, row.used_at = (
            deps.passwords.hash(body.new_password),
            deps.clock.time(),
        )
        if purpose == "activate":
            user.email_verified = True
        s.revoke_sessions(user.id)
        s.audit(user, "password.reset" if purpose == "reset" else "member.activated")
        s.commit()
        return {"status": "Password set. Sign in to continue."}


def recovery_complete(deps: IdentityContext, body: commands.Reset) -> dict[str, str]:
    """Run the existing recovery complete workflow in its original effect order."""
    return set_password_with_token(deps, body, "reset")


def activate(deps: IdentityContext, body: commands.Reset) -> dict[str, str]:
    """Run the existing activate workflow in its original effect order."""
    return set_password_with_token(deps, body, "activate")
