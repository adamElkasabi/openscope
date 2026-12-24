from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from openscope.infrastructure.serialization.xbrl_xml import NS
from openscope.reporting.domain.xbrl_catalog import MAPPINGS
from tests.support.builders.energy_completeness.constants import SOURCE_TOTALS


def test_http_disclosure_tagging_xml_and_bundle_apply_same_coverage_gate(tmp_path: Path) -> None:
    from openscope.bootstrap import create_app
    from openscope.infrastructure.system.settings import Settings
    from tests.support.builders.identity import register

    factors = tmp_path / "factors.csv"
    factors.write_text(
        "factor_id,name,activity_unit,co2e_kg,gwp_basis,scope,status,source,"
        "energy_kwh_per_unit,energy_source,fossil_share,nuclear_share,renewable_share\n"
        "K,Known,kWh,0.2,AR6,2,custom,Synthetic,1,electricity,0.6,0.1,0.3\n"
        "U,Unknown,kWh,0.2,AR6,2,custom,Synthetic,1,electricity,,,\n"
    )
    client = TestClient(
        create_app(
            Settings(
                db_url=f"sqlite:///{tmp_path / 'coverage.db'}",
                datasets=[],
                factor_files=[factors],
                cookie_secure=False,
                registration_enabled=True,
                require_mfa=False,
                require_verified_email=False,
            )
        )
    )
    register(client, "coverage@example.org")
    ids = []
    for year in (2026, 2025, 2024):
        response = client.post(
            "/api/inventories",
            files={
                "file": (
                    "energy.csv",
                    "activity_id,quantity,unit,scope,factor_id,site\n"
                    "a,500000,kWh,2,K,one\nb,500000,kWh,2,U,two\n",
                    "text/csv",
                )
            },
            data={"name": f"Coverage {year}", "reporting_year": str(year)},
        )
        assert response.status_code == 201, response.text
        ids.append(response.json()["id"])
    path = f"/api/inventories/{ids[0]}/disclosure"
    params = dict(
        prior_id=ids[1],
        base_id=ids[2],
        entity_identifier="test",
        entity_scheme="https://example.org/entities",
    )
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    d = response.json()
    assert d["ready"]
    assert all(
        r[p] is None
        for r in d["rows"]
        if r["key"] in SOURCE_TOTALS
        for p in ("current", "prior", "base")
    )
    report = client.get(path + "/tagging", params=params).json()
    assert set(SOURCE_TOTALS) <= set(report["missing_data"])
    exported = client.get(path + "/xbrl", params=params)
    assert exported.status_code == 200, exported.text
    root = ET.fromstring(exported.content)
    for key in SOURCE_TOTALS:
        assert root.find("esrs:" + MAPPINGS[key].concept, NS) is None
    assert root.find("esrs:" + MAPPINGS["energy_total"].concept, NS) is not None
    validation = client.get(path + "/xbrl/validation", params=params).json()
    assert validation["valid"] and not validation["filing_compliant"]
    bundle = client.get(path + "/xbrl/bundle", params=params)
    assert bundle.status_code == 200, bundle.text
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
        assert archive.read("instance.xbrl") == exported.content
    complete = client.get(
        path, params={**params, "grid_fossil": 60, "grid_nuclear": 10, "grid_renewable": 30}
    ).json()
    share = next(r for r in complete["rows"] if r["key"] == "energy_renewable_share")
    assert share["current"] == share["prior"] == share["base"] == pytest.approx(30)
