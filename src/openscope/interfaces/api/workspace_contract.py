"""Consumed workspace transport facade and explicit route effects; no assembly or SQL calls."""

from __future__ import annotations

from typing import Protocol

from sqlalchemy.orm import Session

from openscope.accounting.domain.energy import GridMix
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.interfaces.api.schemas import classification as classification_schemas
from openscope.interfaces.api.schemas import factors as factors_schemas
from openscope.interfaces.api.schemas import inventory as inventory_schemas
from openscope.interfaces.api.schemas import metadata as metadata_schemas
from openscope.interfaces.api.schemas import planning as planning_schemas
from openscope.interfaces.api.schemas import workspace as workspace_schemas
from openscope.planning.domain import targets
from openscope.planning.domain.models import Scenario
from openscope.reporting.domain.models import Disclosure


class WorkspaceService(Protocol):
    """Only existing facade operations consumed by the feature routes."""

    def meta(self) -> metadata_schemas.Meta:
        """Expose the existing meta transport operation."""
        ...

    def factors(
        self, search: str | None, scope: int | None, spend_only: bool, limit: int, offset: int
    ) -> factors_schemas.FactorPage:
        """Expose the existing factors transport operation."""
        ...

    def create_inventory_from_csv(
        self,
        session: Session,
        content: bytes,
        *,
        name: str,
        gwp_set: str,
        reporting_year: int | None,
        derive_cat3: bool = False,
    ) -> db.Inventory:
        """Expose the existing create inventory from csv transport operation."""
        ...

    @staticmethod
    def inventory_out(row: db.Inventory, detail: bool = False) -> inventory_schemas.InventoryOut:
        """Expose the existing inventory out transport operation."""
        ...

    @staticmethod
    def line_out(row: db.ResultLine) -> inventory_schemas.LineOut:
        """Expose the existing line out transport operation."""
        ...

    @staticmethod
    def get_inventory(session: Session, inventory_id: int) -> db.Inventory:
        """Expose the existing get inventory transport operation."""
        ...

    def create_run(
        self,
        session: Session,
        content: bytes,
        *,
        name: str,
        threshold: float,
        use_llm: bool,
        currency: str | None,
        internal: bool = False,
    ) -> db.ClassificationRun:
        """Expose the existing create run transport operation."""
        ...

    @staticmethod
    def get_run(session: Session, run_id: int) -> db.ClassificationRun:
        """Expose the existing get run transport operation."""
        ...

    @staticmethod
    def run_out(session: Session, run: db.ClassificationRun) -> classification_schemas.RunOut:
        """Expose the existing run out transport operation."""
        ...

    @staticmethod
    def run_line_out(row: db.RunLine) -> classification_schemas.RunLineOut:
        """Expose the existing run line out transport operation."""
        ...

    def review_line(
        self,
        session: Session,
        run: db.ClassificationRun,
        line_id: str,
        review: classification_schemas.ReviewIn,
    ) -> db.RunLine:
        """Expose the existing review line transport operation."""
        ...

    def export_run(
        self, session: Session, run: db.ClassificationRun, body: classification_schemas.ExportIn
    ) -> classification_schemas.ExportOut:
        """Expose the existing export run transport operation."""
        ...

    def disclosure(
        self,
        session: Session,
        row: db.Inventory,
        *,
        framework: str,
        prior_id: int | None = None,
        base_id: int | None = None,
        net_revenue: float | None = None,
        revenue_currency: str | None = None,
        ets_share: float | None = None,
        grid_mix: GridMix | None = None,
    ) -> Disclosure:
        """Expose the existing disclosure transport operation."""
        ...

    def pathway(self, row: db.Inventory, scenario: Scenario) -> planning_schemas.PathwayOut:
        """Expose the existing pathway transport operation."""
        ...

    def targets(self, row: db.Inventory, scenario: Scenario) -> targets.TargetDisclosure:
        """Expose the existing targets transport operation."""
        ...

    def demo_scenario(self) -> Scenario:
        """Expose the existing demo scenario transport operation."""
        ...

    def load_demo(self, session: Session) -> workspace_schemas.DemoOut:
        """Expose the existing load demo transport operation."""
        ...
