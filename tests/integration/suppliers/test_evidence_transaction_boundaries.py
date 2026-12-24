"""Real-session evidence quota/blob/event atomicity, including post-commit failures."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import func, select

from openscope.composition.suppliers import evidence_context
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.persistence.sqlalchemy import (
    supplier_workflows as legacy__supplier_workflows,
)
from openscope.infrastructure.security import passwords as auth__passwords
from openscope.suppliers.application import evidence
from tests.support.builders.suppliers import build_setup, headers, invite, upload
from tests.support.contracts.identity_workflows import synthetic_hash, synthetic_matches
from tests.support.contracts.types import SupplierSetup
from tests.support.framework.resources import release_application_test_resources


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    with (
        patch.object(auth__passwords, "password_hash", synthetic_hash),
        patch.object(auth__passwords, "password_matches", synthetic_matches),
    ):
        result = build_setup(tmp_path)
        try:
            yield result
        finally:
            result[1].state.database.engine.dispose()
            release_application_test_resources()


@pytest.mark.parametrize("failure", ["event", "commit", "projection"])
def test_upload_failure_boundary_preserves_blob_quota_version_and_event(
    setup: SupplierSetup, failure: str
) -> None:
    settings, app, owner, _, _, user, _ = setup
    invitation = invite(owner)
    with (
        pytest.raises(RuntimeError, match="synthetic boundary"),
        app.state.database.sessions() as session,
    ):
        db__sessions.bind_tenant(session, user["workspace_id"])
        row = session.get(db__models.SupplierRequest, invitation["id"])
        assert row is not None
        deps = evidence_context(session, app.state.service, settings)
        stream = SimpleNamespace(
            read=AsyncMock(return_value=b"private evidence"),
            filename="report.txt",
            content_type="text/plain",
        )
        target, method = (
            (session, "commit")
            if failure == "commit"
            else (legacy__supplier_workflows, "event" if failure == "event" else "evidence_out")
        )
        with patch.object(target, method, side_effect=RuntimeError("synthetic boundary")):
            asyncio.run(evidence.upload(deps, row, stream))
    with app.state.database.sessions() as session:
        db__sessions.bind_tenant(session, user["workspace_id"])
        expected = int(failure == "projection")
        assert (
            session.scalar(select(func.count()).select_from(db__models.SupplierEvidence))
            == expected
        )
        assert (
            session.scalar(select(func.count()).select_from(db__models.SupplierQuota)) == expected
        )
        assert (
            session.scalar(select(func.count()).select_from(db__models.SupplierEvent))
            == 1 + expected
        )
        row = session.get(db__models.SupplierRequest, invitation["id"])
        assert row is not None and row.version == invitation["version"] + expected
        if expected:
            quota = session.get(db__models.SupplierQuota, user["workspace_id"])
            file = session.scalar(select(db__models.SupplierEvidence))
            assert quota is not None and quota.size_bytes == len(b"private evidence")
            assert (
                file is not None and file.ciphertext and b"private evidence" not in file.ciphertext
            )


@pytest.mark.parametrize("failure", ["event", "commit"])
def test_failed_withdrawal_rolls_back_ciphertext_quota_and_append_only_event(
    setup: SupplierSetup, failure: str
) -> None:
    settings, app, owner, _, portal, user, _ = setup
    invitation = invite(owner)
    file = upload(portal, headers(invitation)).json()
    with (
        pytest.raises(RuntimeError, match="withdraw boundary"),
        app.state.database.sessions() as session,
    ):
        db__sessions.bind_tenant(session, user["workspace_id"])
        row = session.get(db__models.SupplierRequest, invitation["id"])
        assert row is not None
        deps = evidence_context(session, app.state.service, settings)
        target, method = (
            (session, "commit") if failure == "commit" else (legacy__supplier_workflows, "event")
        )
        with patch.object(target, method, side_effect=RuntimeError("withdraw boundary")):
            evidence.withdraw(deps, row, file["id"])
    with app.state.database.sessions() as session:
        db__sessions.bind_tenant(session, user["workspace_id"])
        stored = session.get(db__models.SupplierEvidence, file["id"])
        quota = session.get(db__models.SupplierQuota, user["workspace_id"])
        assert stored is not None and stored.status == "quarantined" and stored.ciphertext
        assert quota is not None and quota.size_bytes == file["size_bytes"]
        assert session.scalar(select(func.count()).select_from(db__models.SupplierEvent)) == 2


def test_owner_listing_keeps_creation_order_distinct_from_unordered_portal_query(
    setup: SupplierSetup,
) -> None:
    from datetime import UTC, datetime

    _, app, owner, _, portal, user, _ = setup
    invitation = invite(owner)
    h = headers(invitation)
    first = upload(portal, h, b"first").json()
    second = upload(portal, h, b"second").json()
    with app.state.database.sessions() as session:
        db__sessions.bind_tenant(session, user["workspace_id"])
        a = session.get(db__models.SupplierEvidence, first["id"])
        b = session.get(db__models.SupplierEvidence, second["id"])
        assert a is not None and b is not None
        a.created_at, b.created_at = (
            datetime(2025, 2, 1, tzinfo=UTC),
            datetime(2025, 1, 1, tzinfo=UTC),
        )
        session.commit()
    response = owner.get(f"/api/supplier-requests/{invitation['id']}/evidence")
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [second["id"], first["id"]]
