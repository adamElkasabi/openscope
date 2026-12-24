from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from tests.support.builders.identity import register
from tests.support.contracts.types import XbrlClients


@pytest.fixture(scope="module")
def clients(tmp_path_factory: pytest.TempPathFactory) -> Iterator[XbrlClients]:
    folder = tmp_path_factory.mktemp("xbrl-api")
    f = folder / "factors.csv"
    f.write_text(
        "factor_id,name,activity_unit,co2e_kg,gwp_basis,scope,status,sourc"
        "e,year\nTEST,Test,kg,5,AR6,1,custom,Synthetic fixture,2025\n"
    )
    app = create_app(
        Settings(
            db_url=f"sqlite:///{folder}/test.db",
            datasets=[],
            factor_files=[f],
            cookie_secure=False,
            registration_enabled=True,
            require_mfa=False,
            require_verified_email=False,
        )
    )
    with TestClient(app) as a, TestClient(app) as b:
        register(a, "xbrl-a@example.org")
        register(b, "xbrl-b@example.org")
        ids = []
        for year in [2025, 2024, 2020]:
            r = a.post(
                "/api/inventories",
                files={
                    "file": (
                        "reference.csv",
                        "activity_id,description,quantity,unit,scope,factor_id\na,Test,10,kg,1,TEST\n",
                        "text/csv",
                    )
                },
                data={"name": f"Reference {year}", "reporting_year": str(year)},
            )
            assert r.status_code == 201, r.text
            ids.append(r.json()["id"])
        yield a, b, ids
