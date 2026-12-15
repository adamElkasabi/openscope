"""Temporary supplier dependency composition; canonical persistence/API closure is Steps 11/12."""

from types import ModuleType
from typing import cast

from sqlalchemy.orm import Session

from openscope.api.service import Service
from openscope.api.settings import Settings
from openscope.api.supplier_errors import supplier_errors_from_legacy
from openscope.api.supplier_store import SupplierStore
from openscope.suppliers.application.models import SupplierContext


class SecurityBindings:
    """Resolve existing security callbacks dynamically with live Settings."""

    def __init__(self, settings: Settings, legacy: ModuleType) -> None:
        """Retain current configuration and the old interface's patch seams."""
        self.settings, self.legacy = settings, legacy

    def mail_ready(self) -> None:
        """Preserve encryption-key-before-mail validation and diagnostics."""
        with supplier_errors_from_legacy():
            self.legacy.mail_ready(self.settings)

    def digest(self, value: str) -> str:
        """Use the existing supplier capability digest helper."""
        return cast(str, self.legacy.digest(value))

    def encrypt(self, value: str) -> str:
        """Stage encrypted invitation text using the existing live-key helper."""
        with supplier_errors_from_legacy():
            return cast(str, self.legacy.encrypt(self.settings, value))


class TimestampBindings:
    """Retain the old UTC timestamp formatter without ambient application imports."""

    def __init__(self, legacy: ModuleType) -> None:
        """Keep the existing interface clock patch seam live."""
        self.legacy = legacy

    def now(self) -> str:
        """Read and format UTC at the original audit event point."""
        return cast(str, self.legacy.datetime.now(self.legacy.UTC).isoformat())


def context(
    session: Session, service: Service, settings: Settings, *, legacy: ModuleType
) -> SupplierContext:
    """Borrow, do not open/commit/close, the caller's actual tenant-bound transaction."""
    return SupplierContext(
        SupplierStore(session, service, legacy),
        SecurityBindings(settings, legacy),
        legacy.secrets,
        legacy.time,
        TimestampBindings(legacy),
        settings,
    )
