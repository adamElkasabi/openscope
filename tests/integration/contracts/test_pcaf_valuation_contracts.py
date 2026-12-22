"""Frozen pre-extraction valuation errors, normalization and financial outputs."""

import gzip
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from openscope.pcaf.application import calculate_portfolio as _v2__calculate_portfolio
from openscope.pcaf.schemas import v2

_VERSION = f"3.{min(sys.version_info.minor, 13)}"
_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / f"fixtures/pcaf-valuation-before-{_VERSION}.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["valuations"], ids=lambda case: str(case["name"]))
def test_pre_extraction_valuation_contract(case: dict[str, Any]) -> None:
    if "errors" in case["expected"]:
        with pytest.raises(ValidationError) as caught:
            v2.Valuation.model_validate(case["input"])
        assert (
            json.loads(
                json.dumps(
                    caught.value.errors(include_url=False, include_context=False), default=str
                )
            )
            == case["expected"]["errors"]
        )
    else:
        value = v2.Valuation.model_validate(case["input"])
        assert value.model_dump(mode="json") == case["expected"]["dump"]
        assert value.value() == case["expected"]["value"]
        assert type(value.value()).__name__ == case["expected"]["value_type"]


@pytest.mark.parametrize("case", _BASELINE["portfolios"], ids=lambda case: str(case["name"]))
def test_pre_extraction_valuation_portfolio_contract(case: dict[str, Any]) -> None:
    if "errors" in case["expected"]:
        with pytest.raises(ValidationError) as caught:
            v2.Portfolio.model_validate(case["input"])
        assert (
            json.loads(
                json.dumps(
                    caught.value.errors(include_url=False, include_context=False), default=str
                )
            )
            == case["expected"]["errors"]
        )
    else:
        value = v2.Portfolio.model_validate(case["input"])
        assert value.model_dump(mode="json") == case["expected"]["dump"]
        assert _v2__calculate_portfolio.calculate(value) == case["expected"]["result"]
        assert value.model_dump(mode="json") == case["expected"]["dump"]
