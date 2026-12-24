"""Exact pre-9a identity behavior at unchanged API/ORM/crypto adapter boundaries."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.interfaces.api.schemas import identity as identity_schemas
from tests.support.contracts.compatibility import (
    assert_native_signature,
    historical_pickle_boundary,
)
from tests.support.contracts.identity_contracts import probe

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

    assert getattr(identity_schemas, name).model_json_schema() == _METADATA["schemas"][name]


@pytest.mark.parametrize("group", _METADATA["signatures"])
def test_original_identity_public_function_signatures(group: str) -> None:
    for name, signature in _METADATA["signatures"][group].items():
        old = {
            "auth": "openscope.api.auth",
            "security": "openscope.api.identity_security",
            "manage": "openscope.api.manage",
        }[group]
        assert_native_signature(old, name, signature)


def test_original_routing_constants_dummy_hash_and_legacy_digest_pickle() -> None:

    from openscope.identity.domain import policies as auth__policies
    from openscope.identity.domain.policies import digest
    from openscope.infrastructure.security import (
        identity_effects as identity_security__identity_effects,
    )
    from openscope.infrastructure.security import passwords as auth__passwords
    from openscope.interfaces.api.middleware import authentication as auth__authentication

    assert _METADATA["cookie"] == auth__authentication.COOKIE
    assert sorted(auth__authentication.PUBLIC) == _METADATA["public"]
    assert sorted(auth__authentication.SELF_SERVICE) == _METADATA["self_service"]
    assert _METADATA["dummy_hash"] == auth__passwords.DUMMY_HASH
    historical_pickle_boundary(_METADATA["digest_pickle"], expected=digest)
    assert identity_security__identity_effects.digest is auth__policies.digest is digest
