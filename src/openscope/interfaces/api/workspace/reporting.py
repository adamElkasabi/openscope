"""Reporting feature HTTP projection and adapter composition; no business or SQL policy."""

from __future__ import annotations

import dataclasses
from typing import cast

from sqlalchemy.orm import Session

import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope.accounting.domain.energy import GridMix
from openscope.accounting.domain.inventory import Inventory
from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.interfaces.api.schemas import planning as planning_schemas
from openscope.interfaces.api.workspace.inventories import Inventories
from openscope.planning.domain import targets
from openscope.planning.domain.models import PathwayResult, Scenario
from openscope.reporting.domain.models import Disclosure, Period
from openscope.workspace.application import reporting as reporting_cases
from openscope.workspace.application.errors import NotFound as NotFound


class Reporting:
    """Consumed reporting transport boundary over native application use cases."""

    def __init__(self, inventories: Inventories) -> None:
        """Compose lookup effects for disclosure and planning projections."""
        self.inventories = inventories

    @staticmethod
    def _period(row: db__models.Inventory) -> Period:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return reporting_cases.period(row)

    def disclosure(
        self,
        session: Session,
        row: db__models.Inventory,
        *,
        framework: str,
        prior_id: int | None = None,
        base_id: int | None = None,
        net_revenue: float | None = None,
        revenue_currency: str | None = None,
        ets_share: float | None = None,
        grid_mix: GridMix | None = None,
    ) -> Disclosure:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return reporting_cases.build(
            row,
            lookup=lambda value: self.inventories.get_inventory(session, value),
            period_for=lambda value: self._period(cast(db__models.Inventory, value)),
            framework=framework,
            prior_id=prior_id,
            base_id=base_id,
            net_revenue=net_revenue,
            revenue_currency=revenue_currency,
            ets_share=ets_share,
            grid_mix=grid_mix,
        )

    def pathway(self, row: db__models.Inventory, scenario: Scenario) -> planning_schemas.PathwayOut:
        """Retain the existing pathway transport/composition boundary."""
        inventory, result = self._run_pathway(row, scenario)
        out = planning_schemas.PathwayOut.model_validate(dataclasses.asdict(result))
        e1_4 = targets.build(inventory, scenario, result, row.reporting_year)
        out.e1_4 = planning_schemas.TargetsOut.model_validate(e1_4.as_dict())
        return out

    def targets(self, row: db__models.Inventory, scenario: Scenario) -> targets.TargetDisclosure:
        """Retain the existing targets transport/composition boundary."""
        inventory, result = self._run_pathway(row, scenario)
        return targets.build(inventory, scenario, result, row.reporting_year)

    @staticmethod
    def _run_pathway(
        row: db__models.Inventory, scenario: Scenario
    ) -> tuple[Inventory, PathwayResult]:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return reporting_cases.pathway(row, scenario)
