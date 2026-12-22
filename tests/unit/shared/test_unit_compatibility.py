"""Compatibility and immutable-value guarantees for the moved physical units."""

import pickle
from dataclasses import FrozenInstanceError

import pytest

from openscope.shared import units
from openscope.shared import units as legacy__units
from openscope.shared.errors import UnitError


def test_legacy_unit_exports_are_identical() -> None:
    for name in units.__all__:
        assert getattr(legacy__units, name) is getattr(units, name)
    assert units.get_unit(" KWH ") is units.get_unit("kWh")


def _set_attribute(value: object, name: str, replacement: object) -> None:
    setattr(value, name, replacement)


def test_unit_values_remain_frozen_and_pickleable() -> None:
    unit = units.get_unit("kWh")
    with pytest.raises(FrozenInstanceError):
        _set_attribute(unit, "to_base", 2.0)
    assert pickle.loads(pickle.dumps(unit)) == unit
    # The native round trip above survives; removed-path pickles deliberately fail.
    with pytest.raises(ModuleNotFoundError, match="openscope.units"):
        pickle.loads(b"copenscope.units\nUnit\n.")


def test_compatibility_checks_keep_currency_dimensions_distinct() -> None:
    assert units.is_compatible("MWh", "kWh")
    assert not units.is_compatible("USD", "EUR")
    assert not units.is_compatible("L", "kg")
    with pytest.raises(UnitError, match="Unknown unit"):
        units.is_compatible("not-a-unit", "kg")
