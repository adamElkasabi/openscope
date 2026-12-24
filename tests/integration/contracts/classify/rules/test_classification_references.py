import pytest

from openscope.classify import (
    Decision,
    RuleSet,
)
from openscope.interfaces.library.memory import normalise_supplier
from tests.support.builders.classify.line import line


@pytest.mark.parametrize(
    ("account_name", "rule"),
    [
        ("Salaries and wages", "X-PAYROLL"),
        ("Sales tax payable", "X-TAX"),
        ("Depreciation expense", "X-DEPRECIATION"),
        ("Interest expense", "X-FINANCE"),
        ("Donations", "X-DONATION"),
    ],
)
def test_default_exclusion_rules(account_name: str, rule: str) -> None:
    hit = RuleSet.default().match(line(account_name=account_name))
    assert hit is not None and hit.rule_id == rule and hit.decision == Decision.EXCLUDE


def test_default_rules_do_not_exclude_ordinary_purchases() -> None:
    assert RuleSet.default().match(line(account_name="Consulting fees")) is None


def test_supplier_normalisation() -> None:
    assert normalise_supplier("Northbeam Consulting Ltd.") == "northbeam consulting"
    assert normalise_supplier("NORTHBEAM CONSULTING, LTD") == "northbeam consulting"
