from __future__ import annotations

from openscope.infrastructure.files import pcaf_templates as pcaf__pcaf_templates
from openscope.pcaf.schemas import v2 as pcaf__v2
from tests.support.builders.pcaf_v2.case import case
from tests.support.builders.pcaf_v2.constants import CASES


def test_templates_have_independent_references_and_validate() -> None:
    assert set(pcaf__pcaf_templates.templates()) == {c["id"] for c in CASES}
    for key, value in pcaf__pcaf_templates.templates().items():
        assert value == case(key)
        pcaf__v2.Portfolio.model_validate(value)
