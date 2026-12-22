"""Narrow schema metadata compatibility, never financial validation policy.

Class documentation must not add wire-schema descriptions; the two Portfolio
classes must retain their original collision-qualified OpenAPI component names.
"""

from typing import cast

from pydantic import JsonValue
from pydantic_core import CoreSchema


def without_class_description(schema: dict[str, JsonValue]) -> None:
    """Preserve the original absence of Pydantic model descriptions.

    Args:
        schema: Generated JSON schema for one documented model.
    """
    schema.pop("description", None)


def portfolio_reference(schema: CoreSchema, module: str) -> CoreSchema:
    """Preserve a historical schema reference without changing Python ownership.

    Args:
        schema: Pydantic-generated model/after-validator schema.
        module: The original Portfolio module used in public schema references.

    Returns:
        The same schema with only its reference prefix restored.
    """
    metadata = cast(dict[str, object], schema)
    reference = metadata.get("ref")
    assert isinstance(reference, str)
    metadata["ref"] = f"{module}.Portfolio:{reference.rsplit(':', 1)[-1]}"
    return schema
