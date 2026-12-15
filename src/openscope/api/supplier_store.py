"""Temporary supplier composition facade over consumed native repositories.

No automatic commit, flush, rollback or session close is introduced. The interface
passes its live legacy module so existing helper/patch seams resolve at call time.
"""

from __future__ import annotations

from collections.abc import Sequence
from types import ModuleType
from typing import Any, cast

from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.service import Service
from openscope.api.supplier_errors import supplier_errors_from_legacy
from openscope.infrastructure.persistence.sqlalchemy.suppliers import (
    SupplierEvidenceRepository,
    SupplierRepository,
)
from openscope.interfaces.api.schemas.supplier_allocation import Allocation
from openscope.suppliers.application import commands, ports


class SupplierStore(SupplierRepository):
    """Expose consumed operations over the exact caller's tenant-bound session."""

    def __init__(self, session: Session, service: Service, legacy: ModuleType) -> None:
        """Retain live transaction/service/helpers, not a detached data copy."""
        super().__init__(session)
        self.service, self.legacy = service, legacy

    def owned(self, request_id: int) -> ports.SupplierRequest:
        """Retain the legacy tenant-visible primary-key lookup and diagnostics."""
        with supplier_errors_from_legacy():
            return cast(db.SupplierRequest, self.legacy.owned(self.session, request_id))

    def editable(self, row: ports.SupplierRequest) -> None:
        """Retain the existing editability check shared with evidence workflows."""
        with supplier_errors_from_legacy():
            self.legacy.editable(row)

    def project(self, row: ports.SupplierRequest) -> dict[str, Any]:
        """Project at the original point, including post-commit refresh/mail status."""
        return cast(dict[str, Any], self.legacy.supplier_out(self.session, row))

    def attached(self, row: ports.SupplierRequest, ids: list[str]) -> Sequence[ports.Evidence]:
        """Keep attachment ownership/missing checks and existing ID ordering."""
        with supplier_errors_from_legacy():
            return cast(list[db.SupplierEvidence], self.legacy.attached(self.session, row, ids))

    def evidence_out(self, file: ports.Evidence) -> dict[str, Any]:
        """Use the existing evidence transport projection, pending 10c/12."""
        return cast(dict[str, Any], self.legacy.evidence_out(file))

    def event(
        self, row: ports.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
    ) -> ports.Event:
        """Retain event add/request-version increment/flush in their original order."""
        return cast(db.SupplierEvent, self.legacy.event(self.session, row, kind, actor, data))

    def inventory(self, inventory_id: int) -> ports.Inventory:
        """Retain tenant-visible service lookup and HTTP diagnostic translation."""
        with supplier_errors_from_legacy():
            return self.service.get_inventory(self.session, inventory_id)

    def lineage(self, inventory_id: int) -> tuple[int, ports.AllocationState | None]:
        """Retain original lineage lookup, versioned state and stale-head behavior."""
        with supplier_errors_from_legacy():
            return cast(
                tuple[int, db.SupplierInventoryState | None],
                self.legacy.lineage(self.session, inventory_id),
            )

    def prepare(
        self,
        row: ports.SupplierRequest,
        body: commands.Allocation,
        evidence: Sequence[ports.Evidence],
    ) -> dict[str, Any]:
        """Bridge validated command JSON to the existing allocation boundary and DTO."""
        with supplier_errors_from_legacy():
            return cast(
                dict[str, Any],
                self.legacy.prepare(
                    self.session,
                    row,
                    Allocation.model_validate(body.payload),
                    self.service,
                    evidence,
                ),
            )

    def snapshots(self, parent: ports.Inventory) -> list[dict[str, Any]]:
        """Keep the old deep-copy semantics and line-load point."""
        return cast(list[dict[str, Any]], self.legacy.snapshots(parent))

    def save_snapshot(
        self, parent: ports.Inventory, lines: list[dict[str, Any]], *, name: str
    ) -> ports.Inventory:
        """Preserve analytics, prior errors, line construction and explicit flush."""
        return cast(
            db.Inventory,
            self.legacy.save_snapshot(self.session, parent, lines, self.service, name=name),
        )


class SupplierEvidenceStore(SupplierStore, SupplierEvidenceRepository):
    """Additional borrowed-session evidence operations; final persistence is Step 11."""

    def mutable_attached(
        self, row: ports.SupplierRequest, ids: list[str]
    ) -> list[db.SupplierEvidence]:
        """Use the original attached helper at its live patch seam."""
        with supplier_errors_from_legacy():
            return cast(list[db.SupplierEvidence], self.legacy.attached(self.session, row, ids))
