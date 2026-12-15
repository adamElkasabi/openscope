"""Temporary supplier dependency composition; canonical persistence/API closure is Steps 11/12."""

from types import ModuleType
from typing import cast

from sqlalchemy.orm import Session

from openscope.api.service import Service
from openscope.api.supplier_errors import supplier_errors_from_legacy
from openscope.api.supplier_store import SupplierEvidenceStore, SupplierStore
from openscope.infrastructure.system.settings import Settings
from openscope.suppliers.application.evidence_ports import StoredEvidence
from openscope.suppliers.application.models import EvidenceContext, SupplierContext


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


class EvidenceBindings:
    """Resolve live file limits/crypto/entropy helpers without snapshots of configuration."""

    def __init__(self, settings: Settings, legacy: ModuleType) -> None:
        """Retain the actual configuration and existing callback patch seams."""
        self.settings, self.legacy = settings, legacy

    @property
    def file_limit(self) -> int:
        """Read the original interface's current upload read bound."""
        return cast(int, self.legacy.FILE_LIMIT)

    @property
    def count_limit(self) -> int:
        """Read the original interface's current per-request count limit."""
        return cast(int, self.legacy.FILE_COUNT_LIMIT)

    @property
    def request_limit(self) -> int:
        """Read the original interface's current per-request byte limit."""
        return cast(int, self.legacy.REQUEST_LIMIT)

    @property
    def tenant_limit(self) -> int:
        """Read the original interface's current per-tenant byte limit."""
        return cast(int, self.legacy.TENANT_LIMIT)

    def validate(self, filename: str, media_type: str, content: bytes) -> tuple[str, str]:
        """Call the live wrapper; it delegates to the canonical byte validator."""
        with supplier_errors_from_legacy():
            return cast(tuple[str, str], self.legacy.validate_file(filename, media_type, content))

    def encrypt(self, content: bytes) -> bytes:
        """Use the live existing cipher callback before quota reads."""
        with supplier_errors_from_legacy():
            return cast(bytes, self.legacy.cipher(self.settings).encrypt(content))

    def decrypt(self, file: StoredEvidence) -> bytes:
        """Use the live wrapper; it delegates integrity checks to the canonical adapter."""
        with supplier_errors_from_legacy():
            return cast(bytes, self.legacy.decrypt_file(file, self.settings))

    def token_hex(self, size: int) -> str:
        """Preserve the existing supplier identifier entropy callback."""
        return cast(str, self.legacy.secrets.token_hex(size))

    def sha256(self, content: bytes) -> str:
        """Preserve the existing plaintext SHA-256 computation."""
        return cast(str, self.legacy.hashlib.sha256(content).hexdigest())


def evidence_context(
    session: Session, service: Service, settings: Settings, *, legacy: ModuleType
) -> EvidenceContext:
    """Borrow the same tenant-bound session for evidence use cases."""
    return EvidenceContext(
        SupplierEvidenceStore(session, service, legacy),
        EvidenceBindings(settings, legacy),
        settings,
    )
