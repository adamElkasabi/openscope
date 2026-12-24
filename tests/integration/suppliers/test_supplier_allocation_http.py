"""Original allocation HTTP assertions, relocated without changing test bodies."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from tests.support.builders.suppliers import (
    accepted,
    allocation,
    build_setup,
    headers,
    inventory,
    invite,
    submission,
)
from tests.support.contracts.types import SupplierSetup
from tests.support.framework.resources import release_application_test_resources


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[SupplierSetup]:
    try:
        yield build_setup(tmp_path)
    finally:
        release_application_test_resources()


def test_allocation_preview_replacement_duplicate_guard_and_reversal(setup: SupplierSetup) -> None:
    _, _, a, b, _, _, _ = setup
    invitation, _, _, row = accepted(setup)
    rid = row["id"]
    original = inventory(a)
    iid = original["id"]
    body = allocation(iid, row["current_submission_id"])
    before = a.get(f"/api/inventories/{iid}").json()
    preview = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body)
    assert preview.status_code == 200, preview.text
    # Independent reference: (100 + 20) × .1 = 12 t, regardless of assurance checkbox.
    assert preview.json()["allocated_tco2e"] == 12
    assert preview.json()["added"]["result"]["data_quality_score"] == 3
    assert preview.json()["added"]["result"]["method"] == "estimated"
    assert a.get(f"/api/inventories/{iid}").json() == before
    assert (
        b.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body).status_code == 404
    )
    applied = a.post(
        f"/api/supplier-requests/{rid}/incorporation",
        json={**body, "preview_token": preview.json()["preview_token"]},
    )
    assert applied.status_code == 201, applied.text
    result = applied.json()
    new_id = result["inventory_id"]
    assert new_id != iid and a.get(f"/api/inventories/{iid}").json() == before
    lines = a.get(f"/api/inventories/{new_id}/lines").json()
    assert len(lines) == 1 and lines[0]["co2e_kg"] == 12000
    assert a.get(f"/api/inventories/{new_id}").json()["total_tco2e"] == 12
    assert a.delete(f"/api/inventories/{iid}").status_code == 409
    assert a.delete(f"/api/inventories/{new_id}").status_code == 409
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/incorporation",
            json={**body, "preview_token": preview.json()["preview_token"]},
        ).status_code
        == 409
    )
    changed = {**body, "inventory_id": new_id, "replace_activity_ids": []}
    assert (
        a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=changed).status_code
        == 409
    )
    reversed = a.post(
        f"/api/supplier-requests/{rid}/incorporation/reverse",
        json=dict(
            inventory_id=new_id,
            incorporation_event_id=result["incorporation_event_id"],
            reason="Allocation evidence was revised after approval",
        ),
    )
    assert reversed.status_code == 201, reversed.text
    restored_id = reversed.json()["inventory_id"]
    restored = a.get(f"/api/inventories/{restored_id}/lines").json()
    baseline = a.get(f"/api/inventories/{iid}/lines").json()
    assert restored == baseline
    assert a.get(f"/api/inventories/{new_id}").json()["total_tco2e"] == 12
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/incorporation/reverse",
            json=dict(
                inventory_id=restored_id,
                incorporation_event_id=result["incorporation_event_id"],
                reason="Duplicate reversal must be rejected",
            ),
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "field,value,status",
    [
        ("allocation_share", 0, 422),
        ("allocation_share", 1.1, 422),
        ("category", 15, 422),
        ("period_end", "2025-06-30", 422),
        ("scope2_basis", "bogus", 422),
        ("replace_activity_ids", ["missing"], 422),
        ("replace_activity_ids", ["old", "old"], 422),
        ("submission_id", 999999, 409),
        ("allocation_basis", "", 422),
    ],
)
def test_incorporation_invalid_boundaries_and_allocations(
    setup: SupplierSetup, field: str, value: object, status: int
) -> None:
    _, _, a, _, _, _, _ = setup
    _, _, _, row = accepted(setup)
    inv = inventory(a)
    body = allocation(inv["id"], row["current_submission_id"])
    body[field] = value
    r = a.post(f"/api/supplier-requests/{row['id']}/incorporation/preview", json=body)
    assert r.status_code == status, r.text


def test_stale_preview_and_market_scope3_selection(setup: SupplierSetup) -> None:
    _, _, a, _, _, _, _ = setup
    _, _, _, row = accepted(setup)
    inv = inventory(a)
    rid = row["id"]
    body = allocation(inv["id"], row["current_submission_id"])
    token = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body).json()[
        "preview_token"
    ]
    body["scope2_basis"] = "market_based"
    body["include_supplier_scope3"] = True
    r = a.post(f"/api/supplier-requests/{rid}/incorporation", json={**body, "preview_token": token})
    assert r.status_code == 409
    preview = a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body)
    assert preview.json()["allocated_tco2e"] == 61  # (100 + 10 + 500) × .1, once only


def test_no_evidence_and_legacy_period_cannot_reach_inventory(setup: SupplierSetup) -> None:
    _, _, a, _, p, _, _ = setup
    invitation = invite(a)
    h = headers(invitation)
    rid = invitation["id"]
    payload = submission([])
    payload.pop("period_start")
    payload.pop("period_end")
    payload.pop("boundary_description")
    assert p.post("/api/supplier-portal/request", json=payload, headers=h).status_code == 200
    row = a.get("/api/supplier-requests").json()[0]
    assert (
        a.post(
            f"/api/supplier-requests/{rid}/review",
            json=dict(decision="accepted", note="Legacy review without inventory approval"),
        ).status_code
        == 200
    )
    inv = inventory(a)
    body = allocation(inv["id"], row["current_submission_id"])
    assert (
        a.post(f"/api/supplier-requests/{rid}/incorporation/preview", json=body).status_code == 422
    )


def test_gwp_mismatch_rejected_without_inventing_aggregate_conversion(setup: SupplierSetup) -> None:
    settings, app, a, b, p, ua, ub = setup
    _, _, _, row = accepted(setup)
    inv = inventory(a)
    with app.state.database.sessions() as s:
        db__sessions.bind_tenant(s, ua["workspace_id"])
        i = s.get(db__models.Inventory, inv["id"])
        i.gwp_set = "AR5"
        s.commit()
    r = a.post(
        f"/api/supplier-requests/{row['id']}/incorporation/preview",
        json=allocation(inv["id"], row["current_submission_id"]),
    )
    assert r.status_code == 422 and "GWP" in r.text
