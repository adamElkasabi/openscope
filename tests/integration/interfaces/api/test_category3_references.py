from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from tests.support.builders.cat3.constants import EX


def test_api_upload_and_demo(tmp_path: Path) -> None:
    settings = Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'c.db'}", demo_dir=EX)
    settings.add_demo_defaults()
    c = TestClient(create_app(settings))
    inv = c.post("/api/demo").json()["inventory_id"]
    lines = c.get(f"/api/inventories/{inv}/lines", params={"scope": 3}).json()
    derived = [ln for ln in lines if ln["derived_from"]]
    assert {ln["activity_id"] for ln in derived} >= {"S1-GAS:WTT", "S2-HQ-LB:T&D"}
    assert next(ln for ln in derived if ln["activity_id"] == "S1-GAS:WTT")[
        "description"
    ].startswith("HQ boiler natural gas")

    csv = (EX / "uk_demo_activities.csv").read_bytes()
    for flag, expect in (("true", True), ("false", False)):
        r = c.post("/api/inventories", files={"file": ("a.csv", csv, "text/csv")},
                   data={"name": f"upload {flag}", "derive_cat3": flag})  # fmt: skip
        assert r.status_code == 201
        got = c.get(f"/api/inventories/{r.json()['id']}/lines").json()
        assert any(ln["derived_from"] for ln in got) is expect
