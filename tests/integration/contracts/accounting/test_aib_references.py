from __future__ import annotations

import pytest

from openscope.accounting.domain.energy import (
    MIX_GRID,
    MIX_RESIDUAL,
    MIX_STATED,
    GridMix,
    energy_mix,
)
from openscope.reporting.application.build_disclosure import build
from openscope.reporting.domain.models import Period
from tests.support.builders.aib.inventory import _inventory


def test_residual_mix_splits_uncertified_electricity() -> None:
    m = energy_mix(_inventory())
    assert m.electricity_total == pytest.approx(1000)
    assert m.electricity_fossil == pytest.approx(984)
    assert m.electricity_renewable_mix == pytest.approx(16)
    assert m.undetermined == 0 and m.mix_basis == {MIX_RESIDUAL: pytest.approx(1000)}
    # the residual mix is preferred over a stated mix and the production mix
    assert energy_mix(_inventory(), GridMix(0.5, 0.2, 0.3)).mix_basis.keys() == {MIX_RESIDUAL}


def test_stated_mix_then_production_mix() -> None:
    m = energy_mix(_inventory(residual=False), GridMix(0.5, 0.2, 0.3))
    assert m.mix_basis.keys() == {MIX_STATED} and m.nuclear == pytest.approx(200)

    p = energy_mix(_inventory(residual=False))
    assert p.mix_basis.keys() == {MIX_GRID}
    assert p.fossil == pytest.approx(427.7) and p.renewable == pytest.approx(572.3)

    none = energy_mix(_inventory(residual=False, production=False))
    assert none.fossil is None and none.undetermined == pytest.approx(1000)


def test_disclosure_uses_residual_mix_without_warning() -> None:
    d = build(Period(_inventory(), 2025, "AR6"))
    rows = {r.key: r for r in d.rows}
    assert rows["energy_fossil"].current == pytest.approx(984)
    assert rows["energy_renewable_share"].current == pytest.approx(1.6)
    codes = {c.code for c in d.checks}
    assert "energy-mix" not in codes and "energy-mix-basis" in codes
    assert any("residual mix" in p for p in d.basis)
