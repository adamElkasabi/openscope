"""Full pre-7c calculations and public method tuples, frozen before production edits."""

import gzip
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from openscope import pcaf_v2
from openscope.pcaf import _v2
from openscope.pcaf.dispatch import calculate
from openscope.pcaf.schemas import v2

_VERSION = f"3.{min(sys.version_info.minor, 13)}"
_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / f"fixtures/pcaf-methods-before-{_VERSION}.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_pre_extraction_method_and_complete_calculation_contract(case: dict[str, Any]) -> None:
    expected = case["expected"]
    if "errors" in expected:
        with pytest.raises(ValidationError) as caught:
            v2.Portfolio.model_validate(case["input"])
        assert (
            json.loads(
                json.dumps(
                    caught.value.errors(include_url=False, include_context=False), default=str
                )
            )
            == expected["errors"]
        )
        return
    portfolio = v2.Portfolio.model_validate(case["input"])
    assert portfolio.model_dump(mode="json") == expected["dump"]
    methods = [
        {
            "values": _v2.method_values(e, portfolio),
            "types": [type(n).__name__ for n in _v2.method_values(e, portfolio)],
        }
        for e in portfolio.exposures
        if isinstance(e, v2.Included)
    ]
    assert json.loads(json.dumps(methods)) == expected["methods"]
    # Check public tuple type/identity and complete serialization order, not a few totals.
    assert pcaf_v2.method_values is _v2.method_values
    for e in portfolio.exposures:
        if isinstance(e, v2.Included):
            assert type(pcaf_v2.method_values(e, portfolio)) is tuple
    for result in [_v2.calculate(portfolio), pcaf_v2.calculate(portfolio), calculate(portfolio)]:
        assert result == expected["result"]
        assert json.dumps(result, allow_nan=False) == json.dumps(
            expected["result"], allow_nan=False
        )
    assert portfolio.model_dump(mode="json") == expected["dump"]
