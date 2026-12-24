"""Shared synthetic supplier HTTP setup/actions; no cross-test-module dependencies."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from openscope.bootstrap import create_app
from openscope.infrastructure.system.settings import Settings
from openscope.infrastructure.workers.scanning import scan_evidence
from tests.support.builders.identity import register
from tests.support.contracts.assertions import json_object
from tests.support.contracts.types import ApiResponse, JsonObject, SupplierSetup


def build_setup(
    tmp_path: Path, db_url: str | None = None, prefix: str = "supplier"
) -> SupplierSetup:

    scanner = tmp_path / "fake-clamscan"
    # Test-only transport: deterministic process exercising clamscan's contract, NOT real AV.
    scanner.write_text(
        "#!/usr/bin/env python3\nimport pathlib,sys\ndata=pathlib.Path(sys.a"
        'rgv[-1]).read_bytes()\nsys.exit(1 if b"EICAR" in data else 0)\n'
    )
    scanner.chmod(0o700)
    factors = tmp_path / "reference.csv"
    factors.write_text(
        "factor_id,name,activity_unit,co2e_kg,gwp_basis,scope,scope3_categ"
        "ory,status,source,year\nSUPPLIER-TEST,Synthetic prior estimate,kg,"
        "5,AR6,3,1,custom,Independent synthetic case,2025\n"
    )
    settings = Settings(
        datasets=[],
        factor_files=[factors],
        db_url=db_url or f"sqlite:///{tmp_path}/supplier.db",
        cookie_secure=False,
        registration_enabled=True,
        require_mfa=False,
        require_verified_email=False,
        security_key=Fernet.generate_key().decode(),
        public_url="https://customer.example",
        smtp_host="smtp.example",
        mail_from="noreply@example.org",
        evidence_scanner=str(scanner),
    )
    app = create_app(settings)
    a, b, p = TestClient(app), TestClient(app), TestClient(app)
    ua = register(a, f"{prefix}-a@example.org")
    ub = register(b, f"{prefix}-b@example.org")
    return settings, app, a, b, p, ua, ub


def invite(a: TestClient, delivery: str = "manual") -> JsonObject:
    r = a.post(
        "/api/supplier-requests",
        json=dict(
            supplier="Steel Ltd",
            email="supplier@example.org",
            reporting_year=2025,
            delivery=delivery,
        ),
    )
    assert r.status_code == 201, r.text
    return json_object(r)


def headers(invitation: JsonObject) -> dict[str, str]:
    return {"Authorization": "Bearer " + invitation["portal_path"].split("token=")[1]}


def upload(
    p: TestClient,
    h: dict[str, str],
    content: bytes = b"Annual audited emissions statement",
    name: str = "report.txt",
    kind: str = "text/plain",
) -> ApiResponse:
    return p.post("/api/supplier-portal/evidence", headers=h, files={"file": (name, content, kind)})


def submission(file_ids: list[int] | None = None, **kwargs: Any) -> JsonObject:
    data = dict(
        scope1_tco2e=100,
        scope2_location_tco2e=20,
        scope2_market_tco2e=10,
        scope3_tco2e=500,
        methodology="GHG Protocol, all company operating sites",
        contact_name="Supplier representative",
        period_start="2025-01-01",
        period_end="2025-12-31",
        boundary_description="All production facilities and shared offices",
        evidence_ids=file_ids or [],
        assured=True,
        reported_gwp_set="AR6",
    )
    data.update(kwargs)
    return data


def accepted(setup: SupplierSetup) -> tuple[JsonObject, dict[str, str], JsonObject, JsonObject]:
    settings, app, a, b, p, ua, ub = setup
    invitation = invite(a)
    h = headers(invitation)
    r = upload(p, h)
    assert r.status_code == 201, r.text
    file = r.json()
    assert scan_evidence(app.state.database, settings, ua["workspace_id"]) == {
        "clean": 1,
        "rejected": 0,
        "scan_error": 0,
    }
    r = p.post("/api/supplier-portal/request", json=submission([file["id"]]), headers=h)
    assert r.status_code == 200, r.text
    row = a.get("/api/supplier-requests").json()[0]
    r = a.post(
        f"/api/supplier-requests/{row['id']}/review",
        json=dict(
            decision="accepted",
            note="Boundaries and uploaded evidence reviewed",
            expected_version=row["version"],
            submission_id=row["current_submission_id"],
        ),
    )
    assert r.status_code == 200, r.text
    return invitation, h, file, json_object(r)


def inventory(a: TestClient) -> JsonObject:
    # Independent existing estimate: 10 kg quantity × 5 kgCO2e/kg = 50 kg = .05 t.
    csv = (
        "activity_id,description,quantity,unit,scope,scope3_category,facto"
        "r_id,supplier\nold,Existing supplier estimate,10,kg,3,1,S3-PAPER-K"
        "G,Steel Ltd\n"
    )
    # Use a known bundled sample factor selected through the real API, not assumed ID.
    factors = a.get("/api/factors", params={"scope": 3, "limit": 2000}).json()["items"]
    f = next(f for f in factors if f["activity_unit"] == "kg" and f["scope3_category"] == 1)
    csv = csv.replace("S3-PAPER-KG", f["factor_id"])
    r = a.post(
        "/api/inventories",
        files={"file": ("base.csv", csv, "text/csv")},
        data=dict(name="Supplier baseline", reporting_year="2025"),
    )
    assert r.status_code == 201, r.text
    return json_object(r)


def allocation(inv_id: int, submission_id: int) -> JsonObject:
    return dict(
        inventory_id=inv_id,
        submission_id=submission_id,
        category=1,
        allocation_share=0.1,
        allocation_basis="Customer purchased 10% of annual output; reconciled invoice schedule",
        goods_boundary="Purchased steel, cradle-to-gate boundary reviewed",
        period_start="2025-01-01",
        period_end="2025-12-31",
        scope2_basis="location_based",
        include_supplier_scope3=False,
        upstream_boundary_note=(
            "Supplier upstream excluded from this allocation; covered separately and reconciled"
        ),
        replace_activity_ids=["old"],
        approval_note="Replace the prior supplier estimate after review",
    )
