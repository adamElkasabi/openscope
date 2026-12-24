from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from tests.support.builders.disclosure.constants import EX


def test_api_disclosure_and_export(tmp_path: Path) -> None:
    settings = Settings(auth_enabled=False, db_url=f"sqlite:///{tmp_path / 'd.db'}", demo_dir=EX)
    settings.add_demo_defaults()
    c = TestClient(create_app(settings))
    inv = c.post("/api/demo").json()["inventory_id"]
    params: dict[str, str | int | float] = {
        "net_revenue": 12_500_000,
        "revenue_currency": "GBP",
        "ets_share": 0,
    }
    d = c.get(f"/api/inventories/{inv}/disclosure", params=params).json()
    assert d["framework"] == "esrs" and d["ready"] is True
    by_key = {r["key"]: r for r in d["rows"]}
    assert by_key["scope2_location"]["current"] == pytest.approx(150.458, abs=1e-3)
    assert by_key["intensity_market"]["current"] == pytest.approx(650.0 / 12.5, abs=0.01)
    assert any(ch["code"] == "gwp-version" for ch in d["checks"])  # demo is AR5

    r = c.get(f"/api/inventories/{inv}/disclosure/export", params={"format": "md"})
    assert r.status_code == 200
    assert "attachment" in r.headers["content-disposition"]
    assert r.text.startswith("# ESRS E1") and "## E1-5 Energy consumption and mix" in r.text
    r = c.get(f"/api/inventories/{inv}/disclosure/export",
              params={"format": "csv", "framework": "issb"})  # fmt: skip
    assert "ifrs-s2" in r.headers["content-disposition"]
    assert c.get(f"/api/inventories/{inv}/disclosure", params={"prior_id": 999}).status_code == 404

    prior = next(i["id"] for i in c.get("/api/inventories").json() if i["reporting_year"] == 2024)
    d = c.get(f"/api/inventories/{inv}/disclosure", params={"prior_id": prior}).json()
    s2m = next(r for r in d["rows"] if r["key"] == "scope2_market")
    assert d["prior_year"] == 2024 and s2m["change_vs_prior"] < -0.5  # renewable tariff from 2025
