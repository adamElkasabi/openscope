"""Consumed workspace transport facade and explicit route effects; no assembly or SQL calls."""

from __future__ import annotations

from typing import Protocol

from sqlalchemy.orm import Session

from openscope.accounting.domain.energy import GridMix
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.interfaces.api.schemas import assurance as assurance_schemas
from openscope.interfaces.api.schemas import classification as classification_schemas
from openscope.interfaces.api.schemas import consolidation as consolidation_schemas
from openscope.interfaces.api.schemas import factors as factors_schemas
from openscope.interfaces.api.schemas import inventory as inventory_schemas
from openscope.interfaces.api.schemas import metadata as metadata_schemas
from openscope.interfaces.api.schemas import planning as planning_schemas
from openscope.interfaces.api.schemas import workspace as workspace_schemas
from openscope.planning.domain import targets
from openscope.planning.domain.models import Scenario
from openscope.reporting.domain.models import Disclosure
from openscope.workspace.application import consolidation as consolidation_cases
from openscope.workspace.application.ports import PeriodLockRow


class CatalogOperations(Protocol):
    """Only catalog operations consumed by native feature routes."""

    def meta(self) -> metadata_schemas.Meta:
        """Expose the existing meta transport operation."""
        ...

    def factors(
        self, search: str | None, scope: int | None, spend_only: bool, limit: int, offset: int
    ) -> factors_schemas.FactorPage:
        """Expose the existing factors transport operation."""
        ...


class InventoriesOperations(Protocol):
    """Only inventories operations consumed by native feature routes."""

    def create_inventory_from_csv(
        self,
        session: Session,
        content: bytes,
        *,
        name: str,
        gwp_set: str,
        reporting_year: int | None,
        derive_cat3: bool = False,
        actor: str = "",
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

    def recalculate(
        self, session: Session, previous: db.Inventory, *, name: str, actor: str = ""
    ) -> db.Inventory:
        """Expose the existing recalculation transport operation."""
        ...

    def recalculation_out(
        self, previous: db.Inventory, row: db.Inventory
    ) -> inventory_schemas.RecalculationOut:
        """Expose the existing recalculation projection."""
        ...


class ClassificationOperations(Protocol):
    """Only classification operations consumed by native feature routes."""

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


class ReportingOperations(Protocol):
    """Only reporting operations consumed by native feature routes."""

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


class DemoOperations(Protocol):
    """Only demo operations consumed by native feature routes."""

    def demo_scenario(self) -> Scenario:
        """Expose the existing demo scenario transport operation."""
        ...

    def load_demo(self, session: Session) -> workspace_schemas.DemoOut:
        """Expose the existing load demo transport operation."""
        ...


class AssuranceOperations(Protocol):
    """Only closure and restatement operations consumed by native feature routes."""

    def periods_out(self, session: Session) -> assurance_schemas.PeriodsOut:
        """Expose the existing periods projection."""
        ...

    def bundle(self, session: Session, year: int) -> assurance_schemas.AssuranceBundleOut:
        """Expose the existing assurance bundle projection."""
        ...

    def lock_period(
        self,
        session: Session,
        *,
        year: int,
        actor: str,
        note: str = "",
        methodology_version: str = "",
        enforce_segregation: bool = False,
    ) -> db.PeriodLock:
        """Expose the existing period closure transport operation."""
        ...

    def lock_out(self, row: PeriodLockRow) -> assurance_schemas.PeriodLockOut:
        """Expose the existing lock projection."""
        ...

    def is_locked(self, session: Session, year: int | None) -> bool:
        """Expose the existing closure query."""
        ...

    def previous_inventory(self, session: Session, year: int) -> int | None:
        """Expose the existing superseded-inventory query."""
        ...

    def restate(
        self,
        session: Session,
        *,
        year: int,
        original: int | None,
        replacement: int,
        reason: str,
        actor: str,
        trigger: str = "restatement",
        methodology_version: str = "",
    ) -> db.Restatement:
        """Expose the existing restatement transport operation."""
        ...


class ConsolidationOperations(Protocol):
    """Only entity-registry and roll-up operations consumed by native feature routes."""

    def entities_out(self, session: Session) -> list[consolidation_schemas.EntityOut]:
        """Expose the existing entity listing."""
        ...

    def create_entity(
        self, session: Session, draft: consolidation_cases.EntityDraft, *, actor: str = ""
    ) -> db.Entity:
        """Expose the existing entity registration transport operation."""
        ...

    def consolidated(self, session: Session, year: int) -> consolidation_schemas.ConsolidationOut:
        """Expose the existing consolidated-year projection."""
        ...


class WorkspaceService(Protocol):
    """Feature handles consumed by routes; implementations are assembled outward."""

    @property
    def catalog(self) -> CatalogOperations:
        """Return the consumed catalog feature handle."""
        ...

    @property
    def inventories(self) -> InventoriesOperations:
        """Return the consumed inventories feature handle."""
        ...

    @property
    def classification(self) -> ClassificationOperations:
        """Return the consumed classification feature handle."""
        ...

    @property
    def reporting(self) -> ReportingOperations:
        """Return the consumed reporting feature handle."""
        ...

    @property
    def assurance(self) -> AssuranceOperations:
        """Return the consumed assurance feature handle."""
        ...

    @property
    def consolidation(self) -> ConsolidationOperations:
        """Return the consumed consolidation feature handle."""
        ...

    @property
    def demo(self) -> DemoOperations:
        """Return the consumed demo feature handle."""
        ...
