"""Pre-8b checks, basis, period ordering and complete rendered disclosure contracts."""

import dataclasses
import gzip
import inspect
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from openscope import disclosure as legacy
from openscope.accounting.domain.energy import GridMix
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.reporting.domain import readiness
from openscope.reporting.domain.basis import basis_of_preparation
from openscope.reporting.domain.models import Framework, Period

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (
            Path(__file__).parent
            / "fixtures/disclosure-readiness"
            / f"before-{sys.version_info.major}.{sys.version_info.minor}.json.gz"
        ).read_bytes()
    )
)


def _period(value: dict[str, Any]) -> Period:
    return Period(
        Inventory(EmissionResult.model_validate(row) for row in value["results"]),
        value["year"],
        value["gwp_set"],
        value["descriptions"],
    )


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda c: str(c["name"]))
def test_pre_extraction_readiness_basis_and_complete_report(case: dict[str, Any]) -> None:
    payload = case["input"]
    current = _period(payload["current"])
    prior = _period(payload["prior"]) if payload["prior"] else None
    base = _period(payload["base"]) if payload["base"] else None
    grid = GridMix(*payload["grid"]) if payload["grid"] else None
    options = payload["options"]
    framework = Framework(options["framework"])
    before = [row.model_dump(mode="json") for row in current.inventory.results]
    checks = readiness.readiness_checks(
        framework,
        current,
        errors=options["calculation_errors"],
        net_revenue=options["net_revenue"],
        ets_share=options["ets_share"],
        prior=prior,
        grid_mix=grid,
    )
    report = legacy.build(current, prior=prior, base=base, grid_mix=grid, **options)
    actual = {
        "checks": [dataclasses.asdict(c) for c in checks],
        "energy_checks": [dataclasses.asdict(c) for c in readiness.energy_checks(current, grid)],
        "category3_checks": [
            dataclasses.asdict(c) for c in readiness._cat3_checks(current.inventory)
        ],
        "editions": {k: sorted(v) for k, v in readiness._editions(current.inventory).items()},
        "edition_changes": readiness._edition_changes(prior.inventory, current.inventory)
        if prior
        else None,
        "basis": basis_of_preparation(current, framework, period_grid=grid is not None),
        "report": report.as_dict(),
        "json": legacy.to_json(report),
        "csv": legacy.to_csv(report),
        "markdown": legacy.to_markdown(report),
    }
    assert json.loads(json.dumps(actual, allow_nan=False)) == case["expected"]
    assert [row.model_dump(mode="json") for row in current.inventory.results] == before
    order = {"blocker": 0, "warning": 1, "info": 2}
    severities = [order[c.level.value] for c in checks]
    assert severities == sorted(severities)


def test_legacy_helpers_are_aliases_with_original_signatures() -> None:
    aliases = {
        "_checks": readiness.readiness_checks,
        "_energy_checks": readiness.energy_checks,
        "_cat3_checks": readiness._cat3_checks,
        "_editions": readiness._editions,
        "_edition_changes": readiness._edition_changes,
        "_basis": basis_of_preparation,
    }
    for name, canonical in aliases.items():
        assert getattr(legacy, name) is canonical
    for name, signature in _BASELINE["signatures"].items():
        assert str(inspect.signature(getattr(legacy, name))) == signature


def test_reference_corpus_exercises_every_existing_check_code() -> None:
    spec = inspect.getsource(readiness)
    # Codes are the second positional constant in Check construction. Period-labelled
    # projections reuse them; no invented code registry or policy is added here.
    import ast

    codes = {
        node.args[1].value
        for node in ast.walk(ast.parse(spec))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Check"
        and len(node.args) > 1
        and isinstance(node.args[1], ast.Constant)
    }
    assert codes == set(_BASELINE["check_codes"])
    assert len(codes) == 20
