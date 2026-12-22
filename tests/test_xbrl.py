from __future__ import annotations

import pytest

from openscope.reporting.composition import to_xbrl as to_xbrl
from openscope.reporting.domain.models import Disclosure as Disclosure
from openscope.reporting.domain.models import Framework as Framework
from openscope.reporting.domain.models import Row as Row


def disclosure(year: int | None = 2025) -> Disclosure:
    return Disclosure(
        framework=Framework.ESRS,
        title="Example",
        reporting_year=year,
        prior_year=2024,
        base_year=2024,
        rows=[
            Row(
                key="scope1",
                label="Scope 1",
                reference="E1-6",
                unit="tCO2e",
                current=123.4567,
                prior=100,
                base=100,
            )
        ],
        checks=[],
        basis=[],
        revenue_currency=None,
    )


def test_xbrl_omits_missing_and_rejects_conflicting_comparatives() -> None:
    d = disclosure()
    d.rows[0].base = 90
    with pytest.raises(ValueError, match="Conflicting facts"):
        to_xbrl(d, "Example", "https://example.org")
    d.rows[0].base = None
    assert "123.457" in to_xbrl(d, "Example", "https://example.org")


@pytest.mark.parametrize("year", [None, -1, 10000])
def test_xbrl_requires_valid_year(year: int | None) -> None:
    with pytest.raises(ValueError):
        to_xbrl(disclosure(year), "Example", "https://example.org")


def test_xbrl_rejects_non_esrs_nonfinite_and_missing_entity() -> None:
    d = disclosure()
    d.framework = Framework.ISSB
    with pytest.raises(ValueError, match="ESRS"):
        to_xbrl(d, "Example", "https://example.org")
    d.framework = Framework.ESRS
    with pytest.raises(ValueError, match="identifier"):
        to_xbrl(d, " ", "https://example.org")
    d.rows[0].current = float("inf")
    with pytest.raises(ValueError, match="finite"):
        to_xbrl(d, "Example", "https://example.org")


def test_large_conflicts_not_hidden_by_relative_tolerance() -> None:
    d = disclosure()
    d.rows[0].prior = 1e12
    d.rows[0].base = 1e12 + 500
    with pytest.raises(ValueError, match="Conflicting"):
        to_xbrl(d, "Example", "https://example.org")


def test_blocking_inventory_cannot_be_exported_as_xbrl() -> None:
    from openscope.shared.validation import Check as Check
    from openscope.shared.validation import Level as Level

    d = disclosure()
    d.checks.append(Check(Level.BLOCKER, "scope2-coverage-gap", "Incomplete contractual boundary"))
    with pytest.raises(ValueError, match="blocking"):
        to_xbrl(d, "Example", "https://example.org")
