"""Entity registry and group consolidation over the real HTTP surface."""

import csv
import io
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
    assert rolled["eliminations"] == []
    assert rolled["group_tco2e"] == rolled["total_tco2e"]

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


def _ledger_with_internal_purchases() -> bytes:
    """The demo ledger with one Scope 3 purchase re-attributed to the group hauler."""
    rows = list(csv.DictReader(io.StringIO((EX / "uk_demo_activities.csv").read_text())))
    for row in rows:
        if row["activity_id"] == "S3-WASTE":
            row["supplier"] = "Haulage Co"
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode()


def test_hierarchy_and_intercompany_elimination_over_http(client: TestClient) -> None:
    _entity(client, "HOLD", "Holdings Ltd")
    _entity(client, "HQ", "Headquarters", parent_code="HOLD")
    # the demo ledger buys Scope 3 from "Haulage Co": register it as a group entity
    _entity(client, "HAULAGE", "Haulage Co")
    created = client.post(
        "/api/inventories",
        files={"file": ("ledger.csv", _ledger_with_internal_purchases(), "text/csv")},
        data={"name": "FY25", "gwp_set": "AR5", "reporting_year": 2025},
    )
    assert created.status_code == 201, created.text

    rolled = client.get("/api/consolidation/2025").json()
    totals = {row["code"]: (row["own_tco2e"], row["subtree_tco2e"]) for row in rolled["hierarchy"]}
    assert totals["HQ"][0] > 0
    assert totals["HOLD"] == (0, totals["HQ"][1])  # the holding owns no activities of its own
    assert totals["HAULAGE"] == (0, 0)  # the hauler's own emissions were never filed here

    eliminated = {row["activity_id"]: row for row in rolled["eliminations"]}
    assert set(eliminated) == {"S3-FREIGHT", "S3-WASTE"}
    assert eliminated["S3-FREIGHT"]["entity_code"] is None  # the buyer has no entity
    assert eliminated["S3-WASTE"]["entity_code"] == "HQ"
    assert all(row["counterparty_code"] == "HAULAGE" for row in eliminated.values())
    assert rolled["eliminated_tco2e"] > 0
    assert rolled["group_tco2e"] == pytest.approx(
        rolled["total_tco2e"] - rolled["eliminated_tco2e"], abs=1e-3
    )
    assert rolled["group_tco2e"] < rolled["total_tco2e"]


def test_a_year_without_inventories_is_an_empty_roll_up(client: TestClient) -> None:
    rolled = client.get("/api/consolidation/1999").json()
    assert rolled["total_tco2e"] == 0
    assert rolled["inventory_ids"] == []
    assert rolled["by_entity"] == {}
    assert rolled["duplicates"] == []
    assert rolled["eliminations"] == []
    assert rolled["group_tco2e"] == rolled["total_tco2e"]
