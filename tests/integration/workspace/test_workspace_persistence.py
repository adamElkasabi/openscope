"""Real SQLite transaction ownership and partial-failure behavior through consumed use cases."""

from collections.abc import Iterator, Sequence
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy import select

from openscope.classify.domain.memory import MemoryEntry, SupplierMemory
from openscope.classify.domain.models import Classification, Decision, LedgerLine
from openscope.infrastructure.ai.anthropic import Usage
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant
from openscope.infrastructure.persistence.sqlalchemy.workspace import (
    ClassificationRepository,
    InventoryRepository,
    RetentionRepository,
)
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.schemas import classification as schemas__classification
from openscope.interfaces.api.workspace.composition import create_workspace
from openscope.workspace.application import retention
from tests.support.contracts.service_contracts import ACTIVITIES, LEDGER


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    value = Database(f"sqlite:///{tmp_path / 'workspace.db'}")
    try:
        yield value
    finally:
        value.engine.dispose()


@pytest.mark.parametrize("kind", ["inventory", "run", "memory"])
def test_native_staging_does_not_commit_and_session_close_rolls_back(
    database: Database, kind: str
) -> None:
    with database.sessions() as session:
        bind_tenant(session, "synthetic")
        if kind == "inventory":
            InventoryRepository(session).stage(
                name="Synthetic",
                source="upload",
                gwp_set="AR6",
                reporting_year=2025,
                summary={},
                errors=[],
                results=[],
                activities={},
            )
        elif kind == "run":
            ClassificationRepository(session).stage(
                name="Synthetic", threshold=0.85, used_llm=False, llm_usage={}, classified=[]
            )
        else:
            ClassificationRepository(session).save_memory(
                SupplierMemory(
                    {
                        "synthetic": MemoryEntry(
                            decision=Decision.EXCLUDE,
                            reviewer="Synthetic",
                            reviewed_at="2025-01-01",
                        )
                    }
                )
            )
        session.flush()
    with database.sessions() as session:
        bind_tenant(session, "synthetic")
        for model in [db.Inventory, db.ClassificationRun, db.SupplierMemoryRow]:
            assert list(session.scalars(select(model))) == []


def test_review_line_audit_and_memory_roll_back_together_on_persistence_failure(
    database: Database,
) -> None:
    service = create_workspace(Settings(datasets=[]))
    with database.sessions() as session:
        bind_tenant(session, "synthetic")
        run = service.classification.create_run(
            session, LEDGER, name="Synthetic", threshold=0.85, use_llm=False, currency=None
        )
        original = run.lines[0].data.copy()
        with (
            patch.object(
                ClassificationRepository,
                "save_memory",
                side_effect=RuntimeError("synthetic memory failure"),
            ),
            pytest.raises(RuntimeError, match="synthetic memory failure"),
        ):
            service.classification.review_line(
                session,
                run,
                "a",
                schemas__classification.ReviewIn(reviewer="Synthetic", action="exclude"),
            )
    with database.sessions() as session:
        bind_tenant(session, "synthetic")
        row = ClassificationRepository(session).line(run.id, "a")
        assert row is not None and row.data == original
        assert list(session.scalars(select(db.AuditEntry))) == []
        assert list(session.scalars(select(db.SupplierMemoryRow))) == []


@pytest.mark.parametrize("kind", ["inventory", "run"])
def test_post_creation_prune_failure_does_not_undo_original_prior_commit(
    database: Database, kind: str
) -> None:
    service = create_workspace(Settings(datasets=[]))
    with (
        database.sessions() as session,
        patch.object(service.retention, "_prune", side_effect=RuntimeError("synthetic prune")),
        pytest.raises(RuntimeError, match="synthetic prune"),
    ):
        bind_tenant(session, "synthetic")
        if kind == "inventory":
            service.inventories.create_inventory_from_csv(
                session, ACTIVITIES, name="Synthetic", gwp_set="AR6", reporting_year=2025
            )
        else:
            service.classification.create_run(
                session, LEDGER, name="Synthetic", threshold=0.85, use_llm=False, currency=None
            )
    with database.sessions() as session:
        bind_tenant(session, "synthetic")
        rows = list(
            session.scalars(select(db.Inventory if kind == "inventory" else db.ClassificationRun))
        )
        assert len(rows) == 1


def test_retention_keeps_demo_and_latest_visitor_with_original_tenant_boundary(
    database: Database,
) -> None:
    for tenant in ["a", "b"]:
        with database.sessions() as session:
            bind_tenant(session, tenant)
            for index in range(3):
                InventoryRepository(session).stage(
                    name=f"Synthetic {index}",
                    source="demo" if index == 0 else "upload",
                    gwp_set="AR6",
                    reporting_year=2025,
                    summary={},
                    errors=[],
                    results=[],
                    activities={},
                )
                ClassificationRepository(session).stage(
                    name="Demo: Synthetic" if index == 0 else f"Synthetic {index}",
                    threshold=0.85,
                    used_llm=False,
                    llm_usage={},
                    classified=[],
                )
            session.commit()
    with database.sessions() as session:
        bind_tenant(session, "a")
        retention.prune(
            RetentionRepository(session),
            configuration=SimpleNamespace(public_demo=True, demo_max_uploads=1),
        )
    for tenant, expected in [("a", 2), ("b", 3)]:
        with database.sessions() as session:
            bind_tenant(session, tenant)
            assert len(InventoryRepository(session).listing()) == expected
            assert len(ClassificationRepository(session).listing()) == expected


def test_service_retains_live_configuration_instead_of_snapshotting_retention(
    database: Database,
) -> None:
    settings = Settings(datasets=[], public_demo=False, demo_max_uploads=0)
    service = create_workspace(settings)
    with database.sessions() as session:
        service.inventories.create_inventory_from_csv(
            session, ACTIVITIES, name="Synthetic", gwp_set="AR6", reporting_year=2025
        )
        assert len(InventoryRepository(session).listing()) == 1
        settings.public_demo = True
        service.retention._prune(session)
        assert list(InventoryRepository(session).listing()) == []


def test_service_llm_composition_uses_real_pipeline_and_preserves_usage_without_network(
    database: Database,
) -> None:
    class SyntheticClassifier:
        model = "synthetic"
        usage = Usage(requests=2, input_tokens=5, failed_batches=["synthetic failure"])

        def classify(self, lines: Sequence[LedgerLine]) -> dict[str, Classification]:
            return {}

    service = create_workspace(Settings(datasets=[]))
    with (
        database.sessions() as session,
        patch.object(service.catalog, "llm_available", return_value=True),
        patch(
            "openscope.interfaces.api.workspace.classification.LLMClassifier.from_env",
            return_value=SyntheticClassifier(),
        ),
    ):
        row = service.classification.create_run(
            session, LEDGER, name="Synthetic", threshold=0.85, use_llm=True, currency=None
        )
        assert row.used_llm and len(row.lines) == 2
        assert row.llm_usage == {
            "model": "synthetic",
            "requests": 2,
            "input_tokens": 5,
            "cache_read_input_tokens": 0,
            "output_tokens": 0,
            "failed_batches": ["synthetic failure"],
        }
