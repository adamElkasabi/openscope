"""Synthetic pre-12a transport schemas, wire/error/coercion/default and historical pickle probes."""

from __future__ import annotations

import importlib
import inspect
import json
import math
import re
from typing import Any, cast

from pydantic import BaseModel, ValidationError

SOURCES: dict[str, list[str]] = {
    "openscope.api.schemas": [
        "CategoryOut",
        "Meta",
        "FactorOut",
        "FactorPage",
        "CategoryTotal",
        "Hotspot",
        "QualityBucket",
        "MethodTotal",
        "LineError",
        "Totals",
        "Analytics",
        "InventoryOut",
        "InventoryDetail",
        "LineOut",
        "RunOut",
        "RunLineOut",
        "ReviewIn",
        "AuditOut",
        "ExportIn",
        "ExportOut",
        "DemoOut",
        "PathwayLeverOut",
        "PathwayGroupOut",
        "TargetMilestoneOut",
        "TargetOut",
        "LeverContributionOut",
        "TargetsOut",
        "PathwayOut",
        "DisclosureRowOut",
        "DisclosureCheckOut",
        "DisclosureOut",
    ],
    "openscope.api.auth": [
        "EmailIn",
        "Credentials",
        "Register",
        "MemberIn",
        "InviteIn",
        "PasswordIn",
        "ChangePassword",
        "CodeIn",
        "TokenIn",
        "ResetIn",
    ],
    "openscope.api.supplier_engagement": [
        "Model",
        "SupplierInvite",
        "Delivery",
        "SupplierSubmission",
        "SupplierReview",
    ],
    "openscope.api.supplier_inventory": ["Allocation", "Apply", "Reverse"],
    "openscope.api.extensions": ["XbrlOptions"],
}


def models() -> dict[str, type[BaseModel]]:
    """Run frozen schemas/data against canonical classes after old-package deletion."""
    return native_models()


