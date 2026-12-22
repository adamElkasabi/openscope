"""Minimal read-only views consumed by allocation policy, not ORM or DTO dependencies."""

from datetime import date
from typing import Any, Protocol


class InventoryBasis(Protocol):
    """Reporting basis of the inventory being previewed."""

    @property
    def reporting_year(self) -> int | None:
        """Read the existing reporting year."""
        ...

    @property
    def gwp_set(self) -> str:
        """Read the existing gwp set."""
        ...


class SupplierRequest(Protocol):
    """Current supplier request metadata used for eligibility."""

    @property
    def id(self) -> int:
        """Read the existing id."""
        ...

    @property
    def supplier(self) -> str:
        """Read the existing supplier."""
        ...

    @property
    def reporting_year(self) -> int:
        """Read the existing reporting year."""
        ...

    @property
    def status(self) -> str:
        """Read the existing status."""
        ...

    @property
    def current_submission_id(self) -> int | None:
        """Read the existing current submission id."""
        ...


class Submission(Protocol):
    """Existing append-only submission event view."""

    @property
    def id(self) -> int:
        """Read the existing id."""
        ...

    @property
    def request_id(self) -> int:
        """Read the existing request id."""
        ...

    @property
    def kind(self) -> str:
        """Read the existing kind."""
        ...

    @property
    def data(self) -> dict[str, Any]:
        """Read the existing data."""
        ...


class Evidence(Protocol):
    """Evidence attachment identity, cleanliness and trace hash."""

    @property
    def id(self) -> str:
        """Read the existing id."""
        ...

    @property
    def status(self) -> str:
        """Read the existing status."""
        ...

    @property
    def sha256(self) -> str:
        """Read the existing sha256."""
        ...


class AllocationState(Protocol):
    """Active allocations in the caller-resolved inventory lineage."""

    @property
    def allocations(self) -> dict[str, Any]:
        """Read the existing allocations."""
        ...


class AllocationInput(Protocol):
    """Already validated allocation values; no serialization/transport methods."""

    @property
    def inventory_id(self) -> int:
        """Read the caller-validated inventory identity."""
        ...

    @property
    def submission_id(self) -> int:
        """Read the existing submission id."""
        ...

    @property
    def category(self) -> int:
        """Read the existing category."""
        ...

    @property
    def allocation_share(self) -> float:
        """Read the existing allocation share."""
        ...

    @property
    def allocation_basis(self) -> str:
        """Read the existing allocation basis."""
        ...

    @property
    def goods_boundary(self) -> str:
        """Read the existing goods boundary."""
        ...

    @property
    def period_start(self) -> date:
        """Read the existing period start."""
        ...

    @property
    def period_end(self) -> date:
        """Read the existing period end."""
        ...

    @property
    def scope2_basis(self) -> str:
        """Read the existing scope2 basis."""
        ...

    @property
    def include_supplier_scope3(self) -> bool:
        """Read the existing include supplier scope3."""
        ...

    @property
    def upstream_boundary_note(self) -> str:
        """Read the existing upstream boundary note."""
        ...

    @property
    def replace_activity_ids(self) -> list[str]:
        """Read the existing replace activity ids."""
        ...
