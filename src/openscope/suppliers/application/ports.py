"""Transaction-scoped structural views and operations actually consumed by supplier use cases."""

from collections.abc import Iterable, Sequence
from typing import Any, Protocol

from openscope.suppliers.application.commands import Allocation


class SupplierRequest(Protocol):
    """Mutable request in the caller transaction; ORM versioning stays in the adapter."""

    id: int
    tenant_id: str
    supplier: str
    email: str
    reporting_year: int
    token_hash: str
    expires_at: float
    status: str
    submission: dict[str, Any] | None
    review: dict[str, Any] | None
    version: int
    current_submission_id: int | None
    delivery_mail_id: int | None


class Evidence(Protocol):
    """Read-only attached evidence used for submission checks and trace."""

    @property
    def id(self) -> str:
        """Read the current id."""
        ...

    @property
    def status(self) -> str:
        """Read the current status."""
        ...

    @property
    def sha256(self) -> str:
        """Read the current sha256."""
        ...

    @property
    def filename(self) -> str:
        """Read the current filename."""
        ...


class Inventory(Protocol):
    """Read-only inventory identity/name; snapshot storage remains external."""

    @property
    def id(self) -> int:
        """Read the current id."""
        ...

    @property
    def name(self) -> str:
        """Read the current name."""
        ...


class AllocationState(Protocol):
    """Mutable lineage head and active allocation map in this transaction."""

    head_id: int
    allocations: dict[str, Any]


class Event(Protocol):
    """Identity of the staged append-only event after its original flush."""

    @property
    def id(self) -> int:
        """Read the current id."""
        ...


class Mail(Protocol):
    """Existing cancellable invitation outbox row, never a live sender."""

    id: int
    expires_at: float
    ciphertext: str
    delivered_at: float | None


class Settings(Protocol):
    """Live private-deployment and invitation URL settings."""

    @property
    def public_demo(self) -> bool:
        """Read the current public demo."""
        ...

    @property
    def auth_enabled(self) -> bool:
        """Read the current auth enabled."""
        ...

    @property
    def public_url(self) -> str | None:
        """Read the current public url."""
        ...


class Clock(Protocol):
    """Observe epoch seconds only at original workflow points."""

    def time(self) -> float:
        """Time at the original caller-controlled point."""
        ...


class Timestamps(Protocol):
    """Format the existing UTC audit timestamp without ambient application time."""

    def now(self) -> str:
        """Now at the original caller-controlled point."""
        ...


class Entropy(Protocol):
    """Existing invitation entropy and constant-time preview comparison."""

    def token_urlsafe(self, size: int) -> str:
        """Token urlsafe at the original caller-controlled point."""
        ...

    def compare_digest(self, left: str, right: str) -> bool:
        """Compare digest at the original caller-controlled point."""
        ...


class Security(Protocol):
    """Consumed existing crypto/readiness operations; no network delivery."""

    def mail_ready(self) -> None:
        """Mail ready at the original caller-controlled point."""
        ...

    def digest(self, value: str) -> str:
        """Digest at the original caller-controlled point."""
        ...

    def encrypt(self, value: str) -> str:
        """Encrypt at the original caller-controlled point."""
        ...


class Store(Protocol):
    """Borrowed transaction; preserve explicit flush/commit and rollback-on-close ownership."""

    def owned(self, request_id: int) -> SupplierRequest:
        """Owned at the original caller-controlled point."""
        ...

    def editable(self, row: SupplierRequest) -> None:
        """Editable at the original caller-controlled point."""
        ...

    def requests(self) -> Iterable[SupplierRequest]:
        """Requests at the original caller-controlled point."""
        ...

    def history(self, request_id: int) -> list[dict[str, Any]]:
        """History at the original caller-controlled point."""
        ...

    def project(self, row: SupplierRequest) -> dict[str, Any]:
        """Project at the original caller-controlled point."""
        ...

    def attached(self, row: SupplierRequest, ids: list[str]) -> Sequence[Evidence]:
        """Attached at the original caller-controlled point."""
        ...

    def evidence(self, request_id: int) -> Iterable[Evidence]:
        """Evidence at the original caller-controlled point."""
        ...

    def evidence_out(self, file: Evidence) -> dict[str, Any]:
        """Evidence out at the original caller-controlled point."""
        ...

    def add_request(
        self,
        *,
        supplier: str,
        email: str,
        reporting_year: int,
        token_hash: str,
        expires_at: float,
        status: str,
    ) -> SupplierRequest:
        """Add request at the original caller-controlled point."""
        ...

    def tenant_id(self) -> str:
        """Tenant id at the original caller-controlled point."""
        ...

    def add_capability(self, *, token_hash: str, tenant_id: str, request_id: int) -> None:
        """Add capability at the original caller-controlled point."""
        ...

    def capability(self, token_hash: str) -> object | None:
        """Capability at the original caller-controlled point."""
        ...

    def delete_capability(self, capability: object) -> None:
        """Delete capability at the original caller-controlled point."""
        ...

    def mail(self, mail_id: int) -> Mail | None:
        """Mail at the original caller-controlled point."""
        ...

    def add_mail(
        self,
        *,
        recipient: str,
        subject: str,
        supplier_tenant_id: str,
        supplier_request_id: int,
        ciphertext: str,
        expires_at: float,
        claimed_until: float,
        attempts: int,
        delivered_at: float | None,
    ) -> Mail:
        """Add mail at the original caller-controlled point."""
        ...

    def event(self, row: SupplierRequest, kind: str, actor: str, data: dict[str, Any]) -> Event:
        """Event at the original caller-controlled point."""
        ...

    def inventory(self, inventory_id: int) -> Inventory:
        """Inventory at the original caller-controlled point."""
        ...

    def lineage(self, inventory_id: int) -> tuple[int, AllocationState | None]:
        """Lineage at the original caller-controlled point."""
        ...

    def add_state(
        self, *, root_id: int, head_id: int, allocations: dict[str, Any]
    ) -> AllocationState:
        """Add state at the original caller-controlled point."""
        ...

    def prepare(
        self, row: SupplierRequest, body: Allocation, evidence: Sequence[Evidence]
    ) -> dict[str, Any]:
        """Prepare at the original caller-controlled point."""
        ...

    def snapshots(self, parent: Inventory) -> list[dict[str, Any]]:
        """Snapshots at the original caller-controlled point."""
        ...

    def save_snapshot(
        self, parent: Inventory, lines: list[dict[str, Any]], *, name: str
    ) -> Inventory:
        """Save snapshot at the original caller-controlled point."""
        ...

    def add_link(self, *, inventory_id: int, root_id: int, parent_id: int, event_id: int) -> None:
        """Add link at the original caller-controlled point."""
        ...

    def flush(self) -> None:
        """Flush at the original caller-controlled point."""
        ...

    def commit(self) -> None:
        """Commit at the original caller-controlled point."""
        ...
