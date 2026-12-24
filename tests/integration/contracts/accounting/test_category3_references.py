from __future__ import annotations

import pytest

from openscope.accounting.domain.inventory import Inventory
from openscope.factors import FactorRegistry
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.files.activities import read_activities
from openscope.interfaces.library.calculator import Calculator
from openscope.reporting.application.build_disclosure import build
from openscope.reporting.domain.models import Period
from openscope.shared.reporting import Scope, Scope2Method, Scope3Category
from tests.support.builders.cat3.act import _act
from tests.support.builders.cat3.constants import ELEC, EX, GAS
from tests.support.builders.cat3.reg import reg as reg


def test_derivation_matches_manual_lines(reg: FactorRegistry) -> None:
    gas = _act("gas", 850_000, "kWh", 1, GAS, site="HQ", description="Boiler gas")
    derived = Calculator(reg, "AR5", derive_cat3=True).calculate_many([gas])
    wtt = next(r for r in derived.results if r.activity_id == "gas:WTT")
    manual = Calculator(reg, "AR5").calculate(
        _act("m", 850_000, "kWh", 3, "DESNZ-2025-11_100_1004_6", scope3_category=3)
    )
    assert wtt.co2e_kg == pytest.approx(manual.co2e_kg)
    assert wtt.scope3_category == Scope3Category.FUEL_AND_ENERGY_RELATED
    assert wtt.derived_from == "gas" and wtt.site == "HQ"
    assert wtt.trace[0].startswith("Derived from Scope 1 activity gas")
    assert derived.derived[0].description == (
        "Boiler gas: well-to-tank (upstream extraction, processing and transport of the energy)"
    )
    assert not Calculator(reg, "AR5").calculate_many([gas]).derived  # off by default


def test_electricity_once_per_site_and_units(reg: FactorRegistry) -> None:
    supplier = EmissionFactor(
        factor_id="SUPPLIER-GRID", name="Supplier tariff", activity_unit="kWh", co2e_kg=0.2,
        source="t", scope=Scope.SCOPE_2, scope2_method=Scope2Method.MARKET_BASED,
        cat3_factor_ids=("DESNZ-2025-13_402_4000_5",),
    )  # fmt: skip
    reg = reg.merge(FactorRegistry([supplier]))
    acts = [
        _act("hq-lb", 600, "MWh", 2, ELEC, site="HQ", scope2_method=Scope2Method.LOCATION_BASED),
        _act("hq-mb", 600, "MWh", 2, "SCOPE2-EAC-RENEWABLE", site="HQ",
             scope2_method=Scope2Method.MARKET_BASED),
        # a site reported market-based only: its grid electricity still has upstream emissions
        _act("shop-mb", 100, "MWh", 2, "SUPPLIER-GRID", site="Shop",
             scope2_method=Scope2Method.MARKET_BASED),
    ]  # fmt: skip
    batch = Calculator(reg, "AR5", derive_cat3=True).calculate_many(acts)
    sources = sorted({r.derived_from for r in batch.results if r.derived_from})
    assert sources == ["hq-lb", "shop-mb"]
    td = next(r for r in batch.results if r.activity_id == "hq-lb:T&D")
    assert td.converted_quantity == pytest.approx(600_000)  # MWh -> kWh


def test_lines_already_reported_are_not_derived_again(reg: FactorRegistry) -> None:
    acts = [
        _act("el", 850, "MWh", 2, ELEC, site="HQ"),
        _act("td", 850, "MWh", 3, "DESNZ-2025-13_402_4000_5", scope3_category=3),
    ]
    batch = Calculator(reg, "AR5", derive_cat3=True).calculate_many(acts)
    ids = {r.activity_id for r in batch.results}
    assert ids == {"el", "td", "el:WTT", "el:WTT-T&D"}
    assert batch.cat3_skipped == ["el: DESNZ-2025-13_402_4000_5"]


def test_disclosure_checks(reg: FactorRegistry) -> None:
    acts = read_activities(EX / "uk_demo_activities.csv")
    on = Inventory(Calculator(reg, "AR5", derive_cat3=True).calculate_many(acts).results)
    off = Inventory(Calculator(reg, "AR5").calculate_many(acts).results)
    codes_on = {c.code for c in build(Period(on, 2025, "AR5")).checks}
    codes_off = {c.code for c in build(Period(off, 2025, "AR5")).checks}
    assert "cat3-derived" in codes_on and "cat3-missing" not in codes_on
    assert "cat3-missing" in codes_off
    assert on.total_t() == pytest.approx(650.0, abs=0.05)  # the demo stays at 650 t
