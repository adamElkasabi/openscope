"""Native workspace use cases against the existing real non-owner RLS fixture."""

import os
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast

import pytest
from sqlalchemy import text

from openscope.classify.application.classify_ledger import classify_ledger
from openscope.classify.domain.models import LedgerLine
from openscope.classify.domain.rules import RuleSet
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant
from openscope.infrastructure.persistence.sqlalchemy.workspace import (
    ClassificationRepository,
    InventoryRepository,
)
from openscope.workspace.application import classification
from tests.support.builders.postgres_isolation.postgres import postgres as postgres
from tests.support.contracts.types import PostgresSetup

pytestmark = pytest.mark.skipif(
    not os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER"),
    reason="Isolated PostgreSQL test server not configured",
)


@pytest.mark.parametrize("reviewed", [False, True])
def test_native_run_review_memory_audit_and_counts_respect_postgres_rls(
    postgres: PostgresSetup, reviewed: bool
) -> None:
    runtime, _, _ = postgres
    tenant = "native-workspace-" + str(reviewed)
    with runtime.sessions() as session:
        bind_tenant(session, tenant)
        store = ClassificationRepository(session)
        run = classification.create(
            store,
            b"synthetic",
            name="Synthetic",
            threshold=0.85,
            use_llm=False,
            currency=None,
            check_name=lambda name: None,
            read=lambda *args: [
                LedgerLine(
                    line_id="s",
                    supplier="Synthetic",
                    description="Synthetic",
                    amount=-25,
                    currency="USD",
                )
            ],
            llm_factory=lambda: cast(Any, None),
            classify=lambda lines, memory, llm, threshold: classify_ledger(
                lines, RuleSet([]), memory, llm
            ),
            prune=lambda: None,
        )
        if reviewed:
            classification.review(
                store,
                run,
                "s",
                SimpleNamespace(
                    action="exclude",
                    scope3_category=None,
                    factor_id=None,
                    note="synthetic",
                    reviewer="Synthetic",
                ),
                known_factor_ids=lambda: set(),
                now=lambda: datetime(2025, 1, 1, tzinfo=UTC),
            )
        assert store.counts(run.id) == [("excluded" if reviewed else "needs_review", 1, 25.0)]
    for scope in [tenant, "unrelated-workspace"]:
        with runtime.sessions() as session:
            bind_tenant(session, scope)
            assert len(ClassificationRepository(session).listing()) == (1 if scope == tenant else 0)
            count = session.execute(text("SELECT count(*) FROM audit_entries")).scalar_one()
            assert count == int(reviewed and scope == tenant)
            assert InventoryRepository(session).listing() == []
    with runtime.engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM classification_runs")).scalar_one() == 0
