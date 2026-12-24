from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.cli.main import main
from tests.support.builders.targets.constants import EX


def test_api_and_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    settings = Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 't.db'}", demo_dir=EX)
    settings.add_demo_defaults()
    c = TestClient(create_app(settings))
    inv = c.post("/api/demo").json()["inventory_id"]
    scenario = c.get("/api/pathway/demo-scenario").json()
    out = c.post(f"/api/inventories/{inv}/pathway", json=scenario).json()
    e1_4 = out["e1_4"]
    assert [t["key"] for t in e1_4["targets"]] == ["scope12", "scope3"]
    s3 = e1_4["targets"][1]
    assert s3["milestones"][-1]["gap_tco2e"] == pytest.approx(out["scope3"]["gap_tco2e"])
    codes = {ch["code"] for ch in e1_4["checks"]}
    assert {"illustrative-levers", "gap-scope3"} <= codes

    r = c.post(f"/api/inventories/{inv}/pathway/e1-4", params={"format": "csv"}, json=scenario)
    assert r.status_code == 200 and r.text.startswith("section,boundary")
    assert 'filename="openscope-esrs-e1-4-2025-2035.csv"' in r.headers["content-disposition"]

    md = tmp_path / "e14.md"
    rc = main(["pathway", str(EX / "uk_demo_activities.csv"), "--scenario",
               str(EX / "pathway_demo_scenario.json"), "--dataset", "desnz-2025", "--gwp", "AR5",
               "--derive-cat3", "--year", "2025", "--e1-4", "md", "--out", str(md)])  # fmt: skip
    assert rc == 0 and "ESRS E1-4" in md.read_text()
