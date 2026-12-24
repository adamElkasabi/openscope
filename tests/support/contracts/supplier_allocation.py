"""Synthetic allocation probes against the original prepare boundary; no database or network."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any, cast

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import (
    supplier_workflows as allocation__supplier_workflows,
)
from openscope.interfaces.api.schemas import supplier_allocation as allocation__supplier_allocation
from openscope.suppliers.application.models import SupplierFailure
from tests.support.contracts.identity_contracts import outcome


def allocation_input() -> dict[str, Any]:
    """Return deliberately synthetic, fully explicit annual allocation input."""
    return {
        "inventory_id": 11,
        "submission_id": 9,
        "category": 1,
        "allocation_share": 0.1,
        "allocation_basis": "Customer purchased ten percent of annual output",
        "goods_boundary": "Reviewed purchased goods and operational boundary",
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "scope2_basis": "location_based",
        "include_supplier_scope3": False,
        "upstream_boundary_note": "Upstream excluded and reconciled separately",
        "replace_activity_ids": ["old"],
        "approval_note": "Replace the prior estimate after review",
    }


def seed(case: dict[str, Any]) -> dict[str, Any]:
    """Build plain synthetic inputs, retaining malformed historical-data cases."""
    category = case.get("category", 1)
    activity = {
        "activity_id": "old",
        "description": "Prior estimate",
        "quantity": 10.0,
        "unit": "kg",
        "scope": 3,
        "scope3_category": category,
        "supplier": "Steel Ltd",
    }
    result = {
        "activity_id": "old",
        "scope": 3,
        "scope3_category": category,
        "scope2_method": None,
        "method": "estimated",
        "factor_id": "TEST-PRIOR",
        "factor_source": "Independent synthetic reference",
        "factor_status": "custom",
        "gwp_set": "AR6",
        "quantity": 10.0,
        "unit": "kg",
        "converted_quantity": 10.0,
        "factor_unit": "kg",
        "gas_kg": {},
        "co2e_kg": 50.0,
        "data_quality_score": 3,
        "trace": ["Historical independent estimate"],
    }
    activity.update(case.get("activity", {}))
    result.update(case.get("result", {}))
    lines = [{"activity": activity, "result": result}]
    if case.get("duplicate_lines"):
        lines.append(copy.deepcopy(lines[0]))
    if case.get("empty_inventory"):
        lines = []
    data = {
        "scope1_tco2e": 100.0,
        "scope2_location_tco2e": 20.0,
        "scope2_market_tco2e": 10.0,
        "scope3_tco2e": 500.0,
        "period_basis": "explicit",
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "reported_gwp_set": "AR6",
        "evidence_ids": ["doc-a", "doc-b"],
        "assured": True,
    }
    data.update(case.get("data", {}))
    for key in case.get("omit_data", []):
        data.pop(key, None)
    return {
        "body": allocation_input() | {"category": category} | case.get("body", {}),
        "request": {
            "id": 7,
            "supplier": "Steel Ltd",
            "reporting_year": 2025,
            "status": "accepted",
            "current_submission_id": 9,
            "version": 3,
        }
        | case.get("request", {}),
        "submission": {"id": 9, "request_id": 7, "kind": "submission", "data": data}
        | case.get("submission", {}),
        "inventory": {"id": 11, "reporting_year": 2025, "gwp_set": "AR6"}
        | case.get("inventory", {}),
        "state": case.get("state"),
        "lines": lines,
        "evidence": case.get(
            "evidence",
            [
                {"id": "doc-a", "sha256": "a" * 64, "status": "clean", "version": 2},
                {"id": "doc-b", "sha256": "b" * 64, "status": "clean", "version": 1},
            ],
        ),
    }


def probe(case: dict[str, Any]) -> dict[str, Any]:
    """Capture exact complete previews/errors, read ordering and input immutability."""
    values = seed(case)
    original = copy.deepcopy(values)
    trace: list[Any] = []

    class Inventory:
        def __init__(self) -> None:
            for key, value in values["inventory"].items():
                setattr(self, key, value)

        @property
        def lines(self) -> list[SimpleNamespace]:
            trace.append("load-lines")
            return [SimpleNamespace(**line) for line in values["lines"]]

    inv = Inventory()
    state = SimpleNamespace(**values["state"]) if values["state"] else None
    submission = None if case.get("missing_submission") else SimpleNamespace(**values["submission"])

    class Store:
        info = {"tenant_id": "synthetic-tenant"}

        def get(self, model: type[Any], key: Any) -> Any:
            trace.append(["get", model.__name__, key])
            if model is db__models.SupplierInventoryLink:
                return SimpleNamespace(root_id=case["root_id"]) if "root_id" in case else None
            if model is db__models.SupplierInventoryState:
                return state
            if model is db__models.SupplierEvent:
                return submission
            raise AssertionError(model)

    class ServiceProbe:
        def get_inventory(self, session: Any, inventory_id: int) -> Any:
            trace.append(["inventory", inventory_id])
            if case.get("missing_inventory"):
                raise HTTPException(404, "Inventory not found")
            return inv

    try:
        body = allocation__supplier_allocation.Allocation.model_validate(values["body"])
        prepared = allocation__supplier_workflows.prepare(
            cast(Session, Store()),
            cast(db__models.SupplierRequest, SimpleNamespace(**values["request"])),
            body,
            ServiceProbe().get_inventory,
            [
                cast(db__models.SupplierEvidence, SimpleNamespace(**item))
                for item in values["evidence"]
            ],
            payload=body.model_dump(mode="json"),
        )
        answer: dict[str, Any] = {"preview": prepared}
    except (HTTPException, SupplierFailure) as error:
        answer = outcome(error)
    except ValidationError as error:
        import json

        answer = {"error": "ValidationError", "details": json.loads(error.json(include_url=False))}
    except Exception as error:
        answer = {"error": type(error).__name__, "message": str(error)}
    # JSON canonicalizes session composite keys (tuples) identically across versions.
    trace = [
        [*item[:2], list(item[2]) if isinstance(item[2], tuple) else item[2]]
        if isinstance(item, list) and len(item) == 3
        else item
        for item in trace
    ]
    return answer | {"reads": trace, "inputs_unchanged": values == original}


def cases() -> list[dict[str, Any]]:
    """Freeze successful arithmetic variants and each existing rejection/precedence branch."""
    result: list[dict[str, Any]] = []
    for category in [1, 2]:
        for scope2 in ["location_based", "market_based"]:
            for include in [False, True]:
                for share in [0.1, 1.0, 1 / 3]:
                    result.append(
                        {
                            "name": f"allocation-{category}-{scope2}-{include}-{share}",
                            "category": category,
                            "body": {
                                "scope2_basis": scope2,
                                "include_supplier_scope3": include,
                                "allocation_share": share,
                            },
                        }
                    )
    result += [
        {"name": "append", "body": {"replace_activity_ids": []}},
        {"name": "empty", "empty_inventory": True, "body": {"replace_activity_ids": []}},
        {
            "name": "unicode-casefold",
            "request": {"supplier": "straße gmbh"},
            "activity": {"supplier": " STRASSE GmbH "},
        },
        {
            "name": "linked-state",
            "root_id": 4,
            "state": {"head_id": 11, "version": 3, "allocations": {"8": {}}},
        },
        {"name": "state-version", "state": {"head_id": 11, "version": 4, "allocations": {}}},
        {"name": "request-version", "request": {"version": 4}},
        {
            "name": "zero-is-present",
            "data": {"scope1_tco2e": 0, "scope2_location_tco2e": 0, "scope3_tco2e": 0},
            "body": {"include_supplier_scope3": True},
        },
        {"name": "excluded-scope3-missing", "omit_data": ["scope3_tco2e"]},
        {"name": "excluded-scope3-null", "data": {"scope3_tco2e": None}},
        {"name": "unassured", "data": {"assured": False}},
        {"name": "tiny-share", "body": {"allocation_share": 1e-20}},
        {"name": "large-totals", "data": {"scope1_tco2e": 1e30, "scope2_location_tco2e": 1e30}},
        {
            "name": "changed-approval",
            "body": {"approval_note": "Changed approval text remains part of the preview hash"},
        },
        {
            "name": "reversed-evidence",
            "evidence": [
                {"id": "doc-b", "sha256": "b" * 64, "status": "clean", "version": 1},
                {"id": "doc-a", "sha256": "a" * 64, "status": "clean", "version": 2},
            ],
        },
        {
            "name": "evidence-version",
            "evidence": [
                {"id": "doc-a", "sha256": "a" * 64, "status": "clean", "version": 3},
                {"id": "doc-b", "sha256": "b" * 64, "status": "clean", "version": 1},
            ],
        },
        {"name": "missing-inventory", "missing_inventory": True},
        {
            "name": "stale-head-first",
            "state": {"head_id": 99, "version": 3, "allocations": {}},
            "inventory": {"reporting_year": None},
        },
        {
            "name": "reporting-year-first",
            "inventory": {"reporting_year": None},
            "request": {"status": "invited"},
        },
        {"name": "not-accepted", "request": {"status": "submitted"}},
        {"name": "not-current", "body": {"submission_id": 12}},
        {"name": "missing-submission", "missing_submission": True},
        {"name": "wrong-request", "submission": {"request_id": 99}},
        {"name": "wrong-event", "submission": {"kind": "review"}},
        {
            "name": "legacy-period-first",
            "data": {"period_basis": "request-year-legacy", "reported_gwp_set": "AR5"},
        },
        {"name": "body-period", "body": {"period_end": "2025-06-30"}},
        {"name": "submission-period", "data": {"period_start": "2024-01-01"}},
        {"name": "gwp-mismatch", "data": {"reported_gwp_set": "AR5"}},
        {"name": "empty-evidence", "data": {"evidence_ids": []}},
        {"name": "missing-evidence", "evidence": []},
        {
            "name": "quarantined-evidence",
            "evidence": [
                {"id": "doc-a", "sha256": "a" * 64, "status": "quarantined", "version": 2}
            ],
        },
        {
            "name": "already-allocated",
            "state": {"head_id": 11, "version": 3, "allocations": {"7": {}}},
        },
        {"name": "duplicate-replacements", "body": {"replace_activity_ids": ["old", "old"]}},
        {"name": "duplicate-activities", "duplicate_lines": True},
        {"name": "missing-replacement", "body": {"replace_activity_ids": ["missing"]}},
        {"name": "replacement-scope", "activity": {"scope": 1}},
        {"name": "replacement-category", "activity": {"scope3_category": 2}},
        {"name": "replacement-supplier", "activity": {"supplier": "Different supplier"}},
        {"name": "replacement-null-supplier", "activity": {"supplier": None}},
        {
            "name": "incorporated-replacement",
            "activity": {"activity_id": "supplier-request-1-submission-2"},
            "body": {"replace_activity_ids": ["supplier-request-1-submission-2"]},
        },
        {
            "name": "missing-market",
            "data": {"scope2_market_tco2e": None},
            "body": {"scope2_basis": "market_based"},
        },
        {
            "name": "missing-included-scope3",
            "data": {"scope3_tco2e": None},
            "body": {"include_supplier_scope3": True},
        },
        {
            "name": "existing-added-id",
            "activity": {"activity_id": "supplier-request-7-submission-9"},
            "body": {"replace_activity_ids": []},
        },
        {"name": "invalid-historical-result", "result": {"co2e_kg": "not-a-number"}},
        {"name": "negative-historical-total", "data": {"scope1_tco2e": -1000}},
    ]
    for key, value in [
        ("allocation_share", 0),
        ("allocation_share", 1.1),
        ("allocation_share", "NaN"),
        ("category", 15),
        ("allocation_basis", "short"),
        ("scope2_basis", "bogus"),
        ("inventory_id", 0),
        ("submission_id", 0),
        ("period_start", "invalid"),
        ("extra", True),
    ]:
        result.append({"name": f"dto-{key}-{value}", "body": {key: value}})
    return result
