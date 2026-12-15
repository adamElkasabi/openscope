"""Real borrowed-session failure fences; rollback before commit, durability after commit."""

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from support_identity_workflows import synthetic_hash, synthetic_matches
from support_resources import release_application_test_resources
from support_suppliers import (
    accepted,
    allocation,
    build_setup,
    headers,
    inventory,
    invite,
    submission,
)
from support_types import SupplierSetup

from openscope.api import auth, db
from openscope.api import supplier_engagement as legacy
from openscope.api.supplier_composition import context
from openscope.api.supplier_errors import supplier_errors, supplier_errors_from_legacy
from openscope.suppliers.application import commands, incorporation, requests, submissions
from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    with (
        patch.object(auth, "password_hash", synthetic_hash),
        patch.object(auth, "password_matches", synthetic_matches),
    ):
        result = build_setup(tmp_path)
        try:
            yield result
        finally:
            result[1].state.database.engine.dispose()
            release_application_test_resources()


@pytest.mark.parametrize("failure", ["event", "commit", "projection"])
def test_invite_failure_boundaries_preserve_atomicity_and_post_commit_durability(
    setup: SupplierSetup, failure: str
) -> None:
    config, app, _, _, _, user, _ = setup
    database = app.state.database
    original = RuntimeError("synthetic failure")
    with pytest.raises(RuntimeError) as error, database.sessions() as session:
        db.bind_tenant(session, user["workspace_id"])
        deps = context(session, app.state.service, config, legacy=legacy)
        target, method = (
            (session, "commit")
            if failure == "commit"
            else (legacy, "event" if failure == "event" else "supplier_out")
        )
        with patch.object(target, method, side_effect=original):
            requests.invite(
                deps,
                commands.Invite("Synthetic", "s@example.test", 2025, 2, "email"),
                lambda: "reviewer",
            )
    assert error.value is original
    with database.sessions() as session:
        db.bind_tenant(session, user["workspace_id"])
        expected = 1 if failure == "projection" else 0
        for model in [db.SupplierRequest, db.SupplierCapability, db.SupplierEvent, db.MailOutbox]:
            assert session.scalar(select(func.count()).select_from(model)) == expected
        if expected:
            row = session.scalar(select(db.SupplierRequest))
            assert row is not None and row.status == "invited" and row.version == 2


def test_review_commit_failure_rolls_back_state_version_and_append_only_event(
    setup: SupplierSetup,
) -> None:
    config, app, owner, _, portal, user, _ = setup
    invitation = invite(owner)
    assert (
        portal.post(
            "/api/supplier-portal/request", headers=headers(invitation), json=submission([])
        ).status_code
        == 200
    )
    row = owner.get("/api/supplier-requests").json()[0]
    with (
        pytest.raises(RuntimeError, match="synthetic commit"),
        app.state.database.sessions() as session,
    ):
        db.bind_tenant(session, user["workspace_id"])
        deps = context(session, app.state.service, config, legacy=legacy)
        with patch.object(session, "commit", side_effect=RuntimeError("synthetic commit")):
            submissions.review(
                deps,
                row["id"],
                commands.Review(
                    "accepted", "Reviewed", row["current_submission_id"], row["version"]
                ),
                lambda: "reviewer",
            )
    with app.state.database.sessions() as session:
        db.bind_tenant(session, user["workspace_id"])
        stored = session.get(db.SupplierRequest, row["id"])
        assert stored is not None
        assert (
            stored.status == "submitted"
            and stored.review is None
            and stored.version == row["version"]
        )
        assert [
            event.kind
            for event in session.scalars(select(db.SupplierEvent).order_by(db.SupplierEvent.id))
        ] == ["invited", "submission"]


@pytest.mark.parametrize("failure", ["event", "commit"])
def test_apply_failure_rolls_back_snapshot_state_link_and_event(
    setup: SupplierSetup, failure: str
) -> None:
    config, app, owner, _, _, user, _ = setup
    _, _, _, row = accepted(setup)
    baseline = inventory(owner)
    body = allocation(baseline["id"], row["current_submission_id"])
    token = owner.post(
        f"/api/supplier-requests/{row['id']}/incorporation/preview", json=body
    ).json()["preview_token"]
    with (
        pytest.raises(RuntimeError, match="synthetic apply"),
        app.state.database.sessions() as session,
    ):
        db.bind_tenant(session, user["workspace_id"])
        deps = context(session, app.state.service, config, legacy=legacy)
        target, method = (session, "commit") if failure == "commit" else (legacy, "event")
        with patch.object(target, method, side_effect=RuntimeError("synthetic apply")):
            incorporation.apply(
                deps,
                row["id"],
                commands.Allocation(baseline["id"], body),
                token,
                lambda: "reviewer",
            )
    with app.state.database.sessions() as session:
        db.bind_tenant(session, user["workspace_id"])
        assert session.scalar(select(func.count()).select_from(db.Inventory)) == 1
        assert session.scalar(select(func.count()).select_from(db.SupplierInventoryState)) == 0
        assert session.scalar(select(func.count()).select_from(db.SupplierInventoryLink)) == 0
        assert not session.scalar(
            select(db.SupplierEvent).where(db.SupplierEvent.kind == "inventory.incorporated")
        )
        stored = session.get(db.SupplierRequest, row["id"])
        assert (
            stored is not None and stored.version == row["version"] and stored.status == "accepted"
        )


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        (SupplierFailureKind.INVALID, 422),
        (SupplierFailureKind.MISSING, 404),
        (SupplierFailureKind.CONFLICT, 409),
        (SupplierFailureKind.FORBIDDEN, 403),
        (SupplierFailureKind.UNAVAILABLE, 503),
    ],
)
def test_supplier_failure_mapping_round_trip(kind: SupplierFailureKind, status: int) -> None:
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as http, supplier_errors():
        raise SupplierFailure(kind, "original detail")
    assert http.value.status_code == status and http.value.detail == "original detail"
    with pytest.raises(SupplierFailure) as app, supplier_errors_from_legacy():
        raise http.value
    assert app.value.kind is kind and app.value.detail == "original detail"


def test_unknown_http_and_runtime_failures_are_not_reclassified() -> None:
    from fastapi import HTTPException

    original = HTTPException(418, "unexpected")
    with pytest.raises(HTTPException) as error, supplier_errors_from_legacy():
        raise original
    assert error.value is original
    failure = RuntimeError("unexpected")
    with pytest.raises(RuntimeError) as runtime, supplier_errors():
        raise failure
    assert runtime.value is failure
