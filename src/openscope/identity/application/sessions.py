"""Existing identity sessions workflows; no HTTP/ORM or concrete security adapters."""

from __future__ import annotations

from typing import Any

from openscope.identity.application import commands
from openscope.identity.application.common import current, issue, require_auth
from openscope.identity.application.models import (
    FailureKind,
    IdentityContext,
    IdentityFailure,
)
from openscope.identity.application.ports import Cookies
from openscope.identity.domain.policies import digest


def login(
    deps: IdentityContext, body: commands.Credentials, cookies: Cookies, previous_token: str | None
) -> dict[str, Any]:
    """Run the existing login workflow in its original effect order."""
    require_auth(deps)
    if not deps.security.throttle(f"login-account:{body.email}", limit=8):
        raise IdentityFailure(
            FailureKind.THROTTLED, "Too many authentication attempts", retry_after=600
        )
    with deps.stores.open() as s:
        user = s.user_by_email(body.email, lock=True)
        valid = deps.passwords.matches(
            body.password, user.password_hash if user else deps.passwords.dummy_hash
        )
        if not user or not valid or (not user.is_active):
            raise IdentityFailure(
                FailureKind.UNAUTHENTICATED, "Invalid credentials or second factor"
            )
        if deps.settings.require_verified_email and (not user.email_verified):
            raise IdentityFailure(
                FailureKind.UNAUTHENTICATED, "Invalid credentials or second factor"
            )
        mfa = False
        if user.mfa_ciphertext:
            mfa = deps.security.second_factor(user, body.totp_code)
            if not mfa:
                raise IdentityFailure(
                    FailureKind.UNAUTHENTICATED, "Invalid credentials or second factor"
                )
        if user.password_hash.startswith("scrypt$"):
            user.password_hash = deps.passwords.hash(body.password)
        old = previous_token
        previous = s.login(digest(old)) if old else None
        if previous:
            s.delete_login(previous)
        s.audit(user, "session.login", mfa=mfa)
        return issue(deps, s, user, cookies, mfa=mfa)


def logout(deps: IdentityContext, token: str | None, cookies: Cookies) -> None:
    """Run the existing logout workflow in its original effect order."""
    if token:
        with deps.stores.open() as s:
            row = s.login(digest(token))
            if row:
                s.delete_login(row)
                s.commit()
    cookies.delete()


def sessions(
    deps: IdentityContext, principal: dict[str, Any] | None, token: str
) -> list[dict[str, Any]]:
    """Run the existing sessions workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal)
        return [
            {
                "expires_at": row.expires_at,
                "current": row.token_hash == digest(token),
                "mfa_authenticated": row.mfa_authenticated,
            }
            for row in s.logins(user.id, deps.clock.time())
        ]


def revoke_all(deps: IdentityContext, principal: dict[str, Any] | None, cookies: Cookies) -> None:
    """Run the existing revoke all workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal)
        s.revoke_sessions(user.id)
        s.audit(user, "session.revoked_all")
        s.commit()
    cookies.delete()


def events(deps: IdentityContext, principal: dict[str, Any] | None) -> list[dict[str, Any]]:
    """List existing visible security events after the original administrator check."""
    with deps.stores.open() as s:
        current(deps, s, principal, admin=True)
        return s.events()
