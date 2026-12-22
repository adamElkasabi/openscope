"""Classification feature HTTP projection and adapter composition; no business or SQL policy."""

from __future__ import annotations

from datetime import UTC, datetime
from functools import partial
from typing import cast

from sqlalchemy.orm import Session

import openscope.infrastructure.persistence.sqlalchemy.models as db__models
from openscope import classify as cl
from openscope.classify.application.classify_ledger import (
    PipelineConfig,
    classify_ledger,
)
from openscope.classify.domain.memory import SupplierMemory
from openscope.infrastructure.ai.anthropic import LLMClassifier
from openscope.infrastructure.files import workspace_uploads as upload_files
from openscope.infrastructure.files.classification_ledger import read_ledger
from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.infrastructure.persistence.sqlalchemy import workspace as workspace_repository
from openscope.interfaces.api.schemas import classification as classification_schemas
from openscope.interfaces.api.workspace.catalog import Catalog
from openscope.interfaces.api.workspace.inventories import Inventories
from openscope.interfaces.api.workspace.retention import Retention
from openscope.shared.errors import OpenScopeError
from openscope.workspace.application import classification as classification_cases
from openscope.workspace.application.errors import NotFound as NotFound


class Classification:
    """Consumed classification transport boundary over native application use cases."""

    def __init__(self, catalog: Catalog, inventories: Inventories, retention: Retention) -> None:
        """Compose existing classification and inventory use cases over borrowed sessions."""
        self.catalog, self.inventories, self.retention = catalog, inventories, retention
        self.settings = catalog.settings

    def _memory(self, session: Session) -> SupplierMemory:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return workspace_repository.ClassificationRepository(session).memory()

    def _save_memory(self, session: Session, memory: SupplierMemory) -> None:
        """Adapt the existing feature use case and its explicit HTTP projection."""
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
    ) -> db__models.ClassificationRun:
        """Adapt the existing feature use case and its explicit HTTP projection."""

        def llm_factory() -> LLMClassifier:
            """Retain the existing llm factory transport/composition boundary."""
            if not self.catalog.llm_available():
                raise OpenScopeError("Claude classification is not enabled on this server")
            return LLMClassifier.from_env(self.catalog.spend_factors, model=self.settings.llm_model)

        return cast(
            db__models.ClassificationRun,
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
                check_name=self.retention._check_name,
                read=lambda value, currency: upload_files.read_csv(
                    value,
                    save=lambda data: _save_upload(data),
                    read=lambda path: read_ledger(path, default_currency=currency),
                ),
                llm_factory=llm_factory,
                classify=lambda lines, memory, llm, threshold: classify_ledger(
                    lines, self.catalog.rules, memory, llm, PipelineConfig(threshold=threshold)
                ),
                prune=lambda: self.retention._prune(session),
            ),
        )

    @staticmethod
    def _run_line_row(c: cl.ClassifiedLine) -> db__models.RunLine:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return workspace_repository.run_line_row(c)

    @staticmethod
    def get_run(session: Session, run_id: int) -> db__models.ClassificationRun:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.ClassificationRun,
            classification_cases.lookup(
                workspace_repository.ClassificationRepository(session), run_id
            ),
        )

    @staticmethod
    def run_out(
        session: Session, run: db__models.ClassificationRun
    ) -> classification_schemas.RunOut:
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
    def run_line_out(row: db__models.RunLine) -> classification_schemas.RunLineOut:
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
        run: db__models.ClassificationRun,
        line_id: str,
        review: classification_schemas.ReviewIn,
    ) -> db__models.RunLine:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return cast(
            db__models.RunLine,
            classification_cases.review(
                workspace_repository.ClassificationRepository(session),
                run,
                line_id,
                review,
                known_factor_ids=lambda: {f.factor_id for f in self.catalog.registry},
                now=lambda: datetime.now(UTC),
            ),
        )

    def export_run(
        self,
        session: Session,
        run: db__models.ClassificationRun,
        body: classification_schemas.ExportIn,
    ) -> classification_schemas.ExportOut:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return classification_schemas.ExportOut.model_validate(
            classification_cases.export(
                run,
                body,
                create_inventory=partial(self.inventories.create_inventory, session),
                prune=lambda: self.retention._prune(session),
            )
        )
