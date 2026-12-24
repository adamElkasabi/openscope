from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.cli.main import main
from tests.support.builders.energy.constants import EX


def test_api_and_cli_grid_mix(tmp_path: Path) -> None:
    settings = Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'e.db'}", demo_dir=EX)
    settings.add_demo_defaults()
    c = TestClient(create_app(settings))
    inv = c.post("/api/demo").json()["inventory_id"]
    mix = {"grid_fossil": 40, "grid_nuclear": 15, "grid_renewable": 45}
    ok = c.get(f"/api/inventories/{inv}/disclosure", params=mix).json()
    fossil = next(r for r in ok["rows"] if r["key"] == "energy_fossil")
    assert fossil["current"] == pytest.approx(1183.3 + 250 * 0.4, abs=0.5)
    bad = c.get(f"/api/inventories/{inv}/disclosure",
                params={"grid_fossil": 40, "grid_nuclear": 15, "grid_renewable": 5})  # fmt: skip
    assert bad.status_code == 422 and "sum to 100" in bad.json()["detail"]

    out = tmp_path / "d.csv"
    args = ["--year", "2025", "--grid-mix", "40,15,45", "--format", "csv", "--out", str(out)]
    rc = main(["disclose", str(EX / "uk_demo_activities.csv"), "--dataset", "desnz-2025", *args])
    assert rc == 0 and "E1-5,energy_total" in out.read_text()
