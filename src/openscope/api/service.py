"""Temporary workspace DTO/composition facade; consumed use cases live inward.

No calculation or classification logic lives here; it only orchestrates library calls.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import cast

from sqlalchemy.orm import Session

from openscope import __version__, units
from openscope import classify as cl
from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.energy import GridMix
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.api import db
from openscope.classify.application.classify_ledger import (
    PipelineConfig,
    classify_ledger,
)
from openscope.classify.domain.memory import SupplierMemory
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.ai.anthropic import LLMClassifier
from openscope.infrastructure.datasets.classification_rules import load_default_rules
from openscope.infrastructure.datasets.factors import (
    load_bundled_factors,
    load_factor_dataset,
)
from openscope.infrastructure.files import workspace_uploads as upload_files
from openscope.infrastructure.files.activities import read_activities
from openscope.infrastructure.files.classification_ledger import read_ledger
from openscope.infrastructure.files.classification_rules import load_rule_csv
from openscope.infrastructure.files.factors import load_factor_csv
from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.infrastructure.persistence.sqlalchemy import workspace as workspace_repository
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.schemas import classification as classification_schemas
from openscope.interfaces.api.schemas import factors as factors_schemas
from openscope.interfaces.api.schemas import inventory as inventory_schemas
from openscope.interfaces.api.schemas import metadata as metadata_schemas
from openscope.interfaces.api.schemas import planning as planning_schemas
from openscope.interfaces.api.schemas import workspace as workspace_schemas
from openscope.planning.domain import targets
from openscope.planning.domain.models import PathwayResult, Scenario
from openscope.reporting.domain.models import Disclosure, Period
from openscope.shared.errors import OpenScopeError
from openscope.shared.reporting import Scope3Category
from openscope.workspace.application import analytics as analytics_projection
from openscope.workspace.application import catalog
from openscope.workspace.application import classification as classification_cases
from openscope.workspace.application import demo as demo_cases
from openscope.workspace.application import inventories as inventory_cases
from openscope.workspace.application import reporting as reporting_cases
from openscope.workspace.application import retention as retention_cases
from openscope.workspace.application.errors import NotFound as NotFound


def _to_factor_out(f: EmissionFactor) -> factors_schemas.FactorOut:
    return factors_schemas.FactorOut(
        factor_id=f.factor_id,
        name=f.name,
        activity_unit=f.activity_unit,
        co2e_kg=f.co2e_kg,
        gases=f.gases,
        gwp_basis=f.gwp_basis,
        scope=int(f.scope) if f.scope else None,
        scope3_category=int(f.scope3_category) if f.scope3_category else None,
        scope2_method=f.scope2_method.value if f.scope2_method else None,
        region=f.region,
        year=f.year,
        source=f.source,
        source_url=f.source_url,
        status=f.status.value,
        notes=f.notes,
    )


class Service:
    """Retain the existing Service transport/composition boundary."""

    def __init__(self, settings: Settings) -> None:
        """Retain the existing   init   transport/composition boundary."""
        self.settings = settings
        reg = load_bundled_factors()
        for name in settings.datasets:
            reg = reg.merge(load_factor_dataset(name))
        for path in settings.factor_files:
            reg = reg.merge(load_factor_csv(path))
        self.registry = reg
        self.rules = load_default_rules()
        for path in settings.rule_files:
            self.rules = self.rules + load_rule_csv(path)
        self.spend_factors = [
            f for f in reg if units.get_unit(f.activity_unit).dimension.startswith("currency:")
        ]
        self._factor_list = sorted(reg, key=lambda f: f.factor_id)

    # -- meta & factors -----------------------------------------------------------------------
    def meta(self) -> metadata_schemas.Meta:
        """Retain the existing meta transport/composition boundary."""
        return metadata_schemas.Meta(
            version=__version__,
            datasets=["sample", *self.settings.datasets]
            + [p.name for p in self.settings.factor_files],
            gwp_sets=["AR5", "AR6"],
            scope3_categories=[
                metadata_schemas.CategoryOut(value=int(c), label=c.label) for c in Scope3Category
            ],
            llm_enabled=self.llm_available(),
            demo_available=self._demo_file("uk_demo_activities.csv") is not None,
            public_demo=self.settings.public_demo,
        )

    def llm_available(self) -> bool:
        """Retain the existing llm available transport/composition boundary."""
        if not self.settings.llm_enabled:
            return False
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False
        return True

    def factors(
        self,
        search: str | None,
        scope: int | None,
        spend_only: bool,
        limit: int,
        offset: int,
    ) -> factors_schemas.FactorPage:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        total, page = catalog.page(
            self.spend_factors if spend_only else self._factor_list, search, scope, limit, offset
        )
        return factors_schemas.FactorPage(total=total, items=[_to_factor_out(f) for f in page])

    # -- inventories --------------------------------------------------------------------------
    @staticmethod
    def analytics(inv: Inventory, batch: BatchResult) -> inventory_schemas.Analytics:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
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
    ) -> db.Inventory:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return cast(
            db.Inventory,
            inventory_cases.create(
                workspace_repository.InventoryRepository(session),
                self.registry,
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
    ) -> db.Inventory:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return cast(
            db.Inventory,
            inventory_cases.from_csv(
                content,
                read=lambda value: upload_files.read_csv(
                    value, save=lambda data: _save_upload(data), read=read_activities
                ),
                create_inventory=partial(self.create_inventory, session),
                prune=lambda: self._prune(session),
                name=name,
                gwp_set=gwp_set,
                reporting_year=reporting_year,
                derive_cat3=derive_cat3,
            ),
        )

    @staticmethod
    def inventory_out(row: db.Inventory, detail: bool = False) -> inventory_schemas.InventoryOut:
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
    def line_out(row: db.ResultLine) -> inventory_schemas.LineOut:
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
    def get_inventory(session: Session, inventory_id: int) -> db.Inventory:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return cast(
            db.Inventory,
            inventory_cases.lookup(workspace_repository.InventoryRepository(session), inventory_id),
        )

    # -- classification -----------------------------------------------------------------------
    def _memory(self, session: Session) -> SupplierMemory:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return workspace_repository.ClassificationRepository(session).memory()

    def _save_memory(self, session: Session, memory: SupplierMemory) -> None:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        workspace_repository.ClassificationRepository(session).save_memory(memory)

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
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""

        def llm_factory() -> LLMClassifier:
            """Retain the existing llm factory transport/composition boundary."""
            if not self.llm_available():
                raise OpenScopeError("Claude classification is not enabled on this server")
            return LLMClassifier.from_env(self.spend_factors, model=self.settings.llm_model)

        return cast(
            db.ClassificationRun,
            classification_cases.create(
                workspace_repository.ClassificationRepository(
                    session, make_line=lambda line: self._run_line_row(line)
                ),
                content,
                name=name,
                threshold=threshold,
                use_llm=use_llm,
                currency=currency,
                internal=internal,
                check_name=self._check_name,
                read=lambda value, currency: upload_files.read_csv(
                    value,
                    save=lambda data: _save_upload(data),
                    read=lambda path: read_ledger(path, default_currency=currency),
                ),
                llm_factory=llm_factory,
                classify=lambda lines, memory, llm, threshold: classify_ledger(
                    lines, self.rules, memory, llm, PipelineConfig(threshold=threshold)
                ),
                prune=lambda: self._prune(session),
            ),
        )

    # -- public demo guards --------------------------------------------------------------------
    def _check_name(self, name: str) -> None:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        retention_cases.check_name(name, public_demo=self.settings.public_demo)

    def _prune(self, session: Session) -> None:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        retention_cases.prune(
            workspace_repository.RetentionRepository(session),
            configuration=self.settings,
        )

    @staticmethod
    def _run_line_row(c: cl.ClassifiedLine) -> db.RunLine:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return workspace_repository.run_line_row(c)

    @staticmethod
    def get_run(session: Session, run_id: int) -> db.ClassificationRun:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return cast(
            db.ClassificationRun,
            classification_cases.lookup(
                workspace_repository.ClassificationRepository(session), run_id
            ),
        )

    @staticmethod
    def run_out(session: Session, run: db.ClassificationRun) -> classification_schemas.RunOut:
        """Retain the existing run out transport/composition boundary."""
        counts = workspace_repository.ClassificationRepository(session).counts(run.id)
        return classification_schemas.RunOut(
            id=run.id,
            name=run.name,
            created_at=run.created_at,
            threshold=run.threshold,
            used_llm=run.used_llm,
            lines=sum(int(c[1]) for c in counts),
            by_status={str(s): int(n) for s, n, _ in counts},
            spend_by_status={str(s): round(float(a or 0), 2) for s, _, a in counts},
            llm_usage=run.llm_usage,
        )

    @staticmethod
    def run_line_out(row: db.RunLine) -> classification_schemas.RunLineOut:
        """Retain the existing run line out transport/composition boundary."""
        c = cl.ClassifiedLine.model_validate(row.data)
        ln, k = c.line, c.classification
        return classification_schemas.RunLineOut(
            line_id=ln.line_id,
            date=ln.date.isoformat() if ln.date else None,
            supplier=ln.supplier,
            description=ln.description,
            account=ln.account,
            account_name=ln.account_name,
            amount=ln.amount,
            currency=ln.currency,
            status=c.status.value,
            decision=k.decision.value,
            scope3_category=int(k.scope3_category) if k.scope3_category else None,
            factor_id=k.factor_id,
            confidence=k.confidence,
            source=k.source.value,
            rationale=k.rationale,
        )

    def review_line(
        self,
        session: Session,
        run: db.ClassificationRun,
        line_id: str,
        review: classification_schemas.ReviewIn,
    ) -> db.RunLine:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return cast(
            db.RunLine,
            classification_cases.review(
                workspace_repository.ClassificationRepository(session),
                run,
                line_id,
                review,
                known_factor_ids=lambda: {f.factor_id for f in self.registry},
                now=lambda: datetime.now(UTC),
            ),
        )

    def export_run(
        self, session: Session, run: db.ClassificationRun, body: classification_schemas.ExportIn
    ) -> classification_schemas.ExportOut:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return classification_schemas.ExportOut.model_validate(
            classification_cases.export(
                run,
                body,
                create_inventory=partial(self.create_inventory, session),
                prune=lambda: self._prune(session),
            )
        )

    # -- disclosure ------------------------------------------------------------------------------
    @staticmethod
    def _period(row: db.Inventory) -> Period:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return reporting_cases.period(row)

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
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return reporting_cases.build(
            row,
            lookup=lambda value: self.get_inventory(session, value),
            period_for=lambda value: self._period(cast(db.Inventory, value)),
            framework=framework,
            prior_id=prior_id,
            base_id=base_id,
            net_revenue=net_revenue,
            revenue_currency=revenue_currency,
            ets_share=ets_share,
            grid_mix=grid_mix,
        )

    # -- pathways --------------------------------------------------------------------------------
    def pathway(self, row: db.Inventory, scenario: Scenario) -> planning_schemas.PathwayOut:
        """Retain the existing pathway transport/composition boundary."""
        inventory, result = self._run_pathway(row, scenario)
        out = planning_schemas.PathwayOut.model_validate(dataclasses.asdict(result))
        e1_4 = targets.build(inventory, scenario, result, row.reporting_year)
        out.e1_4 = planning_schemas.TargetsOut.model_validate(e1_4.as_dict())
        return out

    def targets(self, row: db.Inventory, scenario: Scenario) -> targets.TargetDisclosure:
        """Retain the existing targets transport/composition boundary."""
        inventory, result = self._run_pathway(row, scenario)
        return targets.build(inventory, scenario, result, row.reporting_year)

    @staticmethod
    def _run_pathway(row: db.Inventory, scenario: Scenario) -> tuple[Inventory, PathwayResult]:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return reporting_cases.pathway(row, scenario)

    def demo_scenario(self) -> Scenario:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return demo_cases.scenario(self._demo_file, lambda path: path.read_text(encoding="utf-8"))

    # -- demo -----------------------------------------------------------------------------------
    def _demo_file(self, name: str) -> Path | None:
        d = self.settings.demo_dir
        if d is None or not any(n.startswith("desnz") for n in self.settings.datasets):
            return None
        p = d / name
        return p if p.is_file() else None

    def load_demo(self, session: Session) -> workspace_schemas.DemoOut:
        """Temporary live composition/projection adapter; final ownership is Steps 12/13."""
        return workspace_schemas.DemoOut.model_validate(
            demo_cases.load(
                workspace_repository.DemoRepository(session),
                find=self._demo_file,
                create_inventory=partial(self.create_inventory, session),
                create_run=partial(self.create_run, session),
                read_activities=lambda path: read_activities(path),
                read_bytes=lambda path: path.read_bytes(),
            )
        )
