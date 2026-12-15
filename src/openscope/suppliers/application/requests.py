"""Existing supplier requests workflows; caller-scoped transactions and explicit effects."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from openscope.suppliers.application import commands
from openscope.suppliers.application.models import (
    SupplierContext,
    SupplierFailure,
    SupplierFailureKind,
)
from openscope.suppliers.application.ports import SupplierRequest


def queue_invitation(deps: SupplierContext, row: SupplierRequest, token: str) -> None:
    """Run the existing queue invitation use case without implicit transaction effects."""
    deps.security.mail_ready()
    if deps.settings.public_demo or not deps.settings.auth_enabled:
        raise SupplierFailure(
            SupplierFailureKind.FORBIDDEN,
            "Supplier email requires a private authenticated deployment",
        )
    message = (
        f"You are invited to share {row.reporting_year} emissions evidence "
        f"for {row.supplier}.\n"
        f"{cast(str, deps.settings.public_url).rstrip('/')}/supplier-portal#token={token}\n"
        "This private capability link expires. Do not forward it. No account is required.\n"
        "Attachments remain quarantined until scanned; "
        "contact your customer if scanning is delayed."
    )
    mail = deps.store.add_mail(
        recipient=row.email,
        subject="OpenScope supplier evidence invitation",
        supplier_tenant_id=row.tenant_id,
        supplier_request_id=row.id,
        ciphertext=deps.security.encrypt(message),
        expires_at=row.expires_at,
        claimed_until=0,
        attempts=0,
        delivered_at=None,
    )
    deps.store.flush()
    row.delivery_mail_id = mail.id


def cancel_mail(deps: SupplierContext, row: SupplierRequest) -> None:
    """Run the existing cancel mail use case without implicit transaction effects."""
    if row.delivery_mail_id:
        old = deps.store.mail(row.delivery_mail_id)
        if old and old.delivered_at is None:
            old.expires_at, old.ciphertext = (deps.clock.time(), "")
    row.delivery_mail_id = None


def invite(
    deps: SupplierContext, body: commands.Invite, actor: Callable[[], str]
) -> dict[str, Any]:
    """Run the existing invite use case without implicit transaction effects."""
    token = deps.entropy.token_urlsafe(32)
    row = deps.store.add_request(
        supplier=body.supplier,
        email=body.email,
        reporting_year=body.reporting_year,
        token_hash=deps.security.digest(token),
        expires_at=deps.clock.time() + body.expires_in_days * 86400,
        status="invited",
    )
    deps.store.flush()
    deps.store.add_capability(
        token_hash=deps.security.digest(token), tenant_id=deps.store.tenant_id(), request_id=row.id
    )
    if body.delivery == "email":
        queue_invitation(deps, row, token)
    deps.store.event(row, "invited", actor(), {"delivery": body.delivery})
    deps.store.commit()
    return {**deps.store.project(row), "portal_path": f"/supplier-portal#token={token}"}


def requests(deps: SupplierContext) -> list[dict[str, Any]]:
    """Run the existing requests use case without implicit transaction effects."""
    return [deps.store.project(r) for r in deps.store.requests()]


def history(deps: SupplierContext, request_id: int) -> list[dict[str, Any]]:
    """Run the existing history use case without implicit transaction effects."""
    deps.store.owned(request_id)
    return deps.store.history(request_id)


def redeliver(
    deps: SupplierContext, request_id: int, body: commands.Delivery, actor: Callable[[], str]
) -> dict[str, Any]:
    """Run the existing redeliver use case without implicit transaction effects."""
    row = deps.store.owned(request_id)
    if row.status == "revoked":
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT,
            "Revoked requests cannot be reactivated; create a new request",
        )
    cancel_mail(deps, row)
    old = deps.store.capability(row.token_hash)
    if old:
        deps.store.delete_capability(old)
    token = deps.entropy.token_urlsafe(32)
    row.token_hash = deps.security.digest(token)
    row.expires_at = deps.clock.time() + body.expires_in_days * 86400
    deps.store.add_capability(token_hash=row.token_hash, tenant_id=row.tenant_id, request_id=row.id)
    if body.delivery == "email":
        queue_invitation(deps, row, token)
    deps.store.event(row, "invitation.rotated", actor(), {"delivery": body.delivery})
    deps.store.commit()
    return {**deps.store.project(row), "portal_path": f"/supplier-portal#token={token}"}


def revoke(deps: SupplierContext, request_id: int, actor: Callable[[], str]) -> dict[str, Any]:
    """Run the existing revoke use case without implicit transaction effects."""
    row = deps.store.owned(request_id)
    row.status, row.expires_at = ("revoked", deps.clock.time())
    cancel_mail(deps, row)
    deps.store.event(
        row, "revoked", actor(), {"note": "Existing inventory snapshots are not silently changed"}
    )
    deps.store.commit()
    return deps.store.project(row)
