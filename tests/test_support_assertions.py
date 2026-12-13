"""Negative controls for the explicitly bounded frozen-snapshot comparison."""

import math
from typing import Any

import pytest
from support_assertions import assert_snapshot_equal

_FLOAT_PATHS = frozenset({("total",)})


def _step(value: float, direction: float, count: int) -> float:
    for _ in range(count):
        value = math.nextafter(value, direction)
    return value


@pytest.mark.parametrize("expected", [0.5, 1.0, 3.2007483239230585, -1.0, 1e-200, 1e200])
@pytest.mark.parametrize("direction", [-math.inf, math.inf])
def test_selected_float_accepts_four_steps_but_rejects_five(
    expected: float, direction: float
) -> None:
    assert_snapshot_equal(
        {"total": _step(expected, direction, 4)}, {"total": expected}, float_paths=_FLOAT_PATHS
    )
    with pytest.raises(AssertionError, match="total"):
        assert_snapshot_equal(
            {"total": _step(expected, direction, 5)}, {"total": expected}, float_paths=_FLOAT_PATHS
        )


def test_actual_python311_failure_is_within_bound() -> None:
    assert_snapshot_equal(
        {"total": 3.200748323923059},
        {"total": 3.2007483239230585},
        float_paths=_FLOAT_PATHS,
    )
    with pytest.raises(AssertionError):
        assert_snapshot_equal({"total": 3.200748323923059}, {"total": 3.2007483239230585})


@pytest.mark.parametrize(
    ("actual", "expected"),
    [
        ({"total": 1}, {"total": 1.0}),
        ({"total": True}, {"total": 1.0}),
        ({"total": 1.0}, {"total": 1}),
        ({"flag": 1}, {"flag": True}),
        ({"count": True}, {"count": 1}),
        ({"total": "1.0"}, {"total": 1.0}),
        ({"total": None}, {"total": 1.0}),
        ({"total": 1.000001}, {"total": 1.0}),
        ({"total": 1.0, "extra": None}, {"total": 1.0}),
        ({}, {"total": 1.0}),
        ({"b": 2, "a": 1}, {"a": 1, "b": 2}),
        ({"rows": ["b", "a"]}, {"rows": ["a", "b"]}),
        ({"rows": ["a"]}, {"rows": ["a", "b"]}),
        ({"rows": ("a",)}, {"rows": ["a"]}),
        ({"id": "changed"}, {"id": "original"}),
        ({"flag": False}, {"flag": True}),
        ({"total": {"nested": math.nextafter(1.0, math.inf)}}, {"total": {"nested": 1.0}}),
        ({"exact": math.nextafter(1.0, math.inf)}, {"exact": 1.0}),
        ({"total": math.nextafter(0.0, math.inf)}, {"total": 0.0}),
        ({"total": -0.0}, {"total": 0.0}),
        ({"total": math.nan}, {"total": 1.0}),
        ({"total": math.inf}, {"total": math.inf}),
        ({"total": -math.inf}, {"total": -math.inf}),
        ({"total": math.nan}, {"total": math.nan}),
        ({1: "id"}, {"1": "id"}),
        ({True: "id"}, {1: "id"}),
    ],
)
def test_snapshot_rejects_structural_exact_leaf_and_numeric_regressions(
    actual: dict[Any, Any], expected: dict[Any, Any]
) -> None:
    with pytest.raises(AssertionError):
        assert_snapshot_equal(actual, expected, float_paths=_FLOAT_PATHS)


def test_nested_paths_are_explicit_and_reference_is_not_mutated() -> None:
    expected = {"rows": [{"total": 1.0, "id": "kept", "flag": True}], "empty": None}
    actual = {
        "rows": [{"total": math.nextafter(1.0, math.inf), "id": "kept", "flag": True}],
        "empty": None,
    }
    assert_snapshot_equal(actual, expected, float_paths=frozenset({("rows", 0, "total")}))
    assert expected["rows"] == [{"total": 1.0, "id": "kept", "flag": True}]
    with pytest.raises(AssertionError):
        assert_snapshot_equal(actual, expected, float_paths=_FLOAT_PATHS)


def test_equal_json_values_pass_without_tolerance() -> None:
    value = {"items": [1, 2.0, "id", True, False, None, {"zero": 0.0}], "empty": []}
    assert_snapshot_equal(value, value)
