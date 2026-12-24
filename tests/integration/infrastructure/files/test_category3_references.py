from __future__ import annotations

from pathlib import Path

from openscope.factors import FactorRegistry
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.files.factor_importers.desnz import link_cat3
from openscope.interfaces.library.calculator import cat3_kind
from openscope.shared.reporting import Scope
from tests.support.builders.cat3.constants import ELEC, GAS
from tests.support.builders.cat3.names import _names
from tests.support.builders.cat3.reg import reg as reg


def test_desnz_links(reg: FactorRegistry) -> None:
    assert _names(reg, GAS) == ["WTT- fuels / Gaseous fuels / Natural gas / Gross CV"]
    assert [cat3_kind(reg.get(x))[0] for x in reg.get(ELEC).cat3_factor_ids] == [
        "WTT", "WTT-T&D", "T&D"
    ]  # fmt: skip
    district = next(f for f in reg if f.name.startswith("Heat and steam") and "District" in f.name)
    assert len(district.cat3_factor_ids) == 3  # WTT, WTT of distribution loss, distribution loss
    hgv = next(f for f in reg if f.name.startswith("Delivery vehicles / HGV (all diesel)"))
    assert all("refrigerated" not in n for n in _names(reg, hgv.factor_id))
    linked = [f for f in reg if f.cat3_factor_ids]
    assert len(linked) == 552
    assert all(f.scope in (Scope.SCOPE_1, Scope.SCOPE_2) for f in linked)
    assert all(x in reg for f in linked for x in f.cat3_factor_ids)


def test_link_cat3_prefers_same_name_only_on_ties() -> None:
    def f(fid: str, name: str) -> EmissionFactor:
        return EmissionFactor(factor_id=fid, name=name, activity_unit="km", co2e_kg=1, source="t")

    out = link_cat3([
        f("D-5_303_3095_4", "Delivery vehicles / HGV (all diesel) / Rigid"),
        f("D-28_906_3095_4", "WTT- delivery vehs & freight / WTT- HGV (all diesel) / Rigid"),
        f("D-28_907_3095_4", "WTT- freight / WTT- HGV refrigerated (all diesel) / Rigid"),
    ])  # fmt: skip
    assert out[0].cat3_factor_ids == ("D-28_906_3095_4",)


def test_csv_round_trip(reg: FactorRegistry, tmp_path: Path) -> None:
    out = tmp_path / "f.csv"
    FactorRegistry([reg.get(ELEC)]).to_csv(out)
    assert FactorRegistry.from_csv(out).get(ELEC).cat3_factor_ids == reg.get(ELEC).cat3_factor_ids
