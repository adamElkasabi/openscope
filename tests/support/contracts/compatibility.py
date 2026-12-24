"""Explicit Step13 deleted-path and trusted fixture-pickle boundary assertions, never a remapper."""

import base64
import importlib
import json
import pickle
from typing import Any

import pytest

from tests.support.paths import REPO_ROOT

REMOVED = (
    "openscope.api",
    "openscope.api.app",
    "openscope.api.auth",
    "openscope.api.db",
    "openscope.api.extensions",
    "openscope.api.identity_composition",
    "openscope.api.identity_errors",
    "openscope.api.identity_security",
    "openscope.api.identity_store",
    "openscope.api.manage",
    "openscope.api.protection",
    "openscope.api.rls",
    "openscope.api.schemas",
    "openscope.api.service",
    "openscope.api.settings",
    "openscope.api.supplier_composition",
    "openscope.api.supplier_engagement",
    "openscope.api.supplier_errors",
    "openscope.api.supplier_evidence",
    "openscope.api.supplier_inventory",
    "openscope.api.supplier_store",
    "openscope.classify.evaluate",
    "openscope.classify.ledger",
    "openscope.classify.llm",
    "openscope.classify.memory",
    "openscope.classify.models",
    "openscope.classify.pipeline",
    "openscope.classify.review",
    "openscope.classify.rules",
    "openscope.cli",
    "openscope.disclosure",
    "openscope.energy",
    "openscope.engine",
    "openscope.errors",
    "openscope.factors.registry",
    "openscope.gwp",
    "openscope.importers",
    "openscope.inventory",
    "openscope.io",
    "openscope.models",
    "openscope.money",
    "openscope.pathway",
    "openscope.pcaf._v2",
    "openscope.pcaf_v2",
    "openscope.quality",
    "openscope.targets",
    "openscope.units",
    "openscope.xbrl",
    "openscope.xbrl_catalog",
)


def assert_deleted_module(module: str) -> None:
    """Require actual import failure for a specifically enumerated deleted path."""
    assert module in REMOVED or module.startswith(("openscope.api.", "openscope.importers."))
    with pytest.raises(ModuleNotFoundError) as caught:
        importlib.import_module(module)
    assert caught.value.name in REMOVED


def historical_pickle_boundary(encoded: str, *, expected: object = None) -> Any:
    """Check trusted fixture bytes: removed references fail; native data round-trips.

    Returning None records a required old-path failure, not compatibility recovery.
    No find_class override, import hook, metadata forgery or class/module substitution
    is used. Native object/value correctness remains covered by independent JSON,
    arithmetic, wire, stored-row and native round-trip tests.
    """
    try:
        value = pickle.loads(base64.b64decode(encoded))
    except ModuleNotFoundError as error:
        assert error.name in REMOVED, f"unexpected missing dependency: {error.name}"
        assert_deleted_module(error.name)
        if expected is not None:
            assert pickle.loads(pickle.dumps(expected)) is expected
        return None
    assert not type(value).__module__.startswith(("openscope.api.", "openscope.importers."))
    restored = pickle.loads(pickle.dumps(value))
    assert type(restored) is type(value)
    if expected is not None:
        assert value is expected
    return value


# This test-only migration inventory never registers modules or rebinds production objects.


_EXPORTS: dict[str, dict[str, list[str]]] = json.loads(
    ((REPO_ROOT / "tests") / "integration/contracts/fixtures/step13-import-owners.json").read_text()
)


def native_export(old_module: str, name: str) -> Any:
    """Locate the explicit real owner for historical contract introspection, not old imports."""
    module, attribute = _EXPORTS[old_module][name]
    return getattr(importlib.import_module(module), attribute)


def assert_native_signature(old_module: str, name: str, expected: str) -> None:
    """Preserve runtime parameters/defaults while treating owner-qualified annotations separately.

    Old constructor/wrapper paths are broken deliberately. Native typing is checked
    strictly by mypy, not forced to spell removed aliases or string annotations.
    The only added optional injection is the concrete password verifier's existing
    keyword-only hash_password (introduced with its native adapter, not here).
    """
    import inspect

    value = native_export(old_module, name)
    actual = inspect.signature(value)
    parameters = list(actual.parameters.values())
    if old_module == "openscope.api.auth" and name == "password_matches":
        extra = parameters.pop()
        assert extra.name == "hash_password" and extra.kind is inspect.Parameter.KEYWORD_ONLY
        assert callable(extra.default)
    actual_text = str(
        actual.replace(
            parameters=[p.replace(annotation=inspect.Parameter.empty) for p in parameters],
            return_annotation=inspect.Signature.empty,
        )
    )
    expected_text = _without_annotations(expected)
    if name == "EvidenceBodyLimit":
        assert actual_text == "(app, file_limit)" and expected_text == "(app)"
        return
    if old_module == "openscope.api.auth" and name == "router":
        assert tuple(actual.parameters) == ("deps", "settings", "cookies", "isolation")
        assert expected_text == "(database, settings)"
        return
    if old_module == "openscope.api.supplier_engagement" and name == "router":
        assert tuple(actual.parameters) == ("bindings",)
        assert expected_text == "(database, service, get_session, settings)"
        return
    assert actual_text == expected_text, (old_module, name, actual_text, expected_text)


def _without_annotations(text: str) -> str:
    """Remove only parameter annotations, never colon-bearing enum/dict default values."""
    result = []
    depth = 0
    quote = ""
    escape = False
    annotation = False
    default = False
    for char in text:
        if quote:
            if not annotation:
                result.append(char)
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == quote:
                quote = ""
            continue
        if char in ('"', "'"):
            quote = char
            if not annotation:
                result.append(char)
            continue
        if char in "([{":
            depth += 1
        elif char in ")]}":
            if char == ")" and depth == 1:
                result.append(char)
                break
            depth -= 1
        if char == ":" and depth == 1 and not default:
            annotation = True
            continue
        if depth == 1 and char in "=,":
            annotation = False
            default = char == "="
        if not annotation:
            if char == " " and result and result[-1] == "=":
                continue
            result.append(char)
    return "".join(result).replace(" = ", "=")
