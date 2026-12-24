from __future__ import annotations

import hashlib
import io
import zipfile

from openscope.reporting.domain.xbrl_catalog import (
    TAXONOMY_ID,
)
from tests.support.builders.xbrl_v2.clients import clients as clients
from tests.support.contracts.types import XbrlClients


def test_api_catalog_options_validation_bundle_and_tenant_isolation(clients: XbrlClients) -> None:
    a, b, ids = clients
    i, prior, base = ids
    path = f"/api/inventories/{i}/disclosure"
    catalog = a.get("/api/xbrl/taxonomies").json()
    assert catalog["supported"][0]["id"] == TAXONOMY_ID
    params: dict[str, str | int | float] = dict(
        taxonomy_id=TAXONOMY_ID,
        entity_identifier="Example",
        entity_scheme="https://example.org",
        prior_id=prior,
        base_id=base,
        net_revenue=1000,
        revenue_currency="EUR",
        ets_share=0.25,
    )
    r = a.get(path + "/xbrl/validation", params=params)
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["valid"], v
    exported = a.get(path + "/xbrl", params=params)
    assert exported.status_code == 200, exported.text
    assert hashlib.sha256(exported.content).hexdigest() == v["xml_sha256"]
    assert exported.headers["cache-control"] == "no-store"
    bundle = a.get(path + "/xbrl/bundle", params=params)
    assert bundle.status_code == 200
    with zipfile.ZipFile(io.BytesIO(bundle.content)) as z:
        assert z.read("instance.xbrl") == exported.content
    assert a.get(path + "/tagging", params=params).json() == v["coverage"]
    for suffix in ["/tagging", "/xbrl", "/xbrl/validation", "/xbrl/bundle"]:
        assert b.get(path + suffix, params=params).status_code == 404
        for key in ["prior_id", "base_id"]:
            own = b.post(
                "/api/inventories",
                files={
                    "file": (
                        "test.csv",
                        (
                            "activity_id,description,quantity,unit,scope,factor_id\na,Test,10,k"
                            "g,1,TEST\n"
                        ),
                        "text/csv",
                    )
                },
                data={"name": "Own", "reporting_year": "2025"},
            ).json()["id"]
            assert (
                b.get(
                    f"/api/inventories/{own}/disclosure" + suffix,
                    params={
                        **{k: v for k, v in params.items() if k not in {("prior_id"), ("base_id")}},
                        key: prior,
                    },
                ).status_code
                == 404
            )
    assert (
        a.get(
            path + "/xbrl", params={**params, "taxonomy_id": "esrs-revised-draft-2026"}
        ).status_code
        == 422
    )
    assert a.get(path + "/xbrl", params={**params, "net_revenue": -1}).status_code == 422
    assert not a.get(path + "/xbrl/validation", params={**params, "entity_identifier": ""}).json()[
        "valid"
    ]
    assert a.get(path + "/xbrl", params={**params, "entity_identifier": ""}).status_code == 422
