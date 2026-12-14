"""Existing identity provisioning workflows; no HTTP/ORM or concrete security adapters."""

from __future__ import annotations

from typing import Any

from openscope.identity.application import commands
from openscope.identity.application.common import current, issue, require_auth
from openscope.identity.application.models import (
    FailureKind,
    IdentityConflict,
    IdentityContext,
    IdentityFailure,
)
from openscope.identity.application.ports import Cookies


def register(
    deps: IdentityContext, body: commands.Registration, cookies: Cookies
) -> dict[str, Any]:
    """Run the existing register workflow in its original effect order."""
    require_auth(deps)
    if not deps.settings.registration_enabled:
        raise IdentityFailure(
            FailureKind.FORBIDDEN, "Workspace registration is disabled; contact your administrator"
        )
    if deps.settings.require_verified_email:
        deps.security.mail_ready()
    with deps.stores.open() as s:
        workspace_id = deps.entropy.token_hex(16)
        s.add_workspace(workspace_id, body.workspace)
        s.flush()
        user = s.add_user(
            id=deps.entropy.token_hex(16),
            email=body.email,
            password_hash=deps.passwords.hash(body.password),
            tenant_id=workspace_id,
            role="admin",
            email_verified=False,
            is_active=True,
        )
        try:
            with s.conflicts():
                s.flush()
        except IdentityConflict:
            s.rollback()
            raise IdentityFailure(FailureKind.CONFLICT, "Account cannot be registered") from None
        s.audit(user, "workspace.registered")
        if deps.settings.require_verified_email:
            s.queue_action(user, "verify")
            s.commit()
            return {"verification_required": True}
        return issue(deps, s, user, cookies)


def members(deps: IdentityContext, principal: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Run the existing members workflow in its original effect order."""
    with deps.stores.open() as s:
        user = current(deps, s, principal, admin=True)
        return [{**s.identity(u), "is_active": u.is_active} for u in s.members(user.tenant_id)]


def add_member(
    deps: IdentityContext, body: commands.Member, principal: dict[str, Any] | None
) -> dict[str, Any]:
    """Run the existing add member workflow in its original effect order."""
    with deps.stores.open() as s:
        admin = current(deps, s, principal, admin=True)
        if deps.settings.require_verified_email:
            deps.security.mail_ready()
        user = s.add_user(
            id=deps.entropy.token_hex(16),
            email=body.email,
            password_hash=deps.passwords.hash(body.password),
            tenant_id=admin.tenant_id,
            role=body.role,
            email_verified=False,
            is_active=True,
        )
        try:
            with s.conflicts():
                s.flush()
                if deps.settings.require_verified_email:
                    s.queue_action(user, "activate")
                s.audit(admin, "member.created", member_id=user.id, role=user.role)
                s.commit()
        except IdentityConflict:
            raise IdentityFailure(FailureKind.CONFLICT, "Account cannot be registered") from None
        return s.identity(user)


def invite_member(
    deps: IdentityContext, body: commands.Invitation, principal: dict[str, Any] | None
) -> dict[str, str]:
    """Run the existing invite member workflow in its original effect order."""
    with deps.stores.open() as s:
        admin = current(deps, s, principal, admin=True)
        deps.security.mail_ready()
        user = s.add_user(
            id=deps.entropy.token_hex(16),
            email=body.email,
            password_hash=deps.passwords.hash(deps.entropy.token_urlsafe(48)),
            tenant_id=admin.tenant_id,
            role=body.role,
            email_verified=False,
            is_active=True,
        )
        try:
            with s.conflicts():
                s.flush()
                s.queue_action(user, "activate")
                s.audit(admin, "member.invited", member_id=user.id, role=user.role)
                s.commit()
        except IdentityConflict:
            raise IdentityFailure(FailureKind.CONFLICT, "Account cannot be invited") from None
        return {"status": "invitation_queued"}


def disable_member(deps: IdentityContext, user_id: str, principal: dict[str, Any] | None) -> None:
    """Run the existing disable member workflow in its original effect order."""
    with deps.stores.open() as s:
        admin = current(deps, s, principal, admin=True)
        target = s.member(user_id, admin.tenant_id)
        if not target:
            raise IdentityFailure(FailureKind.MISSING, "Member not found")
        if target.id == admin.id:
            raise IdentityFailure(
                FailureKind.CONFLICT, "Cannot disable your own administrator account"
            )
        target.is_active = False
        s.revoke_sessions(target.id)
        s.audit(admin, "member.disabled", member_id=target.id)
        s.commit()


def provision(deps: IdentityContext, *, email: str, workspace: str, password: str) -> str:
    """Provision an operator-verified administrator after entry-point credential validation."""
    if not workspace.strip():
        raise ValueError("Workspace name is required")
    with deps.stores.open() as s:
        if s.user_by_email(email):
            raise ValueError("Account already exists")
        workspace_id = deps.entropy.token_hex(16)
        s.add_workspace(workspace_id, workspace)
        s.flush()
        user = s.add_user(
            id=deps.entropy.token_hex(16),
            tenant_id=workspace_id,
            email=email,
            password_hash=deps.passwords.hash(password),
            role="admin",
            email_verified=True,
            is_active=True,
        )
        s.flush()
        s.audit(user, "workspace.operator_provisioned")
        s.commit()
        return workspace_id
