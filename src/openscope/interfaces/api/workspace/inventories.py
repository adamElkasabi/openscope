"""Inventories feature HTTP projection and adapter composition; no business or SQL policy."""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import cast

from sqlalchemy.orm import Session

import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.infrastructure.files import workspace_uploads as upload_files
from openscope.infrastructure.files.activities import read_activities
from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.infrastructure.persistence.sqlalchemy import workspace as workspace_repository
from openscope.interfaces.api.schemas import inventory as inventory_schemas
from openscope.interfaces.api.workspace.catalog import Catalog
from openscope.interfaces.api.workspace.retention import Retention
from openscope.workspace.application import analytics as analytics_projection
from openscope.workspace.application import inventories as inventory_cases
from openscope.workspace.application.errors import NotFound as NotFound


class Inventories:
    """Consumed inventories transport boundary over native application use cases."""

    def __init__(self, catalog: Catalog, retention: Retention) -> None:
        """Compose registry, upload boundary and caller-owned retention effects."""
        self.catalog, self.retention = catalog, retention

    @staticmethod
    def analytics(inv: Inventory, batch: BatchResult) -> inventory_schemas.Analytics:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return inventory_schemas.Analytics.model_validate(
            analytics_projection.analytics(inv, batch)
        )

    def create_inventory(
        self,
        session: Session,
        *,
        name: str,
        source: str,
        activities: Sequence[ActivityRecord],
        gwp_set: str,
        reporting_year: int | None,
        derive_cat3: bool = False,
    ) -> db__models.Inventory:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.Inventory,
            inventory_cases.create(
                workspace_repository.InventoryRepository(session),
                self.catalog.registry,
                self.analytics,
                name=name,
                source=source,
                activities=activities,
                gwp_set=gwp_set,
                reporting_year=reporting_year,
                derive_cat3=derive_cat3,
            ),
        )

    def create_inventory_from_csv(
        self,
        session: Session,
        content: bytes,
        *,
        name: str,
        gwp_set: str,
        reporting_year: int | None,
        derive_cat3: bool = False,
    ) -> db__models.Inventory:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.Inventory,
            inventory_cases.from_csv(
                content,
                read=lambda value: upload_files.read_csv(
                    value, save=lambda data: _save_upload(data), read=read_activities
                ),
                create_inventory=partial(self.create_inventory, session),
                prune=lambda: self.retention._prune(session),
                name=name,
                gwp_set=gwp_set,
                reporting_year=reporting_year,
                derive_cat3=derive_cat3,
            ),
        )

    @staticmethod
    def inventory_out(
        row: db__models.Inventory, detail: bool = False
    ) -> inventory_schemas.InventoryOut:
        """Retain the existing inventory out transport/composition boundary."""
        analytics = inventory_schemas.Analytics.model_validate(row.summary)
        base = {
            "id": row.id,
            "name": row.name,
            "created_at": row.created_at,
            "source": row.source,
            "gwp_set": row.gwp_set,
            "reporting_year": row.reporting_year,
            "total_tco2e": analytics.totals.total_tco2e,
            "line_items": analytics.totals.line_items,
            "error_count": len(row.errors),
        }
        if detail:
            return inventory_schemas.InventoryDetail(**base, analytics=analytics)
        return inventory_schemas.InventoryOut(**base)

    @staticmethod
    def line_out(row: db__models.ResultLine) -> inventory_schemas.LineOut:
        """Retain the existing line out transport/composition boundary."""
        r, a = row.result, row.activity
        return inventory_schemas.LineOut(
            activity_id=r["activity_id"],
            description=a.get("description") or "",
            site=a.get("site"),
            supplier=a.get("supplier"),
            scope=r["scope"],
            scope3_category=r["scope3_category"],
            scope2_method=r["scope2_method"],
            method=r["method"],
            quantity=r["quantity"],
            unit=r["unit"],
            factor_id=r["factor_id"],
            factor_source=r["factor_source"],
            factor_status=r["factor_status"],
            gwp_set=r["gwp_set"],
            co2e_kg=r["co2e_kg"],
            data_quality_score=r["data_quality_score"],
            trace=r["trace"],
            derived_from=r.get("derived_from"),
        )

    @staticmethod
    def get_inventory(session: Session, inventory_id: int) -> db__models.Inventory:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.Inventory,
            inventory_cases.lookup(workspace_repository.InventoryRepository(session), inventory_id),
        )
