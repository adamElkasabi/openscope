"""Shared error identities and backward-compatible exception contracts."""

import pickle

import pytest

from openscope import errors as legacy
from openscope.shared import errors


@pytest.mark.parametrize(
    ("error_type", "legacy_type", "code"),
    [
        (errors.OpenScopeError, legacy.OpenScopeError, "openscope.error"),
        (errors.UnitError, legacy.UnitError, "units.invalid"),
        (errors.FactorError, legacy.FactorError, "factors.invalid"),
        (errors.GWPError, legacy.GWPError, "gwp.unavailable"),
    ],
)
def test_error_contract(
    error_type: type[errors.OpenScopeError],
    legacy_type: type[errors.OpenScopeError],
    code: str,
) -> None:
    error = error_type("original message", "detail")
    assert error_type is legacy_type
    assert isinstance(error, errors.OpenScopeError)
    assert error.args == ("original message", "detail")
    assert str(error) == "('original message', 'detail')"
    assert error.code == code
    restored = pickle.loads(pickle.dumps(error))
    assert type(restored) is error_type and restored.args == error.args
    with pytest.raises(legacy_type, match="original message"):
        raise error


def test_historical_pickle_resolves_legacy_module() -> None:
    # Protocol-0 GLOBAL fixture represents an exception serialized before the move.
    payload = b"copenscope.errors\nUnitError\n(Vunknown unit\ntR."
    restored = pickle.loads(payload)
    assert type(restored) is errors.UnitError
    assert restored.args == ("unknown unit",)
