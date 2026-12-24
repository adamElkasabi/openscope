import pytest
from pydantic import ValidationError

from openscope.planning.domain.models import LeverSelector, Scenario
from openscope.planning.domain.pathways import run
from tests.support.builders.pathway.inventory import inventory
from tests.support.builders.pathway.lever import lever
from tests.support.builders.pathway.scenario import scenario


def test_ramp() -> None:
    lv = lever("a", "x", 0.5, start_year=2026, ramp_years=4)
    assert [lv.ramp(y) for y in (2025, 2026, 2027, 2029, 2035)] == [0, 0.25, 0.5, 1, 1]


def test_overlapping_levers_do_not_double_count_and_follow_merit_order() -> None:
    inv, desc = inventory(boiler=(1, 100.0))
    cheap = lever("cheap", "boiler", 0.5, annual_opex_change=-1000)  # negative MAC
    dear = lever("dear", "boiler", 0.5, capex=10000, lifetime_years=10)
    r = run(inv, scenario([dear, cheap]), desc)  # given in the "wrong" order
    assert [lv.id for lv in r.levers] == ["cheap", "dear"]
    assert r.levers[0].abatement_tco2e == pytest.approx(50)  # 50 % of 100
    assert r.levers[1].abatement_tco2e == pytest.approx(25)  # 50 % of the remaining 50
    assert r.pathway[-1] == pytest.approx(25)  # 100 x 0.5 x 0.5
    assert r.levers[0].mac == pytest.approx(-1000 / 50)


def test_targets_are_per_scope_group() -> None:
    inv, desc = inventory(gas=(1, 100.0), flights=(3, 100.0))
    r = run(inv, scenario([lever("hp", "gas", 1.0)]), desc)
    # 5 years at 4.2 %/yr and 2.5 %/yr
    assert r.scope12.target_tco2e == pytest.approx(100 * (1 - 0.21))
    assert r.scope3.target_tco2e == pytest.approx(100 * (1 - 0.125))
    assert r.scope12.probability_meets_target == 1.0
    assert r.scope3.probability_meets_target == 0.0
    assert r.scope3.gap_tco2e == pytest.approx(100 - 87.5)
    assert r.target[-1] == pytest.approx(79 + 87.5)


def test_bau_growth_and_monte_carlo_bands() -> None:
    inv, desc = inventory(gas=(1, 100.0))
    sc = scenario(
        [lever("hp", "gas", 0.5, reduction_low=0.2, reduction_high=0.8)],
        bau_growth={"1": 0.1},
        simulations=500,
    )
    r = run(inv, sc, desc)
    assert r.bau[-1] == pytest.approx(100 * 1.1**5)
    assert all(a <= b <= c for a, b, c in zip(r.p10, r.p50, r.p90, strict=True))
    assert r.p10[-1] < r.pathway[-1] < r.p90[-1]
    assert run(inv, sc, desc).p50 == r.p50  # seeded: reproducible


def test_lever_matching_nothing_has_no_mac() -> None:
    inv, desc = inventory(gas=(1, 10.0))
    r = run(inv, scenario([lever("none", "nothing-matches", 0.5)]), desc)
    assert r.levers[0].matched_lines == 0 and r.levers[0].mac is None


def test_selector_filters() -> None:
    inv, desc = inventory(gas=(1, 10.0), flights=(3, 10.0))
    sel = LeverSelector(scopes=[3], scope3_categories=[6])
    matched = [x.activity_id for x in inv.results if sel.matches(x, desc[x.activity_id])]
    assert matched == ["flights"]


@pytest.mark.parametrize(
    ("kw", "msg"),
    [
        ({"target_year": 2020}, "after base_year"),
        ({"levers": [{"id": "a", "name": "a", "selector": {}, "reduction": 0.5,
                      "reduction_low": 0.6, "start_year": 2025}]}, "reduction_low"),
    ],
)  # fmt: skip
def test_scenario_validation(kw: dict[str, object], msg: str) -> None:
    with pytest.raises(ValidationError, match=msg):
        Scenario.model_validate({"base_year": 2025, "target_year": 2030} | kw)
