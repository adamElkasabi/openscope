"""Period closure, restatement and auditor-role HTTP behaviour."""

from fastapi.testclient import TestClient

from tests.support.builders.api.client import client as client
from tests.support.builders.api.constants import EX
from tests.support.builders.api.upload import upload
from tests.support.contracts.middleware_contracts import probe


def test_locked_year_blocks_deletion_and_requires_restatement(client: TestClient) -> None:
    first = upload(
        client, EX / "uk_demo_activities.csv", name="FY25", gwp_set="AR5", reporting_year=2025
    )
    assert first.status_code == 201, first.text
    original_id = first.json()["id"]

    assert client.get("/api/periods").json() == {"locks": [], "restatements": []}

    lock = client.post("/api/periods/2025/lock", json={"note": "Board signed off"})
    assert lock.status_code == 201, lock.text
    assert lock.json()["year"] == 2025
    assert lock.json()["note"] == "Board signed off"
    assert lock.json()["actor"] == "shared-mode"

    # a year can only be closed once
    assert client.post("/api/periods/2025/lock", json={}).status_code == 409

    # deleting evidence from a closed year is a conflict, not a silent loss
    assert client.delete(f"/api/inventories/{original_id}").status_code == 409

    # a new calculation in a closed year must say what it restates
    plain = upload(
        client, EX / "uk_demo_activities.csv", name="FY25 again", gwp_set="AR5", reporting_year=2025
    )
    assert plain.status_code == 409
    assert "restatement_reason" in plain.json()["detail"]

    restated = upload(
        client,
        EX / "uk_demo_activities.csv",
        name="FY25 restated",
        gwp_set="AR5",
        reporting_year=2025,
        restatement_reason="Meter reading correction",
    )
    assert restated.status_code == 201, restated.text
    replacement_id = restated.json()["id"]

    periods = client.get("/api/periods").json()
    assert [lock["year"] for lock in periods["locks"]] == [2025]
    assert periods["restatements"] == [
        {
            "year": 2025,
            "original_inventory_id": original_id,
            "replacement_inventory_id": replacement_id,
            "reason": "Meter reading correction",
            "actor": "shared-mode",
            "created_at": periods["restatements"][0]["created_at"],
        }
    ]


def test_unlocked_years_stay_mutable(client: TestClient) -> None:
    created = upload(
        client, EX / "uk_demo_activities.csv", name="FY26", gwp_set="AR5", reporting_year=2026
    )
    assert created.status_code == 201, created.text
    assert client.delete(f"/api/inventories/{created.json()['id']}").status_code == 204
    # a reason without a closed year means nothing, and is rejected rather than ignored
    rejected = upload(
        client,
        EX / "uk_demo_activities.csv",
        name="FY26 restated",
        gwp_set="AR5",
        reporting_year=2026,
        restatement_reason="not a closure",
    )
    assert rejected.status_code == 400


def test_auditor_role_reads_but_cannot_write() -> None:
    base = {
        "kind": "auth",
        "role": "auditor",
        "headers": {"cookie": "openscope_session=synthetic-token"},
    }
    read = probe({**base, "method": "GET", "path": "/api/periods"})
    write = probe({**base, "method": "POST", "path": "/api/periods/2025/lock"})
    assert read["response"]["status"] == 200, read
    assert write["response"]["status"] == 403, write