def normalize(value: Any) -> Any:
    """Keep exceptional numeric/context values JSON-comparable without dropping diagnostics."""
    if isinstance(value, dict):
        return {str(k): normalize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [normalize(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    if isinstance(value, Exception):
        return {"exception": type(value).__name__, "message": str(value)}
    return value


def sample(schema: dict[str, Any], definitions: dict[str, Any], name: str = "") -> Any:
    """Build one deterministic valid nested input from the genuine JSON schema."""
    if "$ref" in schema:
        return sample(definitions[schema["$ref"].split("/")[-1]], definitions, name)
    if "default" in schema:
        return schema["default"]
    if "const" in schema:
        return schema["const"]
    if "enum" in schema:
        return schema["enum"][0]
    if "anyOf" in schema:
        return sample(schema["anyOf"][0], definitions, name)
    kind = schema.get("type")
    if kind == "object":
        return {
            key: sample(value, definitions, key)
            for key, value in schema.get("properties", {}).items()
            if key in schema.get("required", [])
        }
    if kind == "array":
        return [
            sample(schema.get("items", {}), definitions, name)
            for _ in range(max(1, schema.get("minItems", 0)))
        ]
    if kind == "null":
        return None
    if kind == "boolean":
        return False
    if kind in {"number", "integer"}:
        number = max(1, schema.get("minimum", 1), schema.get("exclusiveMinimum", 0) + 1)
        number = min(
            number, schema.get("maximum", number), schema.get("exclusiveMaximum", number + 1) - 1
        )
        return int(number) if kind == "integer" else float(number)
    if kind == "string":
        if schema.get("format") == "date-time":
            return "2025-01-02T03:04:05Z"
        if schema.get("format") == "date":
            return "2025-01-02"
        if name == "email":
            return "synthetic@example.test"
        if schema.get("pattern") == "^[a-f0-9]{64}$":
            return "a" * 64
        if "pattern" in schema and "https" in schema["pattern"]:
            return "https://example.test/synthetic"
        return "s" * max(schema.get("minLength", 1), 10)
    return {}


def cases(model: type[BaseModel]) -> list[dict[str, Any]]:
    """Keep broad wire mechanics plus the original feature-specific boundary interactions."""
    schema = model.model_json_schema()
    valid = sample(schema, schema.get("$defs", {}))
    result = [
        {"name": "valid", "input": valid},
        {"name": "empty", "input": {}},
        {"name": "extra", "input": valid | {"unexpected": "synthetic"}},
        {"name": "scalar", "input": "synthetic"},
    ]
    for name in schema.get("required", []):
        result.append({"name": "null-" + name, "input": valid | {name: None}})
    if "email" in schema.get("properties", {}):
        for i, value in enumerate(
            [" Synthetic@Example.test ", "broken", "x@localhost", "x\n@example.test", "x" * 255]
        ):
            result.append({"name": "email-" + str(i), "input": valid | {"email": value}})
    if model.__name__ == "SupplierSubmission":
        for i, update in enumerate(
            [
                {"period_start": "2025-01-01"},
                {"period_start": "2025-01-01", "period_end": "2025-12-31"},
                {
                    "period_start": "2025-01-01",
                    "period_end": "2025-12-31",
                    "boundary_description": "Synthetic boundary",
                },
                {"evidence_ids": ["duplicate", "duplicate"]},
                {"evidence_ids": [str(n) for n in range(10)]},
                {"evidence_ids": [str(n) for n in range(11)]},
                {"scope1_tco2e": "1.25"},
                {"scope1_tco2e": -1},
                {"scope1_tco2e": float("nan")},
                {"scope1_tco2e": float("inf")},
            ]
        ):
            result.append({"name": "submission-" + str(i), "input": valid | update})
    for name, field in schema.get("properties", {}).items():
        for key in ["minimum", "exclusiveMinimum", "maximum", "exclusiveMaximum"]:
            if key in field:
                for offset in [-1, 0, 1]:
                    result.append(
                        {
                            "name": name + "-" + key + "-" + str(offset),
                            "input": valid | {name: field[key] + offset},
                        }
                    )
        if "enum" in field:
            result.append(
                {"name": name + "-enum-invalid", "input": valid | {name: "synthetic-invalid"}}
            )
        if field.get("maximum", 0) > 1000:
            result.append(
                {
                    "name": name + "-above-large-maximum",
                    "input": valid | {name: field["maximum"] * 2},
                }
            )
        if "maxLength" in field:
            result.append(
                {
                    "name": name + "-too-long",
                    "input": valid | {name: "s" * (field["maxLength"] + 1)},
                }
            )
    if model.__name__ in {"SupplierInvite", "SupplierSubmission", "Allocation", "Apply"}:
        key = (
            "supplier"
            if model.__name__ == "SupplierInvite"
            else "methodology"
            if model.__name__ == "SupplierSubmission"
            else "allocation_basis"
        )
        result.append(
            {"name": "trimmed-text", "input": valid | {key: "  Synthetic reviewed text  "}}
        )
        result.append({"name": "blank-text", "input": valid | {key: "   "}})
    if model.__name__ in {"Allocation", "Apply"}:
        result.append(
            {
                "name": "period-order-is-not-a-new-transport-policy",
                "input": valid | {"period_start": "2025-12-31", "period_end": "2025-01-01"},
            }
        )
    return result


def wire_probe(model: type[BaseModel], payload: Any, *, json_input: bool) -> dict[str, Any]:
    """Compare full dumps, field-set semantics and structured validation diagnostics."""
    try:
        value = (
            model.model_validate_json(json.dumps(payload))
            if json_input
            else model.model_validate(payload)
        )
        return cast(
            dict[str, Any],
            normalize(
                {
                    "dump": value.model_dump(mode="json"),
                    "json": value.model_dump_json(),
                    "exclude_unset": value.model_dump(mode="json", exclude_unset=True),
                    "fields_set": sorted(value.model_fields_set),
                }
            ),
        )
    except ValidationError as error:
        return cast(
            dict[str, Any],
            normalize(
                {
                    "error": "ValidationError",
                    "title": error.title,
                    "errors": error.errors(include_url=False),
                }
            ),
        )


def compatibility_signature(model: type[BaseModel]) -> str:
    """Normalize only genuine migrated DTO qualifications, retaining all other signature text."""
    value = str(inspect.signature(model))
    for old, current in models().items():
        actual = current.__module__ + "." + current.__qualname__
        value = re.sub(r"(?<![\w.])" + re.escape(actual) + r"(?![\w.])", old, value)
    return value


def restore_input(value: Any) -> Any:
    """Restore only deliberately encoded exceptional floats in frozen synthetic inputs."""
    if isinstance(value, dict):
        if set(value) == {"nonfinite"}:
            return float(value["nonfinite"])
        return {k: restore_input(v) for k, v in value.items()}
    if isinstance(value, list):
        return [restore_input(v) for v in value]
    return value


OWNERS: dict[str, list[str]] = {
    "metadata": ["CategoryOut", "Meta"],
    "factors": ["FactorOut", "FactorPage"],
    "inventory": [
        "CategoryTotal",
        "Hotspot",
        "QualityBucket",
        "MethodTotal",
        "LineError",
        "Totals",
        "Analytics",
        "InventoryOut",
        "InventoryDetail",
        "LineOut",
        "RecalculationIn",
        "RecalculationOut",
    ],
    "classification": ["RunOut", "RunLineOut", "ReviewIn", "AuditOut", "ExportIn", "ExportOut"],
    "workspace": ["DemoOut"],
    "consolidation": [
        "EntityIn",
        "EntityOut",
        "SiteTotalOut",
        "DuplicateOut",
        "EliminationOut",
        "EntityTotalOut",
        "ConsolidationOut",
    ],
    "planning": [
        "PathwayLeverOut",
        "PathwayGroupOut",
        "TargetMilestoneOut",
        "TargetOut",
        "LeverContributionOut",
        "TargetsOut",
        "PathwayOut",
    ],
    "disclosure": ["DisclosureRowOut", "DisclosureCheckOut", "DisclosureOut"],
    "identity": SOURCES["openscope.api.auth"],
    "supplier_engagement": SOURCES["openscope.api.supplier_engagement"],
    "supplier_allocation": SOURCES["openscope.api.supplier_inventory"],
    "xbrl": ["XbrlOptions"],
}


def native_models() -> dict[str, type[BaseModel]]:
    """Explicit migration inventory indexed by historical name for contract comparisons."""
    native = {
        name: getattr(importlib.import_module("openscope.interfaces.api.schemas." + owner), name)
        for owner, names in OWNERS.items()
        for name in names
    }
    return {
        module + "." + name: native[name] for module, names in SOURCES.items() for name in names
    }
