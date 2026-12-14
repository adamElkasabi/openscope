"""Direct layout tests keep section edits independent from inventory workflow setup."""

import pytest

from openscope.reporting.domain.models import Framework
from openscope.reporting.domain.tables import TableValues, build_table
from openscope.reporting.domain.xbrl_facts import ExportFact


def test_metric_projection_distinguishes_absent_period_category_zero_and_unknown() -> None:
    values = TableValues({}, {}, None)
    category = values.row("scope3_cat_1", "Category", "Ref")
    assert (category.current, category.prior, category.base) == (0.0, 0.0, None)
    scope = values.row("scope1", "Scope 1", "Ref")
    assert (scope.current, scope.prior, scope.base) == (None, None, None)
    values.current["scope3_cat_1"] = None
    assert values.row("scope3_cat_1", "Category", "Ref").current is None


@pytest.mark.parametrize("framework", [Framework.ESRS, Framework.ISSB])
def test_layout_builds_fresh_rows_without_mutating_inputs(framework: Framework) -> None:
    current: dict[str, float | None] = {"scope1": 10, "scope3_cat_6": 3}
    values = TableValues(current, None, None)
    _, first = build_table(framework, values, [], ets_share=None, revenue_currency=None)
    _, second = build_table(framework, values, [], ets_share=None, revenue_currency=None)
    assert first == second and all(a is not b for a, b in zip(first, second, strict=True))
    first[0].label = "Changed by caller"
    assert second[0].label != first[0].label
    assert current == {"scope1": 10, "scope3_cat_6": 3}


def test_category_union_is_sorted_and_baseline_only_categories_get_current_zero() -> None:
    values = TableValues({}, {"scope3_cat_6": 3}, {"scope3_cat_15": 2, "scope3_cat_2": 1})
    _, rows = build_table(Framework.ESRS, values, [], ets_share=None, revenue_currency=None)
    categories = [r for r in rows if r.key.startswith("scope3_cat_")]
    assert [r.key for r in categories] == ["scope3_cat_2", "scope3_cat_6", "scope3_cat_15"]
    assert [(r.current, r.prior, r.base) for r in categories] == [(0, 0, 1), (0, 3, 0), (0, 0, 2)]


@pytest.mark.parametrize("framework", [Framework.ESRS, Framework.ISSB])
def test_framework_layout_does_not_leak_esrs_rows_into_issb(framework: Framework) -> None:
    _, rows = build_table(
        framework, TableValues({}, None, None), [], ets_share=0.25, revenue_currency="EUR"
    )
    sections = {r.section for r in rows}
    if framework == Framework.ESRS:
        assert sections == {"E1-6", "E1-5"}
        assert next(r for r in rows if r.key == "scope1_ets").current == 25
    else:
        assert sections == {"S2"}
        assert not any(r.key.startswith(("energy_", "intensity_", "biogenic")) for r in rows)


@pytest.mark.parametrize("undetermined, present", [(None, False), (0.0, False), (1.0, True)])
def test_energy_diagnostic_visibility_retains_unknown_vs_positive_semantics(
    undetermined: float | None,
    present: bool,
) -> None:
    _, rows = build_table(
        Framework.ESRS,
        TableValues({"energy_undetermined": undetermined}, None, None),
        [],
        ets_share=None,
        revenue_currency=None,
    )
    assert any(r.key == "energy_undetermined" for r in rows) is present
    assert next(r for r in rows if r.key == "energy_self_generated").current is None


def test_revenue_intensities_do_not_invent_comparative_revenue_boundaries() -> None:
    metrics: dict[str, float | None] = {
        "intensity_location": 10.0,
        "intensity_market": 8.0,
        "energy_intensity": 2.0,
    }
    _, rows = build_table(
        Framework.ESRS,
        TableValues(metrics, metrics, metrics),
        [],
        ets_share=None,
        revenue_currency="GBP",
    )
    intensities = [r for r in rows if r.key in metrics]
    assert len(intensities) == 3
    assert all(r.prior is None and r.base is None and "GBP" in r.unit for r in intensities)


def test_named_fact_retains_tuple_equality_unpacking_and_field_access() -> None:
    fact = ExportFact("Concept", "current", "tCO2e", 3, "1.000")
    assert fact == ("Concept", "current", "tCO2e", 3, "1.000")
    assert fact.context_id == fact[1] and fact.unit_id == fact[2]
    assert fact._fields == ("concept", "context_id", "unit_id", "decimals", "text")
    with pytest.raises(AttributeError):
        fact.text = "changed"  # type: ignore[misc]
