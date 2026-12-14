"""Exact pre-9a identity behavior at unchanged API/ORM/crypto adapter boundaries."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest
from support_identity_contracts import probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/identity-policies-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_identity_policy_boundary(case: dict[str, Any]) -> None:
    assert probe(case) == case["expected"]


_METADATA: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/identity-policies-metadata.json").read_text()
)


@pytest.mark.parametrize("name", _METADATA["schemas"])
def test_original_identity_transport_schemas(name: str) -> None:
    from openscope.api import auth

    assert getattr(auth, name).model_json_schema() == _METADATA["schemas"][name]


@pytest.mark.parametrize("group", _METADATA["signatures"])
def test_original_identity_public_function_signatures(group: str) -> None:
    import inspect

    from openscope.api import auth, identity_security, manage

    module = {"auth": auth, "security": identity_security, "manage": manage}[group]
    for name, signature in _METADATA["signatures"][group].items():
        assert str(inspect.signature(getattr(module, name))) == signature


def test_original_routing_constants_dummy_hash_and_legacy_digest_pickle() -> None:
    import base64
    import pickle

    from openscope.api import auth, identity_security
    from openscope.identity.domain.policies import digest

    assert _METADATA["cookie"] == auth.COOKIE
    assert sorted(auth.PUBLIC) == _METADATA["public"]
    assert sorted(auth.SELF_SERVICE) == _METADATA["self_service"]
    assert _METADATA["dummy_hash"] == auth._DUMMY_HASH
    assert pickle.loads(base64.b64decode(_METADATA["digest_pickle"])) is digest
    assert identity_security.digest is auth.digest is digest
