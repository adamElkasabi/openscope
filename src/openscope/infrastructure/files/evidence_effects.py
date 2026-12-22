"""Live supplier evidence byte effects with native failures; no HTTP constructor bridge."""

import hashlib
import secrets

from cryptography.fernet import Fernet

from openscope.identity.application.models import IdentityFailure
from openscope.infrastructure.files import supplier_evidence as file_adapter
from openscope.infrastructure.security import identity_effects
from openscope.infrastructure.system.settings import Settings
from openscope.suppliers.application.evidence_ports import StoredEvidence
from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind
from openscope.suppliers.domain.evidence_policy import FILE_COUNT_LIMIT as FILE_COUNT_LIMIT
from openscope.suppliers.domain.evidence_policy import FILE_LIMIT as FILE_LIMIT
from openscope.suppliers.domain.evidence_policy import REQUEST_LIMIT as REQUEST_LIMIT
from openscope.suppliers.domain.evidence_policy import TENANT_LIMIT as TENANT_LIMIT


def cipher(settings: Settings) -> Fernet:
    """Resolve shared encryption and translate only its native unavailability category."""
    try:
        return identity_effects.cipher(settings)
    except IdentityFailure as error:
        raise SupplierFailure(SupplierFailureKind.UNAVAILABLE, error.detail) from None


def validate_file(filename: str, media_type: str, content: bytes) -> tuple[str, str]:
    """Apply current byte/signature/name limits at the explicit file boundary."""
    return file_adapter.validate_file(filename, media_type, content, file_limit=FILE_LIMIT)


def decrypt_file(row: StoredEvidence, settings: Settings) -> bytes:
    """Decrypt with original plaintext size/hash integrity checks."""
    return file_adapter.decrypt_file(row, cipher_factory=lambda: cipher(settings))


class EvidenceBindings:
    """Consumed live limits, entropy/hash and encrypted byte effects."""

    def __init__(self, settings: Settings) -> None:
        """Retain current configuration, not a cached cipher or settings snapshot."""
        self.settings = settings

    @property
    def file_limit(self) -> int:
        """Read the live per-file limit."""
        return FILE_LIMIT

    @property
    def count_limit(self) -> int:
        """Read the live file-count limit."""
        return FILE_COUNT_LIMIT

    @property
    def request_limit(self) -> int:
        """Read the live per-request byte limit."""
        return REQUEST_LIMIT

    @property
    def tenant_limit(self) -> int:
        """Read the live per-tenant byte limit."""
        return TENANT_LIMIT

    def validate(self, filename: str, media_type: str, content: bytes) -> tuple[str, str]:
        """Validate the original bytes at the actual file owner."""
        return validate_file(filename, media_type, content)

    def encrypt(self, content: bytes) -> bytes:
        """Encrypt before quota reads using the current configured key."""
        return cipher(self.settings).encrypt(content)

    def decrypt(self, file: StoredEvidence) -> bytes:
        """Apply authenticated decryption and plaintext integrity fences."""
        return decrypt_file(file, self.settings)

    def token_hex(self, size: int) -> str:
        """Generate the original evidence identifier entropy."""
        return secrets.token_hex(size)

    def sha256(self, content: bytes) -> str:
        """Compute the original plaintext digest."""
        return hashlib.sha256(content).hexdigest()
