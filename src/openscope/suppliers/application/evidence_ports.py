"""Consumed mutable evidence/stream views, quotas and byte adapter operations."""

from collections.abc import Iterable, Sequence
from typing import Any, Protocol

from openscope.suppliers.application.ports import Evidence, Store, SupplierRequest


class StoredEvidence(Evidence, Protocol):
    """Mutable current evidence record; append-only history remains outside this view."""

    status: str
    ciphertext: bytes
    size_bytes: int
    media_type: str


class Quota(Protocol):
    """The same mutable tenant quota in the caller's transaction."""

    size_bytes: int


class SubmissionEvent(Protocol):
    """Historical evidence references used to forbid destructive withdrawal."""

    @property
    def data(self) -> dict[str, Any]:
        """Read the existing event payload."""
        ...


class Upload(Protocol):
    """Read-on-demand byte stream and metadata, independent of multipart/HTTP."""

    @property
    def filename(self) -> str | None:
        """Read the original filename after the byte read."""
        ...

    @property
    def content_type(self) -> str | None:
        """Read the declared media type after the byte read."""
        ...

    async def read(self, size: int = -1) -> bytes:
        """Read at most the original per-file bound plus one byte."""
        ...


class EvidenceIO(Protocol):
    """Live legacy limits and concrete file/security operations consumed here."""

    @property
    def file_limit(self) -> int:
        """Read the current per-file read bound."""
        ...

    @property
    def count_limit(self) -> int:
        """Read the current per-request count bound."""
        ...

    @property
    def request_limit(self) -> int:
        """Read the current per-request byte bound."""
        ...

    @property
    def tenant_limit(self) -> int:
        """Read the current tenant byte bound."""
        ...

    def validate(self, filename: str, media_type: str, content: bytes) -> tuple[str, str]:
        """Validate before encryption or quota reads."""
        ...

    def encrypt(self, content: bytes) -> bytes:
        """Encrypt at the original pre-quota point with the live key."""
        ...

    def decrypt(self, file: StoredEvidence) -> bytes:
        """Decrypt and verify size/digest at the original download point."""
        ...

    def token_hex(self, size: int) -> str:
        """Generate the original random evidence identifier."""
        ...

    def sha256(self, content: bytes) -> str:
        """Compute the original plaintext digest."""
        ...


class EvidenceStore(Store, Protocol):
    """Extend the borrowed supplier transaction with consumed evidence operations."""

    def list_evidence(self, request_id: int) -> Iterable[Evidence]:
        """Stream the owner's file list in original creation order."""
        ...

    def active_evidence(self, request_id: int) -> Sequence[StoredEvidence]:
        """Read the same non-withdrawn records before quota checks."""
        ...

    def mutable_attached(self, row: SupplierRequest, ids: list[str]) -> Sequence[StoredEvidence]:
        """Resolve the same tenant/request-scoped attached records."""
        ...

    def quota(self, tenant_id: str) -> Quota | None:
        """Read the tenant's existing mutable quota."""
        ...

    def add_quota(self, *, tenant_id: str, size_bytes: int) -> Quota:
        """Stage the original new quota without an extra flush."""
        ...

    def add_evidence(
        self,
        *,
        id: str,
        request_id: int,
        filename: str,
        media_type: str,
        size_bytes: int,
        sha256: str,
        ciphertext: bytes,
        status: str,
        scan_result: str,
    ) -> StoredEvidence:
        """Stage the original encrypted record without an extra flush."""
        ...

    def submission_events(self, request_id: int) -> Iterable[SubmissionEvent]:
        """Stream the historical submission rows with their original query ordering."""
        ...
