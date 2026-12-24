from __future__ import annotations

import pytest

from openscope.planning.domain import targets as targets__targets
from openscope.planning.domain.pathways import run
from tests.support.builders.targets.build import _build
from tests.support.builders.targets.inventory import _inventory
from tests.support.builders.targets.scenario import _scenario


def test_targets_milestones_and_values() -> None:
    d = _build()
    s12, s3 = d.targets
    assert (s12.base_tco2e, s3.base_tco2e) == pytest.approx((100, 100))
    assert s12.scope_shares == {"Scope 1": pytest.approx(0.6), "Scope 2": pytest.approx(0.4)}
    assert [m.year for m in s12.milestones] == [2030, 2035]  # 2030, then every 5 years
    m2030 = s12.milestones[0]
    assert m2030.target_tco2e == pytest.approx(100 * (1 - 0.042 * 5))
    assert m2030.reduction_vs_base == pytest.approx(0.21)
    assert m2030.expected_tco2e == pytest.approx(40)  # heat pumps remove the gas
    assert s12.milestones[-1].gap_tco2e < 0
    assert s3.milestones[-1].expected_tco2e == pytest.approx(80)
    assert s3.milestones[-1].gap_tco2e == pytest.approx(80 - 75)
    assert s3.required_reduction_tco2e == pytest.approx(25)
    assert s3.planned_reduction_tco2e == pytest.approx(20)
    assert "meets the SBTi near-term minimum" in s12.ambition
    assert d.gases == ["CO2", "other gases within factors published only as CO2e"]


def test_lever_contributions_sum_to_planned() -> None:
    d = _build()
    hp = next(lv for lv in d.levers if lv.id == "hp")
    assert hp.scope12_tco2e == pytest.approx(60) and hp.share_of_scope12_reduction == 1.0
    travel = next(lv for lv in d.levers if lv.id == "travel")
    assert travel.scope3_tco2e == pytest.approx(20) and travel.share_of_scope3_reduction == 1.0
    assert travel.share_of_scope12_reduction == 0.0


def test_checks() -> None:
    codes = {c.code for c in _build().checks}
    assert "gap-scope3" in codes and "gap-scope12" not in codes
    assert "science-based" in codes and "target-2030" not in codes

    weak = {c.code for c in _build(target_year=2028, target_rate_scope12=0.02).checks}
    assert {"target-2030", "near-term-horizon", "ambition-scope12"} <= weak
    no_s3 = {c.code for c in _build(target_rate_scope3=0.0).checks}
    assert "scope3-target" in no_s3  # Scope 3 is half of the total

    inv, sc = _inventory(), _scenario(base_year=2024)
    other = targets__targets.build(inv, sc, run(inv, sc), reporting_year=2025)
    assert "base-year-inventory" in {c.code for c in other.checks}
