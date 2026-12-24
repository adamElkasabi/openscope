"""Native transport mechanics: no historical import is needed to construct HTTP inputs."""

import subprocess
import sys
from typing import Any

import pytest
from pydantic import ValidationError

from openscope.identity.domain.policies import normalize_email
from openscope.interfaces.api.schemas import (
    identity,
    planning,
    supplier_allocation,
    supplier_engagement,
)
from openscope.interfaces.api.schemas.disclosure import DisclosureCheckOut
from openscope.interfaces.api.schemas.xbrl import XbrlOptions
from openscope.reporting.domain.xbrl_catalog import TAXONOMY_ID
from openscope.suppliers.domain.evidence_policy import FILE_COUNT_LIMIT
from tests.support.contracts.transport_contracts import sample


def valid(model: Any) -> Any:
    schema = model.model_json_schema()
    return sample(schema, schema.get("$defs", {}))


def test_email_validation_uses_native_policy_and_inherited_dtos() -> None:
    for model in (identity.EmailIn, identity.Credentials, identity.Register, identity.InviteIn):
        data = valid(model) | {"email": "  Synthetic@Example.test  "}
        assert model.model_validate(data).email == normalize_email(data["email"])


def test_supplier_whitespace_constraints_are_deliberately_not_shared() -> None:
    assert supplier_engagement.SupplierReview(decision="accepted", note=" x ").note == "x"
    data = valid(supplier_allocation.Reverse) | {"reason": " x "}
    with pytest.raises(ValidationError, match="at least 10 characters"):
        supplier_allocation.Reverse.model_validate(data)


def test_evidence_count_and_explicit_period_validation_remain_on_native_submission() -> None:
    data = valid(supplier_engagement.SupplierSubmission)
    supplier_engagement.SupplierSubmission.model_validate(
        data | {"evidence_ids": list(map(str, range(FILE_COUNT_LIMIT)))}
    )
    for change in (
        {"evidence_ids": ["a"] * 2},
        {"evidence_ids": list(map(str, range(FILE_COUNT_LIMIT + 1)))},
        {"period_start": "2025-01-01"},
        {"period_start": "2025-01-01", "period_end": "2025-12-31"},
    ):
        with pytest.raises(ValidationError):
            supplier_engagement.SupplierSubmission.model_validate(data | change)


def test_mutable_defaults_remain_independent() -> None:
    for model, field in (
        (planning.PathwayOut, "pathway_scope12"),
        (supplier_engagement.SupplierSubmission, "evidence_ids"),
        (supplier_allocation.Allocation, "replace_activity_ids"),
    ):
        data = valid(model)
        one, two = model.model_validate(data), model.model_validate(data)
        getattr(one, field).append("synthetic")
        assert getattr(two, field) == []


def test_split_planning_disclosure_reference_is_native_and_resolved() -> None:
    model = planning.TargetsOut.model_validate(valid(planning.TargetsOut))
    assert type(model.checks[0]) is DisclosureCheckOut
    assert planning.TargetsOut.__pydantic_complete__ is True


@pytest.mark.parametrize(
    "order",
    [
        ("planning", "disclosure"),
        ("disclosure", "planning"),
        ("identity", "supplier_allocation", "supplier_engagement", "xbrl"),
    ],
)
def test_independent_import_orders_resolve_without_legacy_module(order: tuple[str, ...]) -> None:
    code = "import importlib\n" + "\n".join(
        f"m=importlib.import_module('openscope.interfaces.api.schemas.{name}');"
        "[v.model_json_schema() for v in vars(m).values() "
        "if isinstance(v,type) and hasattr(v,'model_fields') "
        "and v.__module__==m.__name__]"
        for name in order
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_xbrl_default_is_canonical_existing_taxonomy() -> None:
    assert XbrlOptions().taxonomy_id == TAXONOMY_ID
