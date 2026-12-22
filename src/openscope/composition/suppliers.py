"""Supplier/evidence context assembly over native effects and one borrowed tenant session."""

import secrets
import time
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from openscope.identity.application.models import IdentityFailure
from openscope.identity.domain.policies import digest
from openscope.infrastructure.files.evidence_effects import EvidenceBindings
from openscope.infrastructure.persistence.sqlalchemy.supplier_workflows import (
    SupplierEvidenceStore,
    SupplierStore,
)
from openscope.infrastructure.security import identity_effects
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.workspace.composition import Workspace
from openscope.suppliers.application.models import (
    EvidenceContext,
    SupplierContext,
    SupplierFailure,
    SupplierFailureKind,
)


class SecurityBindings:
    """Native crypto/mail readiness effects with only application failure categories."""

    def __init__(self, settings: Settings) -> None:
        """Retain live mail/key configuration."""
        self.settings = settings

    def mail_ready(self) -> None:
        """Preserve key-before-mail diagnostics without HTTP-to-application conversion."""
        try:
            identity_effects.mail_ready(self.settings)
        except IdentityFailure as error:
            raise SupplierFailure(SupplierFailureKind.UNAVAILABLE, error.detail) from None

    def digest(self, value: str) -> str:
        """Hash the original supplier capability format."""
        return digest(value)

    def encrypt(self, value: str) -> str:
        """Use the existing shared encryption format and current key."""
        try:
            return identity_effects.encrypt(self.settings, value)
        except IdentityFailure as error:
            raise SupplierFailure(SupplierFailureKind.UNAVAILABLE, error.detail) from None


class TimestampBindings:
    """Read UTC at the original audit event point."""

    def now(self) -> str:
        """Format the original ISO timestamp."""
        return datetime.now(UTC).isoformat()


def context(session: Session, service: Workspace, settings: Settings) -> SupplierContext:
    """Borrow, never open/commit/close, the caller's actual tenant-bound transaction."""
    return SupplierContext(
        SupplierStore(
            session,
            service.inventories.get_inventory,
            lambda inv, batch: service.inventories.analytics(inv, batch).model_dump(mode="json"),
        ),
        SecurityBindings(settings),
        secrets,
        time,
        TimestampBindings(),
        settings,
    )


def evidence_context(session: Session, service: Workspace, settings: Settings) -> EvidenceContext:
    """Borrow the same transaction for encrypted evidence operations."""
    return EvidenceContext(
        SupplierEvidenceStore(
            session,
            service.inventories.get_inventory,
            lambda inv, batch: service.inventories.analytics(inv, batch).model_dump(mode="json"),
        ),
        EvidenceBindings(settings),
        settings,
    )
