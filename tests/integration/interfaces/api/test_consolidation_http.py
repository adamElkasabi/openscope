"""Entity registry and group consolidation over the real HTTP surface."""

from typing import cast

import pytest
from fastapi.testclient import TestClient

from tests.support.builders.api.client import client as client
from tests.support.builders.api.constants import EX
from tests.support.builders.api.upload import upload


def _entity(client: TestClient, code: str, name: str, **body: object) -> dict[str, object]:
    response = client.post("/api/entities", json={"code": code, "name": name, **body})
    assert response.status_code == 201, response.text
    return cast(dict[str, object], response.json())


def test_entities_are_registered_validated_and_listed(client: TestClient) -> None:
    assert client.get("/api/entities").json() == []
    holding = _entity(client, "HOLD", "Holdings Ltd")
    unit = _entity(client, "HQ", "Headquarters", parent_code=holding["code"])
    assert unit["parent_code"] == "HOLD"
    assert unit["created_by"] == "shared-mode"

    # codes are unique regardless of case, and a parent must exist
    assert client.post("/api/entities", json={"code": "hq", "name": "Duplicate"}).status_code == 409
    assert (
        client.post(
            "/api/entities", json={"code": "X1", "name": "Orphan", "parent_code": "NOPE"}
        ).status_code
        == 409
    )
    assert client.post("/api/entities", json={"code": "bad code", "name": "Bad"}).status_code == 409

    listed = client.get("/api/entities").json()
    assert [row["code"] for row in listed] == ["HOLD", "HQ"]


def test_consolidation_rolls_the_year_up_and_flags_the_rest(client: TestClient) -> None:
    # the demo ledger's sites are HQ, Warehouse, Fleet and blank
    _entity(client, "HQ", "Headquarters")
    _entity(client, "WAREHOUSE", "Warehouse")
    created = upload(
        client, EX / "uk_demo_activities.csv", name="FY25", gwp_set="AR5", reporting_year=2025
    )
    assert created.status_code == 201, created.text

    rolled = client.get("/api/consolidation/2025").json()
    assert rolled["inventory_ids"] == [created.json()["id"]]
    assert rolled["total_tco2e"] == pytest.approx(created.json()["total_tco2e"], abs=1e-3)
    assert set(rolled["by_entity"]) == {"HQ", "WAREHOUSE"}
    assert rolled["unmapped_sites"] == ["(no site)", "Fleet"]  # rows with no entity mapping
    assert rolled["unmapped_tco2e"] > 0
    assert sum(rolled["by_scope"].values()) == rolled["total_tco2e"]
    assert {row["site"] for row in rolled["sites"]} == {"HQ", "Warehouse"}
    assert rolled["duplicates"] == []

    # the same activities filed twice in one year are reported, not silently summed away
    again = upload(
        client, EX / "uk_demo_activities.csv", name="FY25 copy", gwp_set="AR5", reporting_year=2025
    )
    assert again.status_code == 201, again.text
    duplicated = client.get("/api/consolidation/2025").json()
    assert duplicated["inventory_ids"] == [created.json()["id"], again.json()["id"]]
    assert duplicated["duplicates"]
    assert "S1-GAS" in {row["activity_id"] for row in duplicated["duplicates"]}
    assert duplicated["duplicate_tco2e"] > 0


def test_a_year_without_inventories_is_an_empty_roll_up(client: TestClient) -> None:
    rolled = client.get("/api/consolidation/1999").json()
    assert rolled["total_tco2e"] == 0
    assert rolled["inventory_ids"] == []
    assert rolled["by_entity"] == {}
    assert rolled["duplicates"] == []
