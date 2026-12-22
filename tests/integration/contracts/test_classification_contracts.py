"""Original schemas, ordered rule decisions/errors and full sample-ledger contracts."""

import copy
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from support_step13 import historical_pickle_boundary

from openscope import classify
from openscope.classify.application.classify_ledger import classify_ledger as classify_ledger
from openscope.classify.application.classify_ledger import summarise as summarise
from openscope.classify.domain import models
from openscope.classify.domain import models as legacy_models__models
from openscope.classify.domain.rules import Rule, RuleSet
from openscope.infrastructure.datasets.classification_rules import load_default_rules
from openscope.infrastructure.files.classification_ledger import read_ledger as read_ledger
from openscope.infrastructure.files.classification_rules import load_rule_csv, read_rule_rows
from openscope.interfaces.library.rules import Rule as LegacyRule
from openscope.interfaces.library.rules import RuleSet as LegacyRuleSet
from openscope.shared.errors import OpenScopeError

_BASELINE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/classification-before.json").read_text()
)
_EXAMPLES = Path(__file__).parents[3] / "examples"


def _snapshot(rules: RuleSet) -> dict[str, Any]:
    lines = [models.LedgerLine.model_validate(row) for row in _BASELINE["lines"]]
    matches: list[dict[str, Any] | None] = []
    for line in lines:
        rule = rules.match(line)
        matches.append(
            None
            if rule is None
            else {
                "rule": rule.rule_id,
                "classification": rule.classification().model_dump(mode="json"),
            }
        )
    return {
        "rules": [
            {
                "rule_id": rule.rule_id,
                "field": rule.field,
                "pattern": rule.pattern.pattern,
                "flags": rule.pattern.flags,
                "decision": rule.decision.value,
                "scope3_category": rule.scope3_category.value if rule.scope3_category else None,
                "factor_id": rule.factor_id,
                "note": rule.note,
            }
            for rule in rules.rules
        ],
        "length": len(rules),
        "matches": matches,
    }


def test_schema_structure_enums_and_public_model_identities_are_unchanged() -> None:
    for name, schema in _BASELINE["schemas"].items():
        actual = getattr(models, name).model_json_schema()
        original_structure = copy.deepcopy(actual)
        # Five previously undocumented classes now have public Python docs;
        # Pydantic includes those descriptions in generated schemas as well.
        documented = {"Classification", "ClassifiedLine", "Decision", "Source", "Status"}
        for definition in [original_structure, *original_structure.get("$defs", {}).values()]:
            title = definition.get("title")
            if title in documented:
                assert definition.pop("description") == getattr(models, title).__doc__
        assert original_structure == schema
    for name, values in _BASELINE["enums"].items():
        assert {item.name: item.value for item in getattr(models, name)} == values
    for name in models.__all__:
        assert getattr(legacy_models__models, name) is getattr(models, name)
        if name != "Source":
            assert getattr(classify, name) is getattr(models, name)
    assert LegacyRule is Rule
    assert LegacyRuleSet.match is RuleSet.match
    assert LegacyRuleSet.__init__ is RuleSet.__init__


@pytest.mark.parametrize("case", _BASELINE["model_inputs"])
def test_original_model_acceptance_prompt_and_validation_errors(case: dict[str, Any]) -> None:
    model = getattr(models, case["model"])
    actual: dict[str, Any]
    try:
        value = model.model_validate(case["input"])
    except ValidationError as error:
        actual = {"errors": error.errors(include_url=False)}
    else:
        actual = {
            "value": value.model_dump(mode="json"),
            "prompt": value.prompt_view() if isinstance(value, models.LedgerLine) else None,
        }
    assert json.loads(json.dumps(actual)) == case["expected"]


@pytest.mark.parametrize("case", _BASELINE["csv_cases"], ids=lambda case: str(case["name"]))
def test_original_csv_rules_and_error_messages(case: dict[str, Any], tmp_path: Path) -> None:
    actual: dict[str, Any]
    try:
        rules = RuleSet(read_rule_rows(case["csv"].splitlines(), "rules.csv"))
    except OpenScopeError as error:
        actual = {"error": type(error).__name__, "message": str(error)}
    else:
        actual = _snapshot(rules)
    assert actual == case["expected"]
    path = tmp_path / "rules.csv"
    path.write_text(case["csv"])
    if "error" in case["expected"]:
        for loader in [load_rule_csv, LegacyRuleSet.from_csv]:
            with pytest.raises(OpenScopeError) as caught:
                loader(path)
            assert str(caught.value) == case["expected"]["message"].replace(
                "rules.csv:", f"{path}:"
            )
    else:
        assert _snapshot(load_rule_csv(path)) == case["expected"]
        assert _snapshot(LegacyRuleSet.from_csv(path)) == case["expected"]


def test_packaged_rules_combination_and_complete_sample_ledger_are_unchanged() -> None:
    assert _snapshot(load_default_rules()) == _BASELINE["default"]
    rules = load_default_rules() + load_rule_csv(_EXAMPLES / "classification_rules_example.csv")
    assert _snapshot(rules) == _BASELINE["combined"]
    output = classify_ledger(read_ledger(_EXAMPLES / "ledger_sample.csv"), rules)
    assert [row.model_dump(mode="json") for row in output] == _BASELINE["ledger_classified"]
    assert summarise(output) == _BASELINE["ledger_summary"]
    legacy = LegacyRuleSet.default() + LegacyRuleSet.from_csv(
        _EXAMPLES / "classification_rules_example.csv"
    )
    assert type(legacy) is LegacyRuleSet
    assert _snapshot(legacy) == _BASELINE["combined"]


def test_genuine_original_pickles_resolve_to_canonical_values_and_legacy_loading_set() -> None:
    for name, payload in _BASELINE["legacy_pickles"].items():
        value = historical_pickle_boundary(payload)
        if value is None:
            continue
        if name == "RuleSet":
            assert type(value) is LegacyRuleSet
            assert _snapshot(value) == _BASELINE["combined"]
        elif name == "Rule":
            assert type(value) is Rule
            assert value.classification().source == models.Source.RULE
        else:
            assert type(value) is getattr(models, name)
        assert type(pickle.loads(pickle.dumps(value))) is type(value)
