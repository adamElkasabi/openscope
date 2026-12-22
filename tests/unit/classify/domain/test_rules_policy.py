"""Independent first-match, field-boundary and model metadata expectations."""

import builtins
import re
from dataclasses import FrozenInstanceError
from importlib import resources
from typing import NoReturn

import pytest

from openscope.classify.domain.models import Classification, Decision, LedgerLine, Source
from openscope.classify.domain.rules import Rule, RuleSet


def test_first_match_and_combination_keep_order_and_references_without_io() -> None:
    line = LedgerLine(line_id="A", amount=-123.456, currency="EUR", supplier="ACME Cloud")
    first = Rule(
        "R1",
        "supplier",
        re.compile("acme", re.I),
        Decision.CLASSIFY,
        factor_id="F",
        note="approved mapping",
    )
    second = Rule("R2", "any", re.compile("cloud", re.I), Decision.EXCLUDE)
    left, right = RuleSet([first]), RuleSet([second])

    def forbidden(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("rule policy attempted I/O")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtins, "open", forbidden)
        patch.setattr(resources, "files", forbidden)
        combined = left + right
        assert combined.match(line) is first
        decision = first.classification()
        assert decision.factor_id == "F"
        assert decision.confidence == 1
        assert decision.source == Source.RULE
        assert decision.rationale == "rule R1: approved mapping"
        assert len(left) == len(right) == 1
        assert len(combined) == 2
        assert combined.rules[0] is first
    combined.rules.clear()
    assert len(left) == len(right) == 1
    with pytest.raises(FrozenInstanceError):
        first.__setattr__("note", "changed")
    fresh = first.classification()
    fresh.rationale = "edited"
    assert first.classification().rationale == "rule R1: approved mapping"


@pytest.mark.parametrize("field", ["description", "supplier", "account", "account_name"])
def test_configured_fields_match_only_their_own_text(field: str) -> None:
    row = LedgerLine.model_validate({"line_id": "A", "amount": 1, "currency": "USD", field: "tAx"})
    rule = Rule("R", field, re.compile("tax", re.I), Decision.EXCLUDE)
    assert rule.matches(row)
    assert Rule("any", "any", re.compile("tax", re.I), Decision.EXCLUDE).matches(row)
    assert rule.classification().rationale == "rule R"
    assert not Rule("missing", "description", re.compile("absent"), Decision.EXCLUDE).matches(row)


def test_model_prompt_omits_date_cost_center_and_does_not_mutate_original_amount() -> None:
    line = LedgerLine(line_id="A", amount=123.456, currency="EUR", cost_center="private")
    prompt = line.prompt_view()
    assert prompt["amount"] == 123.46
    assert set(prompt) == {
        "line_id",
        "description",
        "supplier",
        "account",
        "account_name",
        "amount",
        "currency",
    }
    assert line.amount == 123.456


def test_runtime_docs_are_exposed_without_altering_validation_configuration() -> None:
    assert Classification.__doc__
    assert Classification.model_json_schema()["description"] == Classification.__doc__
    assert Classification.model_config == {}

    class DocumentedClassification(Classification):
        """Downstream schema documentation must survive inheritance."""

    assert DocumentedClassification.model_json_schema()["description"] == (
        "Downstream schema documentation must survive inheritance."
    )
