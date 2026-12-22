"""Existing identity enrollment workflows; no HTTP/ORM or concrete security adapters."""

from __future__ import annotations

from typing import Any

from openscope.identity.application import commands
from openscope.identity.application.common import current, issue, verify_password
from openscope.identity.application.models import (
    FailureKind,
    IdentityContext,
    IdentityFailure,
)
from openscope.identity.application.ports import Cookies
from openscope.identity.domain.policies import digest


def mfa_setup(
    deps: IdentityContext, body: commands.PasswordChallenge, principal: dict[str, Any] | None
) -> dict[str, str]:
    """Run the existing mfa setup workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal)
        verify_password(deps, user, body)
        if user.mfa_ciphertext:
            raise IdentityFailure(FailureKind.CONFLICT, "MFA is already enrolled")
        secret = deps.security.new_secret()
        enrollment = s.enrollment(user.id)
        if enrollment:
            s.delete_enrollment(enrollment)
            s.flush()
        s.add_enrollment(
            user_id=user.id,
            ciphertext=deps.security.encrypt(secret),
            expires_at=deps.clock.time() + 300,
        )
        s.audit(user, "mfa.setup_started")
        s.commit()
        return {"secret": secret, "uri": deps.security.provisioning_uri(secret, user.email)}


def mfa_confirm(
    deps: IdentityContext, body: commands.Code, principal: dict[str, Any] | None, cookies: Cookies
) -> dict[str, Any]:
    """Run the existing mfa confirm workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal)
        enrollment = s.enrollment(user.id)
        if not enrollment or enrollment.expires_at <= deps.clock.time() or user.mfa_ciphertext:
            raise IdentityFailure(FailureKind.INVALID, "MFA setup expired or unavailable")
        user.mfa_ciphertext = enrollment.ciphertext
        user.mfa_last_step = -1
        if not deps.security.second_factor(user, body.code):
            raise IdentityFailure(FailureKind.UNAUTHENTICATED, "Invalid authenticator code")
        codes = [deps.entropy.token_hex(6) for _ in range(10)]
        user.recovery_hashes = [digest(f"recovery:{user.id}:{code}") for code in codes]
        s.delete_enrollment(enrollment)
        s.revoke_sessions(user.id)
        s.audit(user, "mfa.enrolled")
        result = issue(deps, s, user, cookies, mfa=True)
        return {"user": result, "recovery_codes": codes}


def mfa_disable(
    deps: IdentityContext,
    body: commands.PasswordChallenge,
    principal: dict[str, Any] | None,
    cookies: Cookies,
) -> dict[str, Any]:
    """Run the existing mfa disable workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal)
        verify_password(deps, user, body)
        user.mfa_ciphertext = None
        user.mfa_last_step = -1
        user.recovery_hashes = []
        s.revoke_sessions(user.id)
        s.audit(user, "mfa.disabled")
        return issue(deps, s, user, cookies)


def change_password(
    deps: IdentityContext,
    body: commands.PasswordChange,
    principal: dict[str, Any] | None,
    cookies: Cookies,
) -> dict[str, Any]:
    """Run the existing change password workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal)
        verify_password(deps, user, body)
        user.password_hash = deps.passwords.hash(body.new_password)
        s.revoke_sessions(user.id)
        s.audit(user, "password.changed")
        return issue(deps, s, user, cookies, mfa=bool(user.mfa_ciphertext))
