"""Period closure, restatement, evidence, recalculation and auditor-role HTTP behaviour."""

from fastapi.testclient import TestClient

from tests.support.builders.api.client import client as client
from tests.support.builders.api.constants import EX
from tests.support.builders.api.upload import upload
from tests.support.contracts.middleware_contracts import probe

METHODOLOGY = "openscope-accounting-2026.1"


def test_locked_year_blocks_deletion_and_requires_restatement(client: TestClient) -> None:
    first = upload(
        client, EX / "uk_demo_activities.csv", name="FY25", gwp_set="AR5", reporting_year=2025
    )
    assert first.status_code == 201, first.text
    original_id = first.json()["id"]
    assert first.json()["created_by"] == "shared-mode"

    assert client.get("/api/periods").json() == {"locks": [], "restatements": []}

    lock = client.post("/api/periods/2025/lock", json={"note": "Board signed off"})
    assert lock.status_code == 201, lock.text
    assert lock.json()["year"] == 2025
    assert lock.json()["note"] == "Board signed off"
    assert lock.json()["actor"] == "shared-mode"
    assert lock.json()["methodology_version"] == METHODOLOGY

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
    (record,) = periods["restatements"]
    assert record["year"] == 2025
    assert record["original_inventory_id"] == original_id
    assert record["replacement_inventory_id"] == replacement_id
    assert record["reason"] == "Meter reading correction"
    assert record["actor"] == "shared-mode"
    assert record["trigger"] == "restatement"
    assert record["methodology_version"] == METHODOLOGY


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


def test_every_figure_pins_its_factor_record(client: TestClient) -> None:
    created = upload(
        client, EX / "uk_demo_activities.csv", name="Evidence", gwp_set="AR6", reporting_year=2025
    )
    assert created.status_code == 201, created.text
    lines = client.get(f"/api/inventories/{created.json()['id']}/lines").json()
    assert lines
    for line in lines:
        evidence = line["evidence"]
        assert evidence is not None
        assert evidence["methodology_version"] == METHODOLOGY
        assert evidence["factor_dataset"]
        digest = evidence["factor_record_sha256"]
        assert len(digest) == 64 and int(digest, 16) >= 0


def test_assurance_bundle_is_stable_and_complete(client: TestClient) -> None:
    created = upload(
        client, EX / "uk_demo_activities.csv", name="Bundle", gwp_set="AR5", reporting_year=2024
    )
    assert created.status_code == 201, created.text
    inventory_id = created.json()["id"]
    assert client.post("/api/periods/2024/lock", json={"note": "filed"}).status_code == 201

    first = client.get("/api/periods/2024/assurance")
    assert first.status_code == 200, first.text
    bundle = first.json()
    assert bundle["year"] == 2024
    assert bundle["locked"] is True
    assert bundle["methodology_version"] == METHODOLOGY
    assert [row["id"] for row in bundle["inventories"]] == [inventory_id]
    assert bundle["inventories"][0]["created_by"] == "shared-mode"
    assert all(line["evidence"] for line in bundle["inventories"][0]["lines"])

    second = client.get("/api/periods/2024/assurance").json()
    assert second["sha256"] == bundle["sha256"], "same evidence must digest the same"
    assert second["generated_at"] >= bundle["generated_at"]

    # a restatement changes the evidence, so it must change the digest
    assert (
        upload(
            client,
            EX / "uk_demo_activities.csv",
            name="Bundle restated",
            gwp_set="AR5",
            reporting_year=2024,
            restatement_reason="corrected",
        ).status_code
        == 201
    )
    assert client.get("/api/periods/2024/assurance").json()["sha256"] != bundle["sha256"]


def test_recalculation_reruns_stored_activities(client: TestClient) -> None:
    created = upload(
        client, EX / "uk_demo_activities.csv", name="FY23", gwp_set="AR6", reporting_year=2023
    )
    assert created.status_code == 201, created.text
    previous_id = created.json()["id"]
    original_total = created.json()["total_tco2e"]

    response = client.post(
        f"/api/inventories/{previous_id}/recalculations",
        json={"reason": "Cornerstone EEIO factor refresh"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["previous_inventory_id"] == previous_id
    assert body["inventory"]["id"] != previous_id
    assert body["inventory"]["source"] == "recalculation"
    assert body["inventory"]["reporting_year"] == 2023
    assert body["inventory"]["total_tco2e"] == original_total
    assert body["delta_tco2e"] == 0
    assert body["changed_lines"] == 0

    # the re-run is a recorded event, and the original figures are untouched
    record = client.get("/api/periods").json()["restatements"][-1]
    assert record["trigger"] == "recalculation"
    assert record["original_inventory_id"] == previous_id
    assert record["replacement_inventory_id"] == body["inventory"]["id"]
    assert record["reason"] == "Cornerstone EEIO factor refresh"
    assert client.get(f"/api/inventories/{previous_id}").json()["total_tco2e"] == original_total


def test_auditor_role_reads_but_cannot_write() -> None:
    base = {
        "kind": "auth",
        "role": "auditor",
        "headers": {"cookie": "openscope_session=synthetic-token"},
    }
    read = probe({**base, "method": "GET", "path": "/api/periods"})
    bundle = probe({**base, "method": "GET", "path": "/api/periods/2025/assurance"})
    write = probe({**base, "method": "POST", "path": "/api/periods/2025/lock"})
    assert read["response"]["status"] == 200, read
    assert bundle["response"]["status"] == 200, bundle
    assert write["response"]["status"] == 403, write
