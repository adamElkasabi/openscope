"""Boundary assertions shared by typed tests, never substitutes for production validation."""

from collections.abc import Mapping
from xml.etree import ElementTree as ET

from support_types import ApiResponse, JsonObject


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
