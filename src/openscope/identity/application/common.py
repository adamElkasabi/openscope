"""Existing identity common workflows; no HTTP/ORM or concrete security adapters."""

from __future__ import annotations

from typing import Any

from openscope.identity.application import commands
from openscope.identity.application.models import (
    FailureKind,
    IdentityContext,
    IdentityFailure,
)
from openscope.identity.application.ports import Cookies, Store, User
from openscope.identity.domain.policies import digest


def require_auth(deps: IdentityContext) -> None:
    """Run the existing require auth workflow in its original effect order."""
    if not deps.settings.auth_enabled:
        raise IdentityFailure(FailureKind.CONFLICT, "Workspace identity is disabled")


def current(
    deps: IdentityContext, s: Store, principal: dict[str, Any] | None, *, admin: bool = False
) -> User:
    """Run the existing current workflow in its original effect order."""
    require_auth(deps)
    if not principal:
        raise IdentityFailure(FailureKind.UNAUTHENTICATED, "Authentication required")
    user = s.user(principal["id"])
    if not user or not user.is_active or (admin and user.role != "admin"):
        raise IdentityFailure(
            FailureKind.FORBIDDEN,
            "Workspace administrator required" if admin else "Account unavailable",
        )
    s.bind_tenant(user.tenant_id)
    return user


def issue(
    deps: IdentityContext, s: Store, user: User, cookies: Cookies, *, mfa: bool = False
) -> dict[str, Any]:
    """Run the existing issue workflow in its original effect order."""
    token = deps.entropy.token_urlsafe(32)
    s.add_login(
        token_hash=digest(token),
        user_id=user.id,
        expires_at=deps.clock.time() + deps.settings.session_hours * 3600,
        mfa_authenticated=mfa,
    )
    s.commit()
    cookies.set(token, deps.settings.session_hours * 3600)
    return {**s.identity(user), "mfa_required": deps.settings.require_mfa}


def verify_password(deps: IdentityContext, user: User, body: commands.PasswordChallenge) -> None:
    """Run the existing verify password workflow in its original effect order."""
    if not deps.passwords.matches(body.current_password, user.password_hash):
        raise IdentityFailure(FailureKind.UNAUTHENTICATED, "Invalid password or second factor")
    if user.mfa_ciphertext and (not deps.security.second_factor(user, body.totp_code)):
        raise IdentityFailure(FailureKind.UNAUTHENTICATED, "Invalid password or second factor")
