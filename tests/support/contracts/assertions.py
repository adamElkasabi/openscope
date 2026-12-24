"""Boundary assertions shared by typed tests, never substitutes for production validation."""

import math
from collections.abc import Mapping
from xml.etree import ElementTree as ET

from tests.support.contracts.types import ApiResponse, JsonObject


def json_object(response: ApiResponse) -> JsonObject:
    """Read a response object while asserting its expected JSON shape.

    Args:
        response: HTTP response returned by the actual test client.

    Returns:
        The response object, with dynamic JSON values retained for rejection tests.

    Raises:
        AssertionError: If the response is not an object with string keys.
    """
    value: object = response.json()
    assert isinstance(value, dict)
    assert all(isinstance(key, str) for key in value)
    return value


def required_element(
    parent: ET.Element, path: str, namespaces: Mapping[str, str] | None = None
) -> ET.Element:
    """Find an XML element and fail explicitly if it is absent.

    Args:
        parent: Parsed XML element to search.
        path: ElementTree path expression.
        namespaces: Namespace-prefix bindings used by the expression.

    Returns:
        The matching element.

    Raises:
        AssertionError: If the element does not exist.
    """
    element = parent.find(path, dict(namespaces) if namespaces is not None else None)
    assert element is not None, f"Required XML element missing: {path}"
    return element


def required_text(element: ET.Element) -> str:
    """Read text from a required element.

    Args:
        element: Element whose text is required by the assertion.

    Returns:
        The non-null text, including an empty string if explicitly present.

    Raises:
        AssertionError: If the element has no text.
    """
    assert element.text is not None
    return element.text


def assert_snapshot_equal(
    actual: object,
    expected: object,
    *,
    float_paths: frozenset[tuple[str | int, ...]] = frozenset(),
) -> None:
    """Compare JSON snapshots exactly except explicitly selected float leaves.

    Selected finite, nonzero floats may differ by at most four representable
    steps. Python 3.12 changed float summation; the frozen inventory's sums and
    derived shares differ by up to three steps on 3.11. This is not an accounting
    materiality tolerance. Zero remains exact, with no absolute tolerance floor.

    Args:
        actual: Observed JSON-shaped snapshot.
        expected: Frozen reference, never rewritten or normalized.
        float_paths: Explicit paths permitting four float steps, all others exact.

    Raises:
        AssertionError: If types, key/list order, exact leaves or float bounds differ.
    """

    def compare(observed: object, reference: object, path: tuple[str | int, ...]) -> None:
        assert type(observed) is type(reference), f"{path}: snapshot type changed"
        if isinstance(reference, dict):
            assert isinstance(observed, dict)
            assert all(type(key) is str for key in reference), f"{path}: non-JSON key"
            assert all(type(key) is str for key in observed), f"{path}: non-JSON key"
            assert list(observed) == list(reference), f"{path}: snapshot keys/order changed"
            for key, value in reference.items():
                compare(observed[key], value, (*path, key))
        elif isinstance(reference, list):
            assert isinstance(observed, list)
            assert len(observed) == len(reference), f"{path}: snapshot length changed"
            for index, (left, right) in enumerate(zip(observed, reference, strict=True)):
                compare(left, right, (*path, index))
        elif isinstance(reference, float):
            assert isinstance(observed, float)
            assert math.isfinite(observed) and math.isfinite(reference), f"{path}: nonfinite float"
            if path in float_paths and reference != 0.0:
                lower = upper = reference
                for _ in range(4):
                    lower = math.nextafter(lower, -math.inf)
                    upper = math.nextafter(upper, math.inf)
                assert lower <= observed <= upper, f"{path}: {observed!r} != {reference!r} (4 ULP)"
            else:
                assert observed == reference, f"{path}: {observed!r} != {reference!r}"
            if reference == 0.0:
                assert math.copysign(1.0, observed) == math.copysign(1.0, reference), path
        else:
            assert observed == reference, f"{path}: {observed!r} != {reference!r}"

    compare(actual, expected, ())
