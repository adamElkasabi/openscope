"""Entity/consolidation feature HTTP projection and adapter composition; no SQL or rules."""

from __future__ import annotations

from typing import cast

from sqlalchemy.orm import Session

import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope.infrastructure.persistence.sqlalchemy import entities as entity_repository
from openscope.interfaces.api.schemas import consolidation as consolidation_schemas
from openscope.workspace.application import consolidation as consolidation_cases
from openscope.workspace.application.errors import Conflict as Conflict
from openscope.workspace.application.ports import EntityRow


class Consolidation:
    """Consumed entity-registry and roll-up boundary over native application use cases."""

    @staticmethod
    def create_entity(
        session: Session, draft: consolidation_cases.EntityDraft, *, actor: str = ""
    ) -> db__models.Entity:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.Entity,
            consolidation_cases.create(
                entity_repository.EntityRepository(session), draft, actor=actor
            ),
        )

    @staticmethod
    def entities_out(session: Session) -> list[consolidation_schemas.EntityOut]:
        """Retain the existing entity out transport/composition boundary."""
        rows = entity_repository.EntityRepository(session).entities()
        return [
            consolidation_schemas.EntityOut(
                id=row.id,
                code=row.code,
                name=row.name,
                kind=row.kind,
                parent_code=row.parent_code,
                active_from_year=row.active_from_year,
                active_to_year=row.active_to_year,
                created_by=row.created_by,
                created_at=row.created_at,
            )
            for row in rows
        ]

    @staticmethod
    def consolidated(session: Session, year: int) -> consolidation_schemas.ConsolidationOut:
        """Project one year's roll-up over the tenant's entities and inventories."""
        entities: list[EntityRow] = cast(
            list[EntityRow], entity_repository.EntityRepository(session).entities()
        )
        inventories = entity_repository.ConsolidationRepository(session).inventories(year)
        rolled = consolidation_cases.consolidate(entities, inventories, year)
        return consolidation_schemas.ConsolidationOut(
            year=rolled.year,
            total_tco2e=rolled.total_tco2e,
            by_scope={str(scope): value for scope, value in rolled.by_scope.items()},
            by_entity=dict(rolled.by_entity),
            sites=[
                consolidation_schemas.SiteTotalOut(
                    site=row.site,
                    entity_code=row.entity_code,
                    tco2e=row.tco2e,
                    lines=row.lines,
                )
                for row in rolled.sites
            ],
            unmapped_sites=list(rolled.unmapped_sites),
            unmapped_tco2e=rolled.unmapped_tco2e,
            duplicates=[
                consolidation_schemas.DuplicateOut(
                    activity_id=row.activity_id,
                    inventory_ids=list(row.inventory_ids),
                    tco2e=row.tco2e,
                )
                for row in rolled.duplicates
            ],
            duplicate_tco2e=rolled.duplicate_tco2e,
            eliminations=[
                consolidation_schemas.EliminationOut(
                    activity_id=row.activity_id,
                    supplier=row.supplier,
                    counterparty_code=row.counterparty_code,
                    entity_code=row.entity_code,
                    tco2e=row.tco2e,
                    scope=row.scope,
                )
                for row in rolled.eliminations
            ],
            eliminated_tco2e=rolled.eliminated_tco2e,
            group_tco2e=rolled.group_tco2e,
            hierarchy=[
                consolidation_schemas.EntityTotalOut(
                    code=row.code,
                    own_tco2e=row.own_tco2e,
                    subtree_tco2e=row.subtree_tco2e,
                )
                for row in rolled.hierarchy
            ],
            inventory_ids=list(rolled.inventory_ids),
        )
